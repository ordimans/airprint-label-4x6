"""USB label printer that speaks TSPL. The device is opened for one label at a time, so other programs can share the printer."""
import errno
import os
import select
import time
from pathlib import Path

from labels import HEIGHT, WIDTH, LabelError

DEVICE = os.environ.get("USB_DEVICE", "")            # empty: first USB printer found in /dev/usb
DENSITY = int(os.environ.get("DENSITY") or 8)        # 0 (light) to 15 (dark)
GAP_MM = float(os.environ.get("GAP_MM") or 3)        # space between two labels on the roll
WRITE_TIMEOUT = 60
WAIT_BUSY = 300                                      # seconds of retries while another program prints
WAIT_ABSENT = 20                                     # printer switched off or unplugged


def tspl(image) -> bytes:
    """One label. In BITMAP, bit 0 is a black dot and bit 1 is white, like Pillow's "1" images."""
    head = f"SIZE 102 mm,152 mm\r\nGAP {GAP_MM:g} mm,0 mm\r\nDENSITY {DENSITY}\r\nCLS\r\nBITMAP 0,0,{WIDTH // 8},{HEIGHT},1,"
    return head.encode() + image.tobytes() + b"\r\nPRINT 1,1\r\n"


def find_device() -> str:
    """"lp0" on most systems; Synology names it after the printer ("vendor:product:serial number")."""
    if DEVICE:
        return DEVICE
    folder = Path("/dev/usb")
    found = sorted(p for p in folder.iterdir() if p.is_char_device() and os.major(p.stat().st_rdev) == 180) if folder.is_dir() else []
    if not found:
        raise LabelError("Printer switched off or unplugged")
    return str(found[0])


def open_device() -> int:
    start = time.monotonic()
    while True:
        try:
            return os.open(find_device(), os.O_WRONLY | os.O_NONBLOCK)
        except (OSError, LabelError) as e:
            busy = getattr(e, "errno", None) == errno.EBUSY
            if time.monotonic() - start > (WAIT_BUSY if busy else WAIT_ABSENT):
                raise LabelError("Printer used by another program" if busy else "Printer switched off or unplugged") from e
            time.sleep(0.3)


def _wait_ready(device: int) -> None:
    if not select.select([], [device], [], WRITE_TIMEOUT)[1]:
        raise TimeoutError


def _write(device: int, data: bytes) -> None:
    view = memoryview(data)
    while view:
        _wait_ready(device)
        try:
            view = view[os.write(device, view[:8192]):]
        except BlockingIOError:
            time.sleep(0.05)
    # The Linux driver reports the last packet as written before it is sent, and cancels it if the device is closed:
    # without this wait, the last label loses its end and its print order.
    _wait_ready(device)


def send(image) -> float:
    """Prints one label and returns how long the printer was held. A label that has started is never sent again: it could come out twice."""
    data = tspl(image)
    device = open_device()
    start = time.monotonic()
    try:
        _write(device, data)
    except OSError as e:                             # includes TimeoutError
        raise LabelError("The printer stopped while printing: check the roll and the cover") from e
    finally:
        os.close(device)
    return time.monotonic() - start
