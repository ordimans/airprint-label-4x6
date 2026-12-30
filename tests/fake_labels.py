"""Made-up shipping labels, drawn from a template: right barcodes in the right places, invented people and "SPECIMEN" everywhere.

    python tests/fake_labels.py some/folder        writes one PDF per built-in template
"""
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "app"))

import zxingcpp
from PIL import Image
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

import templates
from templates import MATRIX

A4 = (595.0, 842.0)


def barcode_picture(code, number: int) -> Image.Image:
    text = ("SPECIMEN%d" % number + "0123456789" * 6)[: code.length or 20]
    picture = Image.fromarray(zxingcpp.create_barcode(text, getattr(zxingcpp.BarcodeFormat, code.type)).to_image(scale=4))
    return picture.rotate(-code.angle, expand=True)


def draw(template, extra_text: str = "SPECIMEN") -> bytes:
    width, height = A4 if template.page == "portrait" else A4[::-1]
    out = io.BytesIO()
    c = canvas.Canvas(out, pagesize=(width, height))
    c.setFont("Helvetica", 9)
    for number, crop in enumerate(template.labels):
        x0, y0, x1, y1 = crop.box[0] * width, crop.box[1] * height, crop.box[2] * width, crop.box[3] * height
        c.rect(x0 + 10, height - y1 + 10, x1 - x0 - 20, y1 - y0 - 20)
        c.saveState()                                          # text in the reading direction of the label
        c.translate((x0 + x1) / 2, height - (y0 + y1) / 2)
        c.rotate(crop.rotate)
        w, h = (x1 - x0, y1 - y0) if crop.rotate % 180 == 0 else (y1 - y0, x1 - x0)
        for line, text in enumerate((extra_text, "Alex Example", "1 Test Street, 00000 Nowhere")):
            c.drawString(-w / 2 + 18, h / 2 - 24 - 11 * line, text)
        c.restoreState()
    for number, code in enumerate(template.barcodes):
        crop = next(b for b in template.labels if b.box[0] <= code.x <= b.box[2] and b.box[1] <= code.y <= b.box[3])
        x, y = code.x * width, code.y * height
        room_x = 2 * min(x - crop.box[0] * width, crop.box[2] * width - x) - 24
        room_y = 2 * min(y - crop.box[1] * height, crop.box[3] * height - y) - 24
        if code.type in MATRIX:
            w = h = min(60, room_x, room_y)
        elif code.angle % 180:
            w, h = min(45, room_x), min(230, room_y)
        else:
            w, h = min(230, room_x), min(45, room_y)
        c.drawImage(ImageReader(barcode_picture(code, number)), x - w / 2, height - y - h / 2, w, h)
    if template.page == "portrait" and all(b.box[3] < 0.75 for b in template.labels):
        c.drawString(40, 60, "Instructions for the sender: cut along the frame, stick the label on the parcel. " + extra_text)
    c.save()
    return out.getvalue()


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    for t in templates.load_all():
        (folder / f"{t.id}.pdf").write_bytes(draw(t))
