"""Projector / camera I/O and a simulated projector-camera system.

Every "system" exposes the same interface used by the rest of the code:

    system.N                  number of control columns (pattern length)
    system.capture(pattern)   project a 1D pattern (N values in [0,1]) and
                              return a grayscale float32 image (H x W, [0,1])

Patterns are 1D: control column n is drawn as a vertical stripe that is
`col_scale` projector pixels wide (paper Sec. 4: c_k are 1D patterns).
"""
import json
import subprocess
import threading
import time

import cv2
import numpy as np


# --------------------------------------------------------------------------
# Projector: a borderless full-screen OpenCV window on the projector display
# --------------------------------------------------------------------------
class Projector:
    def __init__(self, width, height, screen_x, screen_y=0, name="osgd_projector"):
        self.w, self.h, self.name = width, height, name
        # macOS: the window must already be on screen and sitting on the projector
        # display *before* going full-screen, or it goes full-screen on the main display.
        cv2.namedWindow(name, cv2.WINDOW_NORMAL)
        cv2.imshow(name, np.zeros((height, width), np.uint8))
        cv2.waitKey(100)
        cv2.moveWindow(name, int(screen_x) + 100, int(screen_y) + 100)
        for _ in range(10):
            cv2.waitKey(30)
        cv2.setWindowProperty(name, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
        for _ in range(50):  # let the full-screen animation finish
            cv2.waitKey(30)
        self.show(np.zeros(width, np.float32))

    def show(self, img):
        """img: 1D row of length w (stretched vertically) or an h x w image, values in [0,1]."""
        if img.ndim == 1:
            img = np.broadcast_to(img[None, :], (self.h, img.shape[0]))
        u8 = np.clip(np.round(img * 255.0), 0, 255).astype(np.uint8)
        cv2.imshow(self.name, u8)
        for _ in range(3):  # macOS needs a few event-loop turns to actually redraw
            cv2.waitKey(1)

    def close(self):
        cv2.destroyWindow(self.name)


# --------------------------------------------------------------------------
# Cameras
# --------------------------------------------------------------------------
class CameraHang(RuntimeError):
    pass


def _with_deadline(fn, seconds):
    """Run fn() in a daemon thread and give up after `seconds`.

    Limitation: python-gphoto2 does not release the GIL inside some calls (seen in Camera.init during a
    USB hang), so this deadline cannot fire there. For unattended runs, also wrap the whole process in an
    external watchdog (e.g. `perl -e 'alarm shift; exec @ARGV' 300 python evaluate.py ...`)."""
    box = {}

    def run():
        try:
            box["value"] = fn()
        except BaseException as e:  # re-raised in the caller's thread
            box["error"] = e

    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(seconds)
    if t.is_alive():
        raise CameraHang(f"camera did not answer within {seconds:.0f} s (USB hang: power-cycle the camera)")
    if "error" in box:
        raise box["error"]
    return box.get("value")


class GPhotoLiveView:
    """Nikon/Canon DSLR live view through libgphoto2 (no shutter actuations).

    Set the camera to M mode, Auto-ISO off, fixed white balance and manual
    focus *on the camera body*; this class never changes exposure.
    """

    def __init__(self, frame_interval=0.04):
        import gphoto2 as gp
        self.gp = gp
        self.frame_interval = frame_interval
        self.reconnects = 0
        self.init_timeout, self.frame_timeout = 30.0, 15.0
        self._open()
        self.grab()  # starts live view (first frame is slow)

    def _open(self):
        gp, last = self.gp, None
        for _ in range(20):
            # macOS' ptpcamerad grabs every PTP camera; it respawns, so kill right before init
            subprocess.run(["killall", "-9", "ptpcamerad"], capture_output=True)
            try:
                cam = gp.Camera()
                _with_deadline(cam.init, self.init_timeout)
                self.cam = cam
                return
            except gp.GPhoto2Error as e:
                last = e
                time.sleep(0.3)
        raise RuntimeError(f"Could not open camera via gphoto2: {last}")

    def _try_grab(self, retries):
        for _ in range(retries):
            try:
                f = _with_deadline(self.cam.capture_preview, self.frame_timeout)
                data = memoryview(f.get_data_and_size())
                img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_GRAYSCALE)
            except self.gp.GPhoto2Error:
                img = None
            if img is not None:
                return img.astype(np.float32) / 255.0
            time.sleep(0.1)
        return None

    def grab(self, retries=10, reconnects=5):
        # live view occasionally returns empty/corrupt JPEGs or drops out entirely (PTP I/O
        # errors): retry, then close and re-open the camera, instead of crashing a long run
        img = self._try_grab(retries)
        for attempt in range(reconnects):
            if img is not None:
                return img
            print(f"[camera] live view lost, reconnecting ({attempt + 1}/{reconnects})", flush=True)
            self.close()
            time.sleep(2.0 * (attempt + 1))
            try:
                self._open()
            except CameraHang:
                raise
            except RuntimeError as e:
                print(f"[camera] reopen failed: {e}", flush=True)
                continue
            self.reconnects += 1
            self._try_grab(3)  # first frame after (re)starting live view is often stale
            img = self._try_grab(retries)
        if img is not None:
            return img
        raise RuntimeError("camera returned no decodable live-view frame")

    def flush(self, n=2):
        for _ in range(n):
            self.grab()
            time.sleep(self.frame_interval)

    def close(self):
        try:
            _with_deadline(self.cam.exit, 10.0)
        except Exception:
            pass


