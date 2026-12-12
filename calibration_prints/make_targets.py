"""Generate printable calibration targets as vector PDFs (no dependencies).

Outputs (next to this script):
  checkerboard_A4.pdf      - 10x7 squares (9x6 inner corners), 25 mm squares, A4 landscape
  checkerboard_Letter.pdf  - same board, US Letter landscape
  capture_log.pdf          - one-page A4 log sheet for calibration captures

Print at 100% / "Actual size" (NOT "Fit to page"), then measure the 100 mm
scale bar to confirm the scale before using the board.

Edit COLS / ROWS / SQUARE_MM below to change the board.
"""
import os

MM = 72.0 / 25.4  # PDF points per millimetre

COLS, ROWS = 10, 7     # number of squares (inner corners = 9 x 6); one even + one odd = no 180 deg ambiguity
SQUARE_MM = 25.0       # square side length

PAGES = {
    "A4": (297.0, 210.0),       # landscape, mm
    "Letter": (279.4, 215.9),
}


def write_pdf(path, page_w_mm, page_h_mm, content):
    """Write a single-page PDF with Helvetica available as /F1."""
    stream = content.encode("latin-1")
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {page_w_mm*MM:.3f} {page_h_mm*MM:.3f}] "
         f"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>").encode(),
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs)+1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += (f"trailer\n<< /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n").encode()
    with open(path, "wb") as f:
        f.write(out)


def text(x_mm, y_mm, size, s):
    s = s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    return f"BT /F1 {size} Tf {x_mm*MM:.2f} {y_mm*MM:.2f} Td ({s}) Tj ET\n"


def line(x0, y0, x1, y1, w=0.3):
    return f"{w*MM:.3f} w {x0*MM:.3f} {y0*MM:.3f} m {x1*MM:.3f} {y1*MM:.3f} l S\n"


def rect(x, y, w, h):
    return f"{x*MM:.4f} {y*MM:.4f} {w*MM:.4f} {h*MM:.4f} re\n"


def checkerboard(page_name):
    pw, ph = PAGES[page_name]
    bw, bh = COLS * SQUARE_MM, ROWS * SQUARE_MM
    x0 = (pw - bw) / 2.0
    y0 = (ph - bh) / 2.0 + 4.0  # nudge up to leave room for the label/scale bar
    c = "0 g\n"
    for r in range(ROWS):
        for col in range(COLS):
            if (r + col) % 2 == 0:
                c += rect(x0 + col * SQUARE_MM, y0 + r * SQUARE_MM, SQUARE_MM, SQUARE_MM)
    c += "f\n"
    # 100 mm scale bar with 10 mm ticks, below the board
    sy = y0 - 7.0
    c += "0 G\n" + line(x0, sy, x0 + 100, sy, 0.4)
    for i in range(11):
        t = 3.0 if i % 5 == 0 else 1.5
        c += line(x0 + i * 10, sy, x0 + i * 10, sy + t, 0.3)
    c += text(x0 + 103, sy - 0.8, 7, "100 mm - measure this to verify 100% print scale")
    label = (f"{COLS}x{ROWS} squares | {COLS-1}x{ROWS-1} inner corners | "
             f"square = {SQUARE_MM:g} mm | {page_name} | print at 100% (Actual size)")
    c += text(x0, y0 + bh + 3.0, 7, label)
    return pw, ph, c


def capture_log():
    pw, ph = 210.0, 297.0  # A4 portrait
    c = "0 g 0 G\n"
    y = ph - 20
    c += text(15, y, 14, "Projector-Camera Calibration Log  (Optical SGD structured light)")
    y -= 10
    fields = ["Date:", "Camera model / lens / focal setting:", "Projector model / resolution:",
              "Exposure / gain / aperture (LOCKED):", "Camera-projector baseline (approx, mm):",
              "Working distance (mm):", "Checkerboard: squares / inner corners / measured square (mm):",
              "Calibration software (e.g. Moreno-Taubin procam / OpenCV):"]
    for f in fields:
        c += text(15, y, 9, f) + line(15 + len(f) * 1.75, y - 1, pw - 15, y - 1, 0.2)
        y -= 8
    y -= 4
    cols = [("#", 10), ("Board pose (tilt / position)", 62), ("Cam img", 18),
            ("Gray-code set", 26), ("Corners OK", 20), ("Notes", 44)]
    rows = 16
    rh = 8.5
    top = y
    x = 15
    c += text(15, top + 2, 9, "Captures (aim for 10-20 poses: tilt +/-30 deg, cover the whole shared field of view)")
    top -= 2
    for name, w in cols:
        c += text(x + 1.2, top - 5.8, 8, name)
        x += w
    tw = sum(w for _, w in cols)
    for i in range(rows + 2):
        c += line(15, top - i * rh, 15 + tw, top - i * rh, 0.25)
    x = 15
    for _, w in cols + [("", 0)]:
        c += line(x, top, x, top - (rows + 1) * rh, 0.25)
        x += w
    for i in range(rows):
        c += text(17, top - (i + 1) * rh - 5.8, 8, str(i + 1))
    y = top - (rows + 1) * rh - 9
    c += text(15, y, 9, "Results:  camera RMS reproj. error ______ px    projector RMS ______ px    stereo RMS ______ px")
    y -= 8
    c += text(15, y, 9, "Rectification checked (epipolar lines horizontal)?  [ ] yes    Max vertical misalignment ______ px")
    return pw, ph, c


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    for name in PAGES:
        write_pdf(os.path.join(here, f"checkerboard_{name}.pdf"), *checkerboard(name))
    write_pdf(os.path.join(here, "capture_log.pdf"), *capture_log())
    print("wrote PDFs to", here)
