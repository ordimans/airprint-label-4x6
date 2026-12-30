"""Small web page to create label templates with the mouse. Local network only: there is no password.

Nothing is stored except the templates themselves: the sample label stays in the browser and is sent again with each request.
"""
import base64
import binascii
import io
import json
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Semaphore

import labels
import printer
import templates
from labels import LabelError
from suggest import suggest
from templates import MATRIX, TemplateError

PORT = int(os.environ.get("WEB_PORT") or 8080)
PAGE = Path(__file__).parent / "static" / "index.html"
MAX_BODY = 30 * 1024 * 1024
WORK = Semaphore(2)                                  # drawing a page takes memory
HOST = re.compile(r"(\d{1,3}(\.\d{1,3}){3}|localhost|[a-z0-9-]+(\.local)?)(:\d+)?", re.I)


class Refused(Exception):
    """An answer the page can translate: a code and an optional detail."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(code)
        self.code, self.detail = code, detail


def _png(image) -> str:
    out = io.BytesIO()
    image.save(out, "PNG")
    return "data:image/png;base64," + base64.b64encode(out.getvalue()).decode()


def _sample(data: dict, turns: int) -> tuple:
    """(one upright page, number of pages) of the sample sent by the browser."""
    try:
        pdf = base64.b64decode(data["pdf"], validate=True)
        number = int(data.get("page", 0))
    except (KeyError, TypeError, ValueError, binascii.Error) as e:
        raise Refused("bad_request") from e
    pages = labels.pdf_pages(pdf)
    if not 0 <= number < len(pages):
        raise Refused("bad_request")
    return labels.upright(pages[number], turns % 4), len(pages)


def analyse(data: dict) -> dict:
    """The page, its barcodes and either the template that recognises it or a first guess."""
    pdf, count = _sample(data, 0)
    if labels.is_label(pdf):
        raise Refused("already_label")
    image = labels.render(pdf)
    codes = labels.read_codes(image)
    found = labels.recognise(codes, image.width > image.height, templates.load_all())
    turns, match = 0, None
    if found:
        match, turns, _ = found
        if turns:
            pdf, _ = _sample(data, turns)
            image, codes = labels.render(pdf), [labels.turn(c, turns) for c in codes]
    first = {"box": list(match.labels[0].box), "rotate": match.labels[0].rotate} if match else suggest(image, codes)
    crops = [{"box": list(c.box), "rotate": c.rotate} for c in match.labels] if match else [first]

    def used(c):
        if match:
            return any(labels._same(e, c) for e in match.barcodes)
        return first["box"][0] <= c.x <= first["box"][2] and first["box"][1] <= c.y <= first["box"][3]

    return {"pages": count, "turns": turns, "page": "landscape" if image.width > image.height else "portrait",
            "ratio": image.width / image.height, "image": _png(image.resize((image.width // 2, image.height // 2))),
            "barcodes": [{"type": c.type, "length": 0 if c.type in MATRIX else c.length, "x": c.x, "y": c.y, "angle": c.angle, "used": used(c)}
                         for c in codes],
            "labels": crops, "match": {"id": match.id, "name": match.name, "builtin": match.builtin} if match else None}


def check(data: dict) -> dict:
    """Cuts the sample with the template being edited and looks for problems. The template is not saved."""
    turns = int(data.get("turns", 0))
    known = templates.load_all()
    wanted = data.get("template")
    if not isinstance(wanted, dict):
        raise Refused("bad_request")
    if not wanted.get("barcodes"):
        raise Refused("no_barcode")
    id = data.get("id") or ""
    current = next((t for t in known if t.id == id), None)
    if not current:
        base = id = templates.slug(str(wanted.get("name") or ""))
        n = 2
        while any(t.id == id for t in known):
            id, n = f"{base}-{n}", n + 1
    else:
        wanted = {**wanted, "equivalent": list(current.equivalent)}
    template = templates.parse(wanted, id)
    pdf, _ = _sample(data, turns)
    width, height = labels.size(pdf)
    if (template.page == "landscape") != (width > height):
        raise Refused("bad_request")
    others = [t for t in known if t.id != id]
    codes = labels.read_codes(labels.render(pdf))
    found = labels.recognise(codes, width > height, [*others, template])
    problems = []
    if not found or found[0].id != id:
        clash = [t.name for t, _, _ in labels.matches(codes, width > height, others)]
        problems.append({"code": "conflict" if clash else "not_found", "detail": ", ".join(clash)})
    # the new template must not cast doubt on labels that are recognised today
    for other in others:
        if other.id not in template.equivalent and labels.matches(other.barcodes, other.page == "landscape", [template]):
            problems.append({"code": "too_wide", "detail": other.name})
    required = [next((c for c in codes if labels._same(e, c)), None) for e in template.barcodes]
    images, lost, blurred = labels.cut(pdf, template, [c for c in required if c])
    problems += [{"code": "lost", "detail": c.type} for c in lost]
    return {"id": id, "template": template, "images": images, "problems": problems, "warnings": sorted({c.type for c in blurred})}


def preview(data: dict) -> dict:
    result = check(data)
    return {"images": [_png(i) for i in result["images"]], "problems": result["problems"], "warnings": result["warnings"]}


def save(data: dict) -> dict:
    result = check(data)
    if result["problems"]:
        raise Refused(result["problems"][0]["code"], result["problems"][0]["detail"])
    templates.save(result["template"])
    print(f"template saved: {result['id']}", flush=True)
    return {"id": result["id"]}


def listing() -> dict:
    try:
        ready = bool(printer.find_device())
    except (LabelError, OSError):
        ready = False
    builtin = {p.stem for p in templates.BUILTIN_DIR.glob("*.json")}
    return {"mode": os.environ.get("MODE", "test"), "printer": ready, "name": os.environ.get("PRINTER_NAME", ""),
            "templates": [{"id": t.id, "name": t.name, "builtin": t.builtin, "replaces": not t.builtin and t.id in builtin,
                           "json": templates.dumps(t)} for t in sorted(templates.load_all(), key=lambda t: (t.builtin, t.name.lower()))]}


POSTS = {"/api/analyse": analyse, "/api/preview": preview, "/api/templates": save}


class Handler(BaseHTTPRequestHandler):
    server_version, sys_version = "labels", ""
    timeout = 60

    def log_message(self, *args):                    # no request log
        pass

    def reply(self, status: int, body: bytes, kind: str = "application/json") -> None:
        self.send_response(status)
        for name, value in (("Content-Type", f"{kind}; charset=utf-8"), ("Content-Length", str(len(body))), ("Cache-Control", "no-store"),
                            ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"), ("Referrer-Policy", "no-referrer"),
                            ("Content-Security-Policy", "default-src 'none'; img-src data:; style-src 'unsafe-inline'; "
                             "script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'none'")):
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def answer(self, status: int, data) -> None:
        self.reply(status, json.dumps(data, ensure_ascii=False).encode())

    def allowed(self, change: bool) -> bool:
        """No password, so other web sites opened in the same browser must be kept out: the address must be a local one (DNS
        rebinding) and changes need a header that another site cannot send (cross-site requests)."""
        if HOST.fullmatch(self.headers.get("Host", "")) and (not change or self.headers.get("X-Label-Editor") == "1"):
            return True
        self.answer(403, {"error": "forbidden", "detail": ""})
        return False

    def do_GET(self):
        if not self.allowed(False):
            return
        if self.path == "/":
            self.reply(200, PAGE.read_bytes(), "text/html")
        elif self.path == "/api/templates":
            self.answer(200, listing())
        else:
            self.answer(404, {"error": "not_found_page", "detail": ""})

    def do_POST(self):
        if not self.allowed(True):
            return
        action = POSTS.get(self.path)
        length = self.headers.get("Content-Length", "")
        if not action or not length.isdigit():
            return self.answer(404, {"error": "bad_request", "detail": ""})
        if int(length) > MAX_BODY:
            self.close_connection = True
            return self.answer(413, {"error": "too_big", "detail": ""})
        try:
            data = json.loads(self.rfile.read(int(length)))
            if not isinstance(data, dict):
                raise Refused("bad_request")
            with WORK:
                self.answer(200, action(data))
        except Refused as e:
            self.answer(422, {"error": e.code, "detail": e.detail})
        except TemplateError as e:
            self.answer(422, {"error": "bad_template", "detail": str(e)})
        except LabelError as e:
            self.answer(422, {"error": "bad_pdf", "detail": str(e)})
        except (ValueError, TypeError):
            self.answer(400, {"error": "bad_request", "detail": ""})
        except Exception as e:  # noqa: BLE001 - one bad file must not stop the server
            print(f"editor: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
            self.answer(500, {"error": "failed", "detail": ""})

    def do_DELETE(self):
        if not self.allowed(True):
            return
        done = templates.delete(self.path.removeprefix("/api/templates/"))
        self.answer(200 if done else 404, {"deleted": done})


if __name__ == "__main__":
    print(f"label editor on port {PORT}", flush=True)
    ThreadingHTTPServer(("", PORT), Handler).serve_forever()
