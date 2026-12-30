"""First guess for a new template: the block of ink around the main barcode, and the direction that puts the barcodes upright."""
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from templates import MATRIX

CELL = 16                                            # pixels of the 300 dpi picture per cell, about 4 points
REACHES = (3, 5, 7, 9, 11, 13, 17, 21, 27, 33)       # in cells
ENOUGH = 0.18                                        # a 4x6 label covers about a quarter of an A4 page


def suggest(image: Image.Image, codes) -> dict:
    """{"box": [...], "rotate": n}; the user always checks and adjusts it."""
    lines = [c for c in codes if c.type not in MATRIX] or list(codes)
    if not lines:
        return {"box": [0.02, 0.02, 0.5, 0.5] if image.width < image.height else [0.02, 0.02, 0.5, 0.98], "rotate": 0}
    main = max(lines, key=lambda c: c.length)
    ink = image.convert("L").point(lambda v: 255 if v < 200 else 0).reduce(CELL).point(lambda v: 255 if v > 2 else 0)
    # join the ink that is close to the barcode, then further and further, until the block is large enough to be a label
    for reach in REACHES:
        joined = ink.filter(ImageFilter.MaxFilter(reach))
        ImageDraw.floodfill(joined, (min(ink.width - 1, int(main.x * ink.width)), min(ink.height - 1, int(main.y * ink.height))), 128)
        box = ImageChops.darker(ink, joined.point(lambda v: 255 if v == 128 else 0)).getbbox() or (0, 0, ink.width, ink.height)
        if (box[2] - box[0]) * (box[3] - box[1]) >= ENOUGH * ink.width * ink.height:
            break
    x0, y0, x1, y1 = (v * CELL for v in box)
    m = CELL // 2
    box = [max(0.0, (x0 - m) / image.width), max(0.0, (y0 - m) / image.height),
           min(1.0, (x1 + m) / image.width), min(1.0, (y1 + m) / image.height)]
    wide = (x1 - x0) > (y1 - y0)
    inside = [c for c in codes if box[0] <= c.x <= box[2] and box[1] <= c.y <= box[3] and c.type not in MATRIX] or [main]
    turns = (90, 270) if wide else (0, 180)
    rotate = max(turns, key=lambda r: sum((c.angle + r) % 360 == 0 for c in inside))
    return {"box": [round(v, 4) for v in box], "rotate": rotate}