class OpenCVCamera:
    """Any webcam / UVC device. Tries to lock exposure (not all drivers obey)."""

    def __init__(self, index=0, width=None, height=None, exposure=None, frame_interval=0.0):
        self.cap = cv2.VideoCapture(index)
        if not self.cap.isOpened():
            raise RuntimeError(f"Could not open camera {index} (check macOS camera permission)")
        if width:
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        if height:
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        if exposure is not None:
            self.cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 1)
            self.cap.set(cv2.CAP_PROP_EXPOSURE, exposure)
        self.frame_interval = frame_interval

    def grab(self):
        ok, f = self.cap.read()
        if not ok:
            raise RuntimeError("camera read failed")
        return cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0

    def flush(self, n=4):
        for _ in range(n):
            self.cap.grab()

    def close(self):
        self.cap.release()


# --------------------------------------------------------------------------
# Real projector-camera system
# --------------------------------------------------------------------------
class RealSystem:
    def __init__(self, cfg):
        """cfg: dict loaded from setup.json (see check_setup.py)."""
        self.cfg = cfg
        self.col_scale = int(cfg["col_scale"])
        self.proj_w, self.proj_h = int(cfg["proj_width"]), int(cfg["proj_height"])
        self.N = self.proj_w // self.col_scale
        self.settle = float(cfg.get("settle", 0.35))
        self.n_avg = int(cfg.get("n_avg", 1))
        self.crop = cfg.get("crop")            # [x0, y0, x1, y1] in camera pixels, or None
        self.work_width = cfg.get("work_width")  # resize cropped image to this width, or None
        self.projector = Projector(self.proj_w, self.proj_h, cfg["proj_x"], cfg.get("proj_y", 0))
        if cfg["camera"] == "gphoto":
            self.camera = GPhotoLiveView()
        else:
            self.camera = OpenCVCamera(cfg.get("cam_index", 0), cfg.get("cam_width"),
                                       cfg.get("cam_height"), cfg.get("cam_exposure"))
        self.n_captures = 0

    def to_projector_row(self, pattern):
        row = np.repeat(np.asarray(pattern, np.float32), self.col_scale)
        out = np.zeros(self.proj_w, np.float32)
        out[: row.size] = row[: self.proj_w]
        return out

    def postprocess(self, img):
        if self.crop is not None:
            x0, y0, x1, y1 = self.crop
            img = img[y0:y1, x0:x1]
        if self.work_width:
            h = int(round(img.shape[0] * self.work_width / img.shape[1]))
            img = cv2.resize(img, (int(self.work_width), h), interpolation=cv2.INTER_AREA)
        return img

    def show_raw(self, row_or_img):
        self.projector.show(row_or_img)

    def capture(self, pattern, n_avg=None):
        n_avg = n_avg or self.n_avg
        self.projector.show(self.to_projector_row(pattern))
        time.sleep(self.settle)
        self.camera.flush(1)
        acc = None
        for i in range(n_avg):
            if i:
                time.sleep(self.camera.frame_interval)
            f = self.camera.grab()
            acc = f if acc is None else acc + f
        self.n_captures += 1
        return self.postprocess(acc / n_avg)

    def close(self):
        self.camera.close()
        self.projector.close()


