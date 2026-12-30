"""Shipping label on an A4 page -> 4x6 label image(s), ready to print.

A page is recognised by its barcodes only: type, length, position and direction. This works the same way whether the phone sends
a PDF or a picture. After the cut, the barcodes are read again: if one is missing, the whole page is printed, reduced, instead.
"""
import io
import logging
import os
import subprocess
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path

import zxingcpp
from PIL import Image
from pypdf import PdfReader, PdfWriter, Transformation
from pypdf.generic import FloatObject, RectangleObject

import templates
from templates import MATRIX, Code, Template

logging.getLogger("pypdf").setLevel(logging.ERROR)

DPI = int(os.environ.get("DPI") or 203)
WIDTH, HEIGHT = -(-4 * DPI // 8) * 8, 6 * DPI     # 4x6 inches in printer dots, width rounded up to a whole byte
LABEL = (288.0, 432.0)                            # 4x6 inches in PDF points
READ_DPI = 300
TOLERANCE = 0.035                                 # how far a barcode may be from its place, as a fraction of the page
MIN_SCALE = 0.8                                   # a page that needs less reduction than this is already a label
THRESHOLD = 150                                   # black or white, no dithering: bars stay sharp
MARGIN = 6.0                                      # points kept around an unrecognised page
MAX_PAGES, MAX_POINTS = 100, 3000


class LabelError(Exception):
    """Shown as is to the user."""


@dataclass
class Page:
    images: list           # 1-bit images of WIDTH x HEIGHT dots
    note: str              # what was done, for the log
    template: str = ""


# --- Barcodes -----------------------------------------------------------------------------------------------------------------------

def read_codes(image: Image.Image) -> list:
    codes = []
    for r in zxingcpp.read_barcodes(image):
        p = r.position
        corners = (p.top_left, p.top_right, p.bottom_left, p.bottom_right)
        codes.append(Code(str(r.format).rsplit(".", 1)[-1].replace(" ", ""), len(r.text), sum(c.x for c in corners) / 4 / image.width,
                          sum(c.y for c in corners) / 4 / image.height, round(r.rotation / 90) * 90 % 360, r.text))
    return codes


def turn(code: Code, turns: int) -> Code:
    """Where the code ends up when the page is turned clockwise by `turns` quarter turns."""
    x, y = code.x, code.y
    for _ in range(turns):
        x, y = 1 - y, x
    return replace(code, x=x, y=y, angle=(code.angle + 90 * turns) % 360)


def _same(expected: Code, read: Code) -> bool:
    return (expected.type == read.type and expected.length in (0, read.length)
            and abs(expected.x - read.x) <= TOLERANCE and abs(expected.y - read.y) <= TOLERANCE
            and (expected.type in MATRIX or expected.angle == read.angle))


def matches(codes, landscape: bool, known) -> list:
    """Every (template, quarter turns to apply to the page, required codes) that fits."""
    found = []
    for turns in range(4):
        turned = [turn(c, turns) for c in codes]
        for t in known:
            if (t.page == "landscape") != (landscape ^ bool(turns % 2)):
                continue
            required = [next((c for c in turned if _same(e, c)), None) for e in t.barcodes]
            if all(required):
                found.append((t, turns, required))
    return found


def recognise(codes, landscape: bool, known):
    """The only match, or None when nothing fits or when there is a doubt."""
    found = matches(codes, landscape, known)
    if len(found) > 1 and all(a is b or b.id in a.equivalent for a, _, _ in found for b, _, _ in found):
        found = [min(found, key=lambda m: m[1])]       # same label described on a turned page: keep the page as it came
    return found[0] if len(found) == 1 else None


# --- PDF ----------------------------------------------------------------------------------------------------------------------------

def pdf_pages(pdf: bytes) -> list:
    try:
        pages = list(PdfReader(io.BytesIO(pdf)).pages)
    except Exception as e:  # noqa: BLE001 - pypdf raises many kinds of errors on a damaged file
        raise LabelError("This PDF cannot be read") from e
    if not 0 < len(pages) <= MAX_PAGES:
        raise LabelError(f"The document must have 1 to {MAX_PAGES} pages")
    return pages


def _changed(page, transformation, width: float, height: float, visible=None) -> bytes:
    """One-page PDF: the content of the page, moved, on a sheet of the given size. Only `visible` (x, y, width, height) is drawn."""
    writer = PdfWriter()
    page = writer.add_page(page)
    page.add_transformation(transformation)
    content = page.get_contents()
    if visible and content is not None:
        content.operations = [([], b"q"), ([FloatObject(v) for v in visible], b"re"), ([], b"W"), ([], b"n"), *content.operations, ([], b"Q")]
        page.replace_contents(content)
    if "/Rotate" in page:
        del page["/Rotate"]
    _set_box(page, 0, 0, width, height)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def _set_box(page, x0, y0, x1, y1) -> None:
    for name in ("mediabox", "cropbox", "trimbox", "bleedbox", "artbox"):
        setattr(page, name, RectangleObject([x0, y0, x1, y1]))


def size(pdf: bytes) -> tuple:
    box = pdf_pages(pdf)[0].mediabox
    return float(box.width), float(box.height)


def upright(page, turns: int = 0) -> bytes:
    """One-page PDF with its visible part moved to the origin. The declared rotation and `turns` clockwise quarter turns are applied
    to the content itself."""
    c = page.cropbox
    x0, y0, width, height = float(c.left), float(c.bottom), float(c.width), float(c.height)
    if not (0 < width <= MAX_POINTS and 0 < height <= MAX_POINTS):
        raise LabelError("This page size is not supported")
    turns = (turns + int(page.get("/Rotate", 0) or 0) // 90) % 4
    t = Transformation().translate(-x0, -y0)
    for _ in range(turns):                                    # clockwise: (x, y) -> (y, width - x)
        t = t.rotate(-90).translate(0, width)
        width, height = height, width
    return _changed(page, t, width, height)


def crop(pdf: bytes, box, rotate: int = 0) -> bytes:
    """The part of an upright page inside `box` (fractions from the top left), turned, then fitted and centred on a 4x6 page."""
    width, height = size(pdf)
    page = pdf_pages(pdf)[0]
    _set_box(page, box[0] * width, (1 - box[3]) * height, box[2] * width, (1 - box[1]) * height)
    page = pdf_pages(upright(page, rotate // 90))[0]
    w, h = float(page.mediabox.width), float(page.mediabox.height)
    scale = min(LABEL[0] / w, LABEL[1] / h)
    x, y = (LABEL[0] - w * scale) / 2, (LABEL[1] - h * scale) / 2
    return _changed(page, Transformation().scale(scale).translate(x, y), *LABEL, visible=(x, y, w * scale, h * scale))


def render(pdf: bytes, dpi: int = READ_DPI) -> Image.Image:
    """First page in shades of grey."""
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder, "p.pdf")
        source.write_bytes(pdf)
        try:
            subprocess.run(["pdftoppm", "-cropbox", "-singlefile", "-gray", "-r", str(dpi), str(source), str(Path(folder, "p"))],
                           check=True, capture_output=True, timeout=120)
            return Image.open(io.BytesIO(Path(folder, "p.pgm").read_bytes()))
        except (subprocess.SubprocessError, OSError) as e:
            raise LabelError("This page cannot be drawn") from e


# --- Label images -------------------------------------------------------------------------------------------------------------------

def _bitmap(image: Image.Image, threshold: int = THRESHOLD) -> Image.Image:
    sheet = Image.new("L", (WIDTH, HEIGHT), 255)
    sheet.paste(image, ((WIDTH - image.width) // 2, (HEIGHT - image.height) // 2))
    return sheet.point(lambda v: 255 if v > threshold else 0).convert("1", dither=Image.Dither.NONE)


def to_bitmap(pdf: bytes) -> Image.Image:
    """Label page -> black and white image at the printer's resolution."""
    image = render(pdf, DPI)
    if image.width > image.height:
        image = image.rotate(90, expand=True)
    scale = min(WIDTH / image.width, HEIGHT / image.height, 1)
    if scale < 1:
        image = image.resize((round(image.width * scale), round(image.height * scale)), Image.LANCZOS)
    return _bitmap(image)


def _other_bitmaps(pdf: bytes):
    """The same label with slightly different sizes and thresholds."""
    fine = render(pdf, 3 * DPI)
    for size_factor in (1, 0.98, 0.96, 0.94):
        scale = min(WIDTH / fine.width, HEIGHT / fine.height) * size_factor
        small = fine.resize((round(fine.width * scale), round(fine.height * scale)), Image.BOX)
        for threshold in (150, 130, 170, 110):
            yield _bitmap(small, threshold - 1)


def values(image: Image.Image) -> set:
    return {c.value for c in read_codes(image.convert("L"))}


def readable_bitmap(pdf: bytes, wanted: set) -> tuple:
    """(image, barcodes that cannot be read on it). When the normal rendering loses a barcode, which happens with pictures, other
    renderings are tried and the best one is kept."""
    best = to_bitmap(pdf)
    missing = wanted - values(best)
    if missing:
        for image in _other_bitmaps(pdf):
            lost = wanted - values(image)
            if len(lost) < len(missing):
                best, missing = image, lost
            if not missing:
                break
    return best, missing


def cut(pdf: bytes, template: Template, required) -> tuple:
    """(images, required codes lost by the cut, required codes that are inside but too fine to read once printed)."""
    wanted = {c.value for c in required}
    crops = [crop(pdf, c.box, c.rotate) for c in template.labels]
    inside = [values(render(c)) & wanted for c in crops]
    lost = wanted - set().union(*inside)
    images, blurred = [], set()
    for one, codes in zip(crops, inside):
        image, missing = readable_bitmap(one, codes)
        images.append(image)
        blurred |= missing
    return images, [c for c in required if c.value in lost], [c for c in required if c.value in blurred]


def whole_page(pdf: bytes, image: Image.Image):
    """The whole page reduced to 4x6, without its white margins and never enlarged. None if the page is blank."""
    ink = image.point(lambda v: 255 if v < 235 else 0).getbbox()
    if not ink:
        return None
    width, height = size(pdf)
    k = 72 / READ_DPI
    x0, x1, y0, y1 = ink[0] * k - MARGIN, ink[2] * k + MARGIN, ink[1] * k - MARGIN, ink[3] * k + MARGIN
    wide = x1 - x0 > y1 - y0
    target = LABEL[::-1] if wide else LABEL
    dx, dy = max(0.0, target[0] - (x1 - x0)) / 2, max(0.0, target[1] - (y1 - y0)) / 2
    return crop(pdf, ((x0 - dx) / width, (y0 - dy) / height, (x1 + dx) / width, (y1 + dy) / height), 90 if wide else 0)


def is_label(pdf: bytes) -> bool:
    """4x6 already, or barely larger."""
    short, long = sorted(size(pdf))
    return min(WIDTH / (short * DPI / 72), HEIGHT / (long * DPI / 72)) >= MIN_SCALE


def prepare(pdf: bytes, known=None) -> list:
    """One Page per page of the document. Nothing is printed here."""
    known = templates.load_all() if known is None else known
    result = []
    for page in pdf_pages(pdf):
        straight = upright(page)
        if is_label(straight):
            result.append(Page([to_bitmap(straight)], "already a 4x6 label, not cropped"))
            continue
        image = render(straight)
        found = recognise(read_codes(image), image.width > image.height, known)
        reason = "not recognised"
        if found:
            template, turns, required = found
            images, lost, blurred = cut(upright(pdf_pages(straight)[0], turns), template, required)
            if not lost:
                note = f"cropped: {template.name}"
                if blurred:
                    note += f" (WARNING, barcode hard to read at {DPI} dpi: {', '.join(c.type for c in blurred)})"
                result.append(Page(images, note, template.id))
                continue
            reason = f"{template.name} recognised, but a barcode is missing after the cut"
        whole = whole_page(straight, image)
        result.append(Page([to_bitmap(whole)], f"whole page, reduced ({reason})") if whole else Page([], "blank page, skipped"))
    return result
