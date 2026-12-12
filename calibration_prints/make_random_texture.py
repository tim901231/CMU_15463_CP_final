"""Generate a 4-page random grey texture ("training board") as vector PDFs (no dependencies).

Outputs (next to this script):
  random_texture_A4.pdf      - 4 A4 portrait pages that tile 2 x 2 into one board
  random_texture_Letter.pdf  - same, US Letter
  random_texture_color_A4.pdf / random_texture_color_Letter.pdf
                             - randomly coloured version (for colour structured light,
                               cf. paper Fig. 1 top). Its cells keep the same spread of
                               brightness as the grey board, so it also works when the
                               camera image is converted to grey.

The texture is one continuous random pattern split over the 4 pages: trim the
white margins and butt the pages together (labels in the margin show where
each page goes) for a seamless ~40 x 57 cm board. Untrimmed pages also work;
the white seams just become unused pixels.

Texture: square cells whose grey level mixes a coarse and a fine random
component, so the board has both large dark/light regions and pixel-scale
variation. Grey levels stay in [GREY_MIN, GREY_MAX]: pure black would give
no signal under the projector.

Print on MATTE paper (not glossy/photo paper), at 100% / "Actual size",
greyscale or colour.
"""
import colorsys
import os
import random

MM = 72.0 / 25.4  # PDF points per millimetre

CELL_MM = 4.0        # fine cell size
COARSE = 4           # coarse block = COARSE x COARSE cells (16 mm)
GREY_MIN, GREY_MAX = 0.15, 0.95
COARSE_WEIGHT = 0.5  # 0 = only fine noise, 1 = only coarse blocks
MARGIN_MM = 8.0      # keeps the texture inside most printers' printable area
SEED = 2020

PAGES = {"A4": (210.0, 297.0), "Letter": (215.9, 279.4)}  # portrait, mm


def write_pdf(path, page_w_mm, page_h_mm, contents):
    """Multi-page PDF; Helvetica available as /F1 on every page."""
    n = len(contents)
    objs = {1: b"<< /Type /Catalog /Pages 2 0 R >>", 3: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"}
    kids = []
    for i, content in enumerate(contents):
        page_id, stream_id = 4 + 2 * i, 5 + 2 * i
        kids.append(f"{page_id} 0 R")
        stream = content.encode("latin-1")
        objs[page_id] = (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {page_w_mm*MM:.3f} {page_h_mm*MM:.3f}] "
                         f"/Resources << /Font << /F1 3 0 R >> >> /Contents {stream_id} 0 R >>").encode()
        objs[stream_id] = b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream"
    objs[2] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {n} >>".encode()
    out = bytearray(b"%PDF-1.4\n")
    offsets = {}
    for i in sorted(objs):
        offsets[i] = len(out)
        out += f"{i} 0 obj\n".encode() + objs[i] + b"\nendobj\n"
    xref = len(out)
    count = max(objs) + 1
    out += f"xref\n0 {count}\n0000000000 65535 f \n".encode()
    for i in range(1, count):
        out += f"{offsets[i]:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {count} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    with open(path, "wb") as f:
        f.write(out)


def text(x_mm, y_mm, size, s):
    return f"0 g BT /F1 {size} Tf {x_mm*MM:.2f} {y_mm*MM:.2f} Td ({s}) Tj ET\n"


def texture(cols, rows, rng):
    """grey[r][c] in [GREY_MIN, GREY_MAX]: coarse blocks + fine noise, histogram-equalised."""
    cr, cc = rows // COARSE + 1, cols // COARSE + 1
    coarse = [[rng.random() for _ in range(cc)] for _ in range(cr)]
    vals = [[COARSE_WEIGHT * coarse[r // COARSE][c // COARSE] + (1 - COARSE_WEIGHT) * rng.random()
             for c in range(cols)] for r in range(rows)]
    # equalise so grey levels are spread evenly over the allowed range
    flat = sorted((v, r, c) for r, row in enumerate(vals) for c, v in enumerate(row))
    n = len(flat)
    out = [[0.0] * cols for _ in range(rows)]
    for rank, (_, r, c) in enumerate(flat):
        out[r][c] = GREY_MIN + (GREY_MAX - GREY_MIN) * rank / (n - 1)
    return out


def luma(rgb):
    """Rec. 709 luminance of a linear-ish RGB triple (what a grey conversion keeps)."""
    r, g, b = rgb
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def colour_with_luma(hue, sat, target):
    """A colour of the given hue/saturation whose luminance equals `target`."""
    rgb = colorsys.hsv_to_rgb(hue, sat, 1.0)
    y = luma(rgb)
    if target <= y:                      # darken: scale towards black
        k = target / y
        return tuple(v * k for v in rgb)
    # brighten beyond the pure colour: blend towards white
    t = (target - y) / (1.0 - y)
    return tuple(v + t * (1.0 - v) for v in rgb)


def make(page_name, colour=False):
    pw, ph = PAGES[page_name]
    cols_pp = int((pw - 2 * MARGIN_MM) // CELL_MM)
    rows_pp = int((ph - 2 * MARGIN_MM) // CELL_MM)
    rng = random.Random(SEED)
    tex = texture(2 * cols_pp, 2 * rows_pp, rng)   # one board, 2 x 2 pages
    if colour:  # random hue and saturation per cell; brightness comes from the grey texture
        hues = [[rng.random() for _ in range(2 * cols_pp)] for _ in range(2 * rows_pp)]
        sats = [[rng.uniform(0.5, 1.0) for _ in range(2 * cols_pp)] for _ in range(2 * rows_pp)]
    x0 = (pw - cols_pp * CELL_MM) / 2
    y0 = (ph - rows_pp * CELL_MM) / 2
    names = {(0, 0): "top-left", (0, 1): "top-right", (1, 0): "bottom-left", (1, 1): "bottom-right"}
    contents = []
    for (pr, pc), label in names.items():
        c = ""
        for r in range(rows_pp):
            for col in range(cols_pp):
                rr, cc = pr * rows_pp + r, pc * cols_pp + col
                g = tex[rr][cc]
                if colour:
                    fill = "%.3f %.3f %.3f rg" % colour_with_luma(hues[rr][cc], sats[rr][cc], g)
                else:
                    fill = f"{g:.3f} g"
                # PDF y axis points up: row 0 at the top of the page
                x = x0 + col * CELL_MM
                y = y0 + (rows_pp - 1 - r) * CELL_MM
                # cells overlap by 0.1 mm (except on the outer edge) so no hairline seams appear
                w = CELL_MM + (0.1 if col < cols_pp - 1 else 0)
                hgt = CELL_MM + (0.1 if r > 0 else 0)
                c += f"{fill} {x*MM:.3f} {y*MM:.3f} {w*MM:.3f} {hgt*MM:.3f} re f\n"
        c += text(x0, ph - MARGIN_MM + 2.5, 7,
                  f"optical SGD training board{' (colour)' if colour else ''} - page {label} of 2x2 - seed {SEED} - {CELL_MM:g} mm cells - "
                  f"print at 100% on matte paper")
        contents.append(c)
    kind = "color_" if colour else ""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"random_texture_{kind}{page_name}.pdf")
    write_pdf(path, pw, ph, contents)
    print("wrote", path, f"({cols_pp}x{rows_pp} cells per page, board "
          f"{2 * cols_pp * CELL_MM / 10:.1f} x {2 * rows_pp * CELL_MM / 10:.1f} cm when trimmed)")


if __name__ == "__main__":
    for name in PAGES:
        make(name)
        make(name, colour=True)