def load_setup(path):
    with open(path) as f:
        return json.load(f)


# --------------------------------------------------------------------------
# Simulated system (for testing the pipeline without hardware)
# --------------------------------------------------------------------------
class SimSystem:
    """A non-linear, blurry, noisy projector-camera pair looking at a textured board.

    The optimizer never sees any of these internals: it only calls capture(),
    exactly as it does with the real hardware.
    """

    def __init__(self, N=320, H=120, W=320, seed=0, noise=0.01, proj_gamma=2.2,
                 proj_blur=0.8, cam_gamma=1 / 2.2, ambient=0.03):
        rng = np.random.default_rng(seed)
        self.N, self.H, self.W = N, H, W
        self.noise, self.proj_gamma, self.cam_gamma, self.ambient = noise, proj_gamma, cam_gamma, ambient
        self.rng = np.random.default_rng(seed + 1)
        y, x = np.mgrid[0:H, 0:W].astype(np.float32)
        # pixel -> projector column correspondence of a slightly tilted, slightly curved board
        self.corr = (0.12 * N + x * (0.72 * N / W) * (1 + 0.05 * (y / H - 0.5))
                     + 2.5 * np.sin(2 * np.pi * x / W) * np.cos(np.pi * y / H))
        # random albedo texture ("training board")
        alb = rng.uniform(0, 1, (H // 4 + 1, W // 4 + 1)).astype(np.float32)
        alb = cv2.resize(alb, (W, H), interpolation=cv2.INTER_NEAREST)
        self.albedo = 0.25 + 0.75 * cv2.GaussianBlur(alb, (0, 0), 0.7)
        # projector defocus kernel (circular, in control columns)
        k = np.arange(N) - N // 2
        ker = np.exp(-0.5 * (k / max(proj_blur, 1e-3)) ** 2)
        self.blur_f = np.fft.rfft(np.fft.ifftshift(ker / ker.sum()))
        self.n_captures = 0

    def capture(self, pattern, n_avg=1):
        p = np.clip(np.asarray(pattern, np.float64), 0, 1)
        radiance = 0.02 + 0.98 * p ** self.proj_gamma                   # projector non-linearity
        radiance = np.fft.irfft(np.fft.rfft(radiance) * self.blur_f, self.N)  # defocus
        q = self.corr
        i0 = np.floor(q).astype(int)
        f = q - i0
        lit = radiance[i0 % self.N] * (1 - f) + radiance[(i0 + 1) % self.N] * f
        irr = 0.85 * lit * self.albedo + self.ambient
        img = np.clip(irr, 0, 1) ** self.cam_gamma                       # camera non-linearity
        img = img + self.rng.normal(0, 1, img.shape) * self.noise * np.sqrt(0.3 + img)
        img = np.round(np.clip(img, 0, 1) * 255) / 255                   # 8-bit
        self.n_captures += 1
        return img.astype(np.float32)

    def true_correspondence(self):
        return self.corr.astype(np.float32)

    def close(self):
        pass
