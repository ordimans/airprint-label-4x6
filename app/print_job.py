"""Started by ippeveprinter for each document: prepares the labels, then prints them (MODE=print) or saves them (MODE=test)."""
import glob
import os
import shutil
import sys
import time
from pathlib import Path

import labels
import urf
from labels import LabelError
from printer import send

MODE = os.environ.get("MODE", "test")
OUTPUT = Path(os.environ.get("TEST_OUTPUT_DIR", "/data/test-output"))
OPTIONS = ("IPP_COPIES", "IPP_MEDIA", "IPP_MEDIA_COL", "IPP_PRINT_SCALING", "IPP_ORIENTATION_REQUESTED", "IPP_PAGE_RANGES")


def log(text: str) -> None:
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}"
    try:
        with open("/proc/1/fd/1", "w") as out:              # the container's log
            print(line, file=out, flush=True)
    except OSError:
        print("INFO:", line, file=sys.stderr, flush=True)


def page_numbers(text: str, total: int) -> list:
    """"1-2,4" -> [0, 1, 3]; empty: every page."""
    if not text:
        return list(range(total))
    chosen = []
    for part in text.split(","):
        first, _, last = part.partition("-")
        chosen += range(int(first) - 1, min(int(last or first), total))
    return chosen


def main(path: str) -> None:
    data = Path(path).read_bytes()
    kind = {b"%PDF": "pdf", b"UNIR": "urf"}.get(data[:4])
    # what the device asked for, without the name of the document or of the user
    options = {k[4:].lower(): os.environ[k][:80] for k in OPTIONS if k in os.environ}
    log(f"received: {os.environ.get('CONTENT_TYPE')} ({kind}, {len(data) // 1024} KB) {options}")
    if MODE != "print":
        folder = OUTPUT / time.strftime("%Y%m%d-%H%M%S")
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copy(path, folder / f"received.{kind or 'unknown'}")
    if kind is None:
        raise LabelError("Unsupported document format")
    pages = labels.prepare(urf.urf_to_pdf(data) if kind == "urf" else data)
    for number, page in enumerate(pages, 1):
        log(f"page {number}: {page.note}, {len(page.images)} label(s)")
    images = [i for n in page_numbers(os.environ.get("IPP_PAGE_RANGES", ""), len(pages)) for i in pages[n].images]
    images *= max(1, min(50, int(os.environ.get("IPP_COPIES") or 1)))
    for number, image in enumerate(images, 1):
        if MODE == "print":
            log(f"label {number}/{len(images)} sent, printer held for {send(image):.2f} s")
        else:
            image.save(folder / f"label-{number}.png")
        print(f"ATTR: job-impressions-completed={number}", file=sys.stderr, flush=True)
    if MODE != "print":
        log(f"TEST MODE: {len(images)} label(s) saved, nothing was printed")


if __name__ == "__main__":
    source = Path(sys.argv[1])
    try:
        main(sys.argv[1])
    except Exception as e:  # noqa: BLE001 - the phone must see the failure
        log(f"FAILED: {type(e).__name__}: {e}")
        print(f"ERROR: {e}", file=sys.stderr, flush=True)
        sys.exit(1)
    finally:
        for left in source.parent.glob(glob.escape(source.stem) + ".*"):
            left.unlink(missing_ok=True)                   # customers' addresses: nothing stays after the job
