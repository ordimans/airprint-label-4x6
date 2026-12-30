"""Label templates: small JSON files that say how to recognise a shipping label (its barcodes) and where to cut it.

Built-in templates live in app/templates/. User templates live in USER_DIR and win over a built-in one with the same id.
Coordinates are fractions of the page (0 to 1) from its top-left corner, so they contain nothing personal and can be shared.
"""
import json
import os
import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path

BUILTIN_DIR = Path(__file__).parent / "templates"
USER_DIR = Path(os.environ.get("TEMPLATES_DIR", "/data/templates"))
MATRIX = {"Aztec", "DataMatrix", "QRCode", "MicroQRCode", "MaxiCode"}      # square codes: their reading direction is not used
ID = re.compile(r"[a-z0-9][a-z0-9-]{0,59}")


class TemplateError(ValueError):
    pass


@dataclass(frozen=True)
class Code:
    type: str
    length: int            # number of characters; 0 = any
    x: float               # centre of the code
    y: float
    angle: int             # clockwise: 0, 90, 180 or 270
    value: str = ""        # only when read from a page, never stored


@dataclass(frozen=True)
class Crop:
    box: tuple             # left, top, right, bottom
    rotate: int            # clockwise quarter turns in degrees, applied after the cut


@dataclass(frozen=True)
class Template:
    id: str
    name: str
    page: str              # "portrait" or "landscape"
    barcodes: tuple        # all of them must be found
    labels: tuple          # one 4x6 label per crop
    equivalent: tuple = () # ids of templates that describe the same label on a turned page
    builtin: bool = False


def _number(value, low, high, what):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
        raise TemplateError(f"{what} must be a number between {low} and {high}")
    return value


def _angle(value, what):
    if value not in (0, 90, 180, 270) or isinstance(value, bool):
        raise TemplateError(f"{what} must be 0, 90, 180 or 270")
    return int(value)


def _items(data, key, most):
    items = data.get(key)
    if not isinstance(items, list) or not 1 <= len(items) <= most or not all(isinstance(i, dict) for i in items):
        raise TemplateError(f"{key} must be a list of 1 to {most} objects")
    return items


def parse(data, id: str, builtin: bool = False) -> Template:
    if not isinstance(data, dict):
        raise TemplateError("a template must be a JSON object")
    if not ID.fullmatch(id):
        raise TemplateError("the file name may only contain a-z, 0-9 and -")
    name = data.get("name")
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80:
        raise TemplateError("name must have 1 to 80 characters")
    if data.get("page") not in ("portrait", "landscape"):
        raise TemplateError("page must be portrait or landscape")
    codes = []
    for c in _items(data, "barcodes", 6):
        if not isinstance(c.get("type"), str) or not re.fullmatch(r"[A-Za-z0-9]{2,30}", c["type"]):
            raise TemplateError("barcode type is missing")
        codes.append(Code(c["type"], int(_number(c.get("length", 0), 0, 5000, "barcode length")), _number(c.get("x"), 0, 1, "barcode x"),
                          _number(c.get("y"), 0, 1, "barcode y"), _angle(c.get("angle", 0), "barcode angle")))
    crops = []
    for c in _items(data, "labels", 4):
        box = c.get("box")
        if not isinstance(box, list) or len(box) != 4:
            raise TemplateError("box must be [left, top, right, bottom]")
        box = tuple(_number(v, 0, 1, "box") for v in box)
        if box[2] - box[0] < 0.05 or box[3] - box[1] < 0.05:
            raise TemplateError("box is too small")
        crops.append(Crop(box, _angle(c.get("rotate", 0), "rotate")))
    equivalent = data.get("equivalent", [])
    if not isinstance(equivalent, list) or not all(isinstance(e, str) for e in equivalent):
        raise TemplateError("equivalent must be a list of template ids")
    return Template(id, name.strip(), data["page"], tuple(codes), tuple(crops), tuple(equivalent), builtin)


def to_json(t: Template) -> dict:
    data = {"name": t.name, "page": t.page,
            "barcodes": [{"type": c.type, "length": c.length, "x": round(c.x, 4), "y": round(c.y, 4), "angle": c.angle} for c in t.barcodes],
            "labels": [{"box": [round(v, 4) for v in c.box], "rotate": c.rotate} for c in t.labels]}
    if t.equivalent:
        data["equivalent"] = list(t.equivalent)
    return data


def dumps(t: Template) -> str:
    """JSON with one barcode or crop per line: easy to read and to compare in a pull request."""
    data = to_json(t)
    lines = []
    for key, value in data.items():
        if key in ("barcodes", "labels"):
            rows = ",\n".join("    " + json.dumps(v, ensure_ascii=False) for v in value)
            lines.append(f'  "{key}": [\n{rows}\n  ]')
        else:
            lines.append(f'  "{key}": {json.dumps(value, ensure_ascii=False)}')
    return "{\n" + ",\n".join(lines) + "\n}\n"


def _load_dir(folder: Path, builtin: bool) -> dict:
    found = {}
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        try:
            found[path.stem] = parse(json.loads(path.read_text("utf-8")), path.stem, builtin)
        except (OSError, ValueError) as e:                 # one bad file must not stop the others
            print(f"template {path.name} ignored: {e}", file=sys.stderr, flush=True)
    return found


def load_all() -> list:
    return list((_load_dir(BUILTIN_DIR, True) | _load_dir(USER_DIR, False)).values())


def slug(name: str) -> str:
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:50].strip("-") or "template"


def save(t: Template) -> Path:
    if not ID.fullmatch(t.id):
        raise TemplateError("bad template id")
    USER_DIR.mkdir(parents=True, exist_ok=True)
    path = USER_DIR / f"{t.id}.json"
    temporary = path.with_suffix(".tmp")
    temporary.write_text(dumps(t), "utf-8")
    temporary.replace(path)
    return path


def delete(id: str) -> bool:
    """User templates only. Deleting one that replaced a built-in template brings the built-in one back."""
    if not ID.fullmatch(id) or not (USER_DIR / f"{id}.json").is_file():
        return False
    (USER_DIR / f"{id}.json").unlink()
    return True
