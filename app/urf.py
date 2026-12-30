"""URF picture ("image/urf", Apple's AirPrint raster) -> PDF, one page per picture, at its real size and without loss."""
import io
import struct

from PIL import Image
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

MODES = {8: "L", 24: "RGB"}


def urf_pages(data: bytes):
    """(image, dpi) for each page. Format: "UNIRAST\\0", page count, then for each page a 32-byte header and packed lines."""
    if data[:8] != b"UNIRAST\0":
        raise ValueError("not a URF file")
    position = 12
    while position + 32 <= len(data):
        bits, _, _, _, _, _, width, height, dpi = struct.unpack(">BBBBIIIII", data[position:position + 24])
        position += 32
        if bits not in MODES or not 0 < width <= 20000 or not 0 < height <= 40000 or not 0 < dpi <= 2400:
            raise ValueError(f"unsupported URF page ({bits} bits, {width} x {height}, {dpi} dpi)")
        size, page, lines = bits // 8, bytearray(), 0
        while lines < height:
            repeat = data[position] + 1
            position += 1
            line = bytearray()
            while len(line) < width * size:
                code = data[position]
                position += 1
                if code == 128:                      # the rest of the line is white
                    line += b"\xff" * (width * size - len(line))
                elif code < 128:                     # one dot, repeated
                    line += data[position:position + size] * (code + 1)
                    position += size
                else:                                # different dots
                    n = (257 - code) * size
                    line += data[position:position + n]
                    position += n
            if len(line) != width * size:
                raise ValueError("damaged URF line")
            page += line * min(repeat, height - lines)
            lines += repeat
        yield Image.frombytes(MODES[bits], (width, height), bytes(page)), dpi


def images_to_pdf(pages) -> bytes:
    out = io.BytesIO()
    c = canvas.Canvas(out)
    for image, dpi in pages:
        size = (image.width * 72 / dpi, image.height * 72 / dpi)
        c.setPageSize(size)
        c.drawImage(ImageReader(image.convert("L")), 0, 0, *size)
        c.showPage()
    c.save()
    return out.getvalue()


def urf_to_pdf(data: bytes) -> bytes:
    return images_to_pdf(urf_pages(data))            # page by page: one A4 at 600 dpi takes 35 MB of memory
