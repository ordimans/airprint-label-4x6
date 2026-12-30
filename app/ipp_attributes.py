"""Writes the attributes that ippeveprinter announces to phones and computers.

Full sheets (A4, Letter) are announced next to 4x6, so that the phone sends the whole page and the cut is made here. Margins are 0, so that
the phone does not reduce the page. Only PDF and URF are accepted (see the Dockerfile).
"""
import os
import sys

SHEETS = {"a4": ("iso_a4_210x297mm", 21000, 29700), "letter": ("na_letter_8.5x11in", 21590, 27940), "4x6": ("na_index-4x6_4x6in", 10160, 15240)}
SIDES = ("bottom", "left", "right", "top")


def media_size(x: int, y: int) -> str:
    return f"{{ MEMBER integer x-dimension {x} MEMBER integer y-dimension {y} }}"


def media_col(name: str, x: int, y: int) -> str:
    margins = " ".join(f"MEMBER integer media-{s}-margin 0" for s in SIDES)
    return (f"{{ MEMBER keyword media-key {name} MEMBER collection media-size {media_size(x, y)} MEMBER keyword media-size-name {name} "
            f"{margins} MEMBER keyword media-source main MEMBER keyword media-type labels }}")


def attributes(default: str) -> str:
    sheets = [SHEETS[default], *(s for k, s in SHEETS.items() if k != default)]
    names, cols = ",".join(s[0] for s in sheets), ",".join(media_col(*s) for s in sheets)
    lines = [
        "boolean color-supported false", "integer copies-default 1", "rangeOfInteger copies-supported 1-50",
        "enum finishings-default 3", "enum finishings-supported 3", *(f"integer media-{s}-margin-supported 0" for s in SIDES),
        f"keyword media-supported {names}", f"keyword media-ready {names}", f"keyword media-default {sheets[0][0]}",
        "collection media-size-supported " + ",".join(media_size(x, y) for _, x, y in sheets),
        f"collection media-col-database {cols}", f"collection media-col-ready {cols}", f"collection media-col-default {media_col(*sheets[0])}",
        "keyword media-source-supported main", "keyword media-type-supported labels",
        "enum orientation-requested-default 3", "enum orientation-requested-supported 3,4,5,6",
        "keyword output-bin-default face-down", "keyword output-bin-supported face-down", "boolean page-ranges-supported false",
        "integer pages-per-minute 20", "keyword print-color-mode-default monochrome", "keyword print-color-mode-supported monochrome",
        "keyword print-content-optimize-default auto", "keyword print-content-optimize-supported auto",
        "enum print-quality-default 4", "enum print-quality-supported 4",
        "keyword print-rendering-intent-default auto", "keyword print-rendering-intent-supported auto",
        'text printer-device-id "MFG:Label;MDL:4x6 TSPL;CMD:PDF,URF;"', 'text printer-make-and-model "4x6 label printer"',
        "resolution printer-resolution-default 600dpi", "resolution printer-resolution-supported 600dpi",
        "keyword sides-default one-sided", "keyword sides-supported one-sided", "keyword urf-supported CP1,IS1,MT1,RS600,V1.4,W8"]
    return "".join(f"ATTR {line}\n" for line in lines)


if __name__ == "__main__":
    default = (os.environ.get("DEFAULT_SHEET") or "a4").lower()
    if default not in SHEETS:
        sys.exit(f"DEFAULT_SHEET must be one of: {', '.join(SHEETS)}")
    print(attributes(default), end="")
