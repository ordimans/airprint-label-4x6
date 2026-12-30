"""python -m unittest discover -s tests      (needs poppler: pdftoppm)"""
import base64
import errno
import http.client
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stderr
from dataclasses import replace
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

FOLDER = tempfile.TemporaryDirectory()
os.environ["TEMPLATES_DIR"] = FOLDER.name
sys.path[:0] = [str(Path(__file__).parents[1] / "app"), str(Path(__file__).parent)]

from PIL import Image
from pypdf import PdfReader, PdfWriter

import ipp_attributes
import labels
import printer
import templates
import urf
import web
from fake_labels import draw

BUILTIN = {t.id: t for t in templates.load_all()}
NEW = {"name": "Test Carrier", "page": "portrait", "barcodes": [{"type": "Code128", "length": 18, "x": 0.3, "y": 0.3, "angle": 0}],
       "labels": [{"box": [0.05, 0.05, 0.55, 0.55], "rotate": 0}]}


def turned(pdf: bytes, angle: int) -> bytes:
    writer = PdfWriter()
    writer.add_page(PdfReader(io.BytesIO(pdf)).pages[0].rotate(angle))
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def as_urf(image: Image.Image, dpi: int) -> bytes:
    """Simple URF writer: every line is written dot by dot, without repeats."""
    image = image.convert("L")
    out = bytearray(b"UNIRAST\0" + (1).to_bytes(4, "big") + bytes([8, 0, 1, 4]) + bytes(8))
    out += image.width.to_bytes(4, "big") + image.height.to_bytes(4, "big") + dpi.to_bytes(4, "big") + bytes(8)
    for y in range(image.height):
        line = image.crop((0, y, image.width, y + 1)).tobytes()
        out.append(0)
        for x in range(0, len(line), 128):
            part = line[x:x + 128]
            out += (bytes([0]) if len(part) == 1 else bytes([257 - len(part)])) + part
    return bytes(out)


class Recognition(unittest.TestCase):
    def test_every_template_in_every_direction(self):
        for t in BUILTIN.values():
            for angle in (0, 90, 180, 270):
                with self.subTest(template=t.id, angle=angle):
                    page, = labels.prepare(turned(draw(t), angle))
                    self.assertIn(page.template, (t.id, *t.equivalent))
                    self.assertEqual(len(page.images), len(t.labels))
                    self.assertEqual({i.size for i in page.images}, {(816, 1218)})
                    found = [c for i in page.images for c in labels.read_codes(i.convert("L"))]
                    self.assertEqual({c.angle for c in found if c.type == "Code128"}, {0}, "the label must be upright")

    def test_picture_sent_by_the_phone(self):
        t = BUILTIN["colissimo"]
        page, = labels.prepare(urf.urf_to_pdf(as_urf(labels.render(draw(t), 300), 300)))
        self.assertEqual(page.template, t.id)

    def test_unknown_label_is_printed_whole(self):
        page, = labels.prepare(draw(templates.parse(NEW, "new")))
        self.assertEqual((page.template, len(page.images)), ("", 1))
        self.assertIn("whole page", page.note)

    def test_doubt_is_printed_whole(self):
        t = BUILTIN["colissimo"]
        page, = labels.prepare(draw(t), [t, replace(t, id="other")])
        self.assertIn("not recognised", page.note)

    def test_barcode_cut_is_printed_whole(self):
        t = BUILTIN["colissimo"]
        page, = labels.prepare(draw(t), [replace(t, labels=(templates.Crop((0, 0, 0.5, 0.6), 0),))])
        self.assertIn("missing after the cut", page.note)

    def test_4x6_is_not_cropped(self):
        label = labels.crop(draw(BUILTIN["colissimo"]), (0, 0, 0.5, 1))
        page, = labels.prepare(label)
        self.assertIn("already", page.note)

    def test_blank_page_and_damaged_file(self):
        writer = PdfWriter()
        writer.add_blank_page(595, 842)
        out = io.BytesIO()
        writer.write(out)
        self.assertEqual(labels.prepare(out.getvalue())[0].images, [])
        with self.assertRaises(labels.LabelError):
            labels.prepare(b"%PDF-1.4 nothing")


class Templates(unittest.TestCase):
    def test_bad_templates_are_refused(self):
        for change in ({"name": ""}, {"page": "a4"}, {"barcodes": []}, {"labels": []}, {"labels": [{"box": [0, 0, 2, 1]}]},
                       {"labels": [{"box": [0.5, 0, 0.4, 1]}]}, {"labels": [{"box": [0, 0, 1, 1], "rotate": 45}]}):
            with self.subTest(change), self.assertRaises(templates.TemplateError):
                templates.parse({**NEW, **change}, "x")
        with self.assertRaises(templates.TemplateError):
            templates.parse(NEW, "../x")

    def test_files_are_written_as_they_are_read(self):
        for t in BUILTIN.values():
            self.assertEqual(templates.dumps(t), (templates.BUILTIN_DIR / f"{t.id}.json").read_text("utf-8"))

    def test_a_damaged_file_does_not_stop_the_others(self):
        bad = Path(FOLDER.name, "bad.json")
        bad.write_text("{")
        try:
            with redirect_stderr(io.StringIO()):
                self.assertEqual(len(templates.load_all()), len(BUILTIN))
        finally:
            bad.unlink()


