"""Neighborhood ZNCC decoder and the softmax expected-penalty loss (paper Sec. 4).

  ZNCCp     z_m[n] = ZNCC(f_m, g(f^_n))                         (Eq. 14, with learned g)
  ZNCC-NNp  z_m[n] = ZNCC(f_m + F(f_m), g(f^_n) + F^(g(f^_n)))   (Eq. 15)
  d[m] = argmax_n z_m[n]                                         (Eq. 13)
  loss  = sum_m softmax(tau z_m) . err(index - g[m])             (Eq. 16)

f_m : the K intensities of camera pixel m and its 1 x p row neighbours (pK values)
f^_n: the K pattern values of projector column n and its 1 x p neighbours
"""
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as Fn


class ResponseCurve(nn.Module):
    """Monotonic scalar function on [0,1] made of `segments` linear pieces."""

    def __init__(self, segments=32):
        super().__init__()
        self.segments = segments
        # softplus(0.5413) = 1 -> equal increments -> identity at init
        self.u = nn.Parameter(torch.full((segments,), 0.5413))

    def forward(self, x):
        inc = Fn.softplus(self.u)
        knots = torch.cat([inc.new_zeros(1), torch.cumsum(inc, 0)]) / inc.sum()
        t = torch.clamp(x, 0, 1) * self.segments
        i = torch.clamp(torch.floor(t), 0, self.segments - 1)
        frac = t - i
        i = i.long()
        return knots[i] + frac * (knots[i + 1] - knots[i])


class Residual(nn.Module):
    """x + FC(ReLU(FC(x))), zero-initialised so it starts as the identity."""

    def __init__(self, dim):
        super().__init__()
        self.fc1 = nn.Linear(dim, dim)
        self.fc2 = nn.Linear(dim, dim)
        nn.init.zeros_(self.fc2.weight)
        nn.init.zeros_(self.fc2.bias)

    def forward(self, x):
        return x + self.fc2(torch.relu(self.fc1(x)))


def zscore(v, eps=1e-6):
    v = v - v.mean(-1, keepdim=True)
    return v / (v.norm(dim=-1, keepdim=True) + eps)


class Decoder(nn.Module):
    def __init__(self, K, p=3, use_nn=False, segments=32):
        super().__init__()
        self.K, self.p, self.use_nn = K, p, use_nn
        self.g = ResponseCurve(segments)
        if use_nn:
            self.cam_net = Residual(p * K)
            self.proj_net = Residual(p * K)

    def cam_features(self, imgs):
        """imgs: (K, R, W) -> (R, W, pK), replicate-padded along each row."""
        h = self.p // 2
        x = Fn.pad(imgs[None], (h, h, 0, 0), mode="replicate")[0]
        W = imgs.shape[-1]
        f = torch.stack([x[..., o:o + W] for o in range(self.p)], -1)   # (K, R, W, p)
        f = f.permute(1, 2, 0, 3).reshape(imgs.shape[1], W, -1)
        return self.cam_net(f) if self.use_nn else f

    def proj_features(self, patterns):
        """patterns: (K, N) -> (N, pK), circular neighbourhoods."""
        h = self.p // 2
        gp = self.g(patterns)
        f = torch.stack([torch.roll(gp, -(o - h), dims=1) for o in range(self.p)], -1)  # (K, N, p)
        f = f.permute(1, 0, 2).reshape(patterns.shape[1], -1)
        return self.proj_net(f) if self.use_nn else f

    def scores(self, imgs, patterns):
        """ZNCC score of every pixel against every column: (R, W, N)."""
        fc = zscore(self.cam_features(imgs))
        fp = zscore(self.proj_features(patterns))
        return fc @ fp.T

    @torch.no_grad()
    def decode(self, imgs, patterns, chunk=32):
        out = []
        for r in range(0, imgs.shape[1], chunk):
            out.append(self.scores(imgs[:, r:r + chunk], patterns).argmax(-1))
        return torch.cat(out, 0)


def penalty(diff, kind="eps", eps=0.0):
    """Pixel-wise penalty rho(d - g) in control columns."""
    a = diff.abs()
    if kind == "eps":      # epsilon-tolerance: 0 if within eps columns of the true column
        return (a > eps + 0.5).float()
    if kind == "l1":
        return a
    if kind == "l2":
        return a ** 2
    if kind == "l1trunc":  # robust: L1 capped at 10 columns
        return torch.clamp(a, max=10.0)
    raise ValueError(kind)


def circ_diff(n, g, N):
    """Signed circular difference n - g, wrapped to [-N/2, N/2)."""
    return torch.remainder(n - g + N / 2, N) - N / 2


def expected_penalty(z, gt, N, tau=200.0, kind="eps", eps=0.0):
    """Eq. 16, averaged over pixels. z: (P, N) scores; gt: (P,) true column."""
    idx = torch.arange(N, device=z.device, dtype=z.dtype)
    err = penalty(circ_diff(idx[None, :], gt[:, None], N), kind, eps)
    return (torch.softmax(tau * z, -1) * err).sum(-1).mean()


def metrics(d, gt, N):
    """d, gt: 1D tensors over valid pixels (control columns)."""
    e = circ_diff(d.float(), gt, N).abs()
    return {
        "exact": float((e <= 0.5).float().mean()),
        "within1": float((e <= 1.5).float().mean()),
        "mae": float(e.mean()),
        "mae_clip10": float(torch.clamp(e, max=10).mean()),
    }