class Printing(unittest.TestCase):
    def test_tspl(self):
        data = printer.tspl(Image.new("1", (labels.WIDTH, labels.HEIGHT), 1))
        self.assertTrue(data.startswith(b"SIZE 102 mm,152 mm\r\nGAP 3 mm,0 mm\r\nDENSITY 8\r\nCLS\r\nBITMAP 0,0,102,1218,1,\xff"))
        self.assertTrue(data.endswith(b"\xff\r\nPRINT 1,1\r\n"))

    def test_busy_printer_is_tried_again(self):
        answers = [OSError(errno.EBUSY, "busy"), OSError(errno.EBUSY, "busy"), 7]
        with mock.patch("printer.find_device", return_value="/dev/usb/lp0"), mock.patch("os.open", side_effect=answers), mock.patch("time.sleep"):
            self.assertEqual(printer.open_device(), 7)

    def test_attributes(self):
        text = ipp_attributes.attributes("letter")
        self.assertIn("ATTR keyword media-default na_letter_8.5x11in\n", text)
        self.assertEqual(text.count("{"), text.count("}"))

    def test_job_in_test_mode(self):
        with tempfile.TemporaryDirectory() as folder:
            spool, out = Path(folder, "spool"), Path(folder, "out")
            spool.mkdir()
            document = spool / "1-label.pdf"
            document.write_bytes(draw(BUILTIN["colissimo"]))
            run = subprocess.run([sys.executable, str(Path(printer.__file__).with_name("print_job.py")), str(document)], capture_output=True, text=True,
                                 env={**os.environ, "MODE": "test", "TEST_OUTPUT_DIR": str(out), "IPP_COPIES": "2"})
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(len(list(out.glob("*/label-*.png"))), 2)
            self.assertFalse(document.exists(), "the document must be erased")


class Editor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), web.Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def call(self, method, path, body=None, **headers):
        c = http.client.HTTPConnection("127.0.0.1", self.server.server_port)
        c.request(method, path, json.dumps(body) if body is not None else None, {"X-Label-Editor": "1", **headers})
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, json.loads(data) if "json" in r.getheader("Content-Type") else data

    def test_create_use_and_delete_a_template(self):
        pdf = draw(templates.parse(NEW, "new"))
        body = {"pdf": base64.b64encode(pdf).decode(), "page": 0}
        status, found = self.call("POST", "/api/analyse", body)
        self.assertEqual((status, found["match"], found["page"]), (200, None, "portrait"))
        box, code = found["labels"][0]["box"], found["barcodes"][0]
        self.assertTrue(box[0] <= code["x"] <= box[2] and box[1] <= code["y"] <= box[3])
        body |= {"turns": 0, "id": "", "template": {**NEW, "barcodes": found["barcodes"], "labels": found["labels"]}}
        status, seen = self.call("POST", "/api/preview", body)
        self.assertEqual((status, seen["problems"], len(seen["images"])), (200, [], 1))
        self.assertEqual(self.call("POST", "/api/templates", body), (200, {"id": "test-carrier"}))
        self.assertEqual(labels.prepare(pdf)[0].template, "test-carrier")
        # the same label again: the first template is found, a second one would cast doubt
        self.assertEqual(self.call("POST", "/api/analyse", body)[1]["match"]["id"], "test-carrier")
        self.assertEqual(self.call("POST", "/api/templates", body)[1]["error"], "conflict")
        self.assertEqual(self.call("DELETE", "/api/templates/test-carrier")[0], 200)
        self.assertEqual(self.call("DELETE", "/api/templates/colissimo")[0], 404, "included templates cannot be deleted")

    def test_barcode_outside_the_frame_is_refused(self):
        body = {"pdf": base64.b64encode(draw(templates.parse(NEW, "new"))).decode(), "template": {**NEW, "labels": [{"box": [0.5, 0.5, 0.9, 0.9], "rotate": 0}]}}
        self.assertEqual(self.call("POST", "/api/templates", body)[1]["error"], "lost")

    def test_other_web_sites_are_kept_out(self):
        self.assertEqual(self.call("GET", "/", Host="evil.example.com")[0], 403)
        self.assertEqual(self.call("POST", "/api/templates", {}, **{"X-Label-Editor": ""})[0], 403)
        self.assertEqual(self.call("GET", "/")[0], 200)

    def test_bad_requests(self):
        self.assertEqual(self.call("POST", "/api/analyse", {"pdf": "%%"})[0], 422)
        self.assertEqual(self.call("POST", "/api/analyse", {"pdf": base64.b64encode(b"nothing").decode()})[1]["error"], "bad_pdf")
        self.assertEqual(self.call("GET", "/../labels.py")[0], 404)


if __name__ == "__main__":
    unittest.main()
