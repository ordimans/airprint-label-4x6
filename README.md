# AirPrint for USB 4x6 label printers, with automatic cropping

[Français](README.fr.md)

Print a shipping label from an iPhone, an iPad or a Mac on a USB label printer plugged into a NAS or a small Linux machine. No app, no
driver, no cloud. If the label is on a full A4 page, it is cropped to 4x6 by itself.

![The template page: the label on the A4 page on the left, the 4x6 result on the right](docs/editor.png)

- **AirPrint**: the printer shows up in the usual print window.
- **Automatic cropping**: the page is recognised by its barcodes, cut, turned if needed and fitted to 4x6.
- **Never a guess**: an unknown page is printed whole and reduced. After a cut, the barcodes are read again; if one is missing, the whole page
  is printed instead.
- **Your own labels**: a web page on your network lets you add a label with the mouse, without code.
- **Private**: everything stays on your machine. Documents are kept in memory and erased after printing.

## Labels recognised

| Carrier | Seen on | Countries |
|---|---|---|
| Mondial Relay / InPost | Vinted, Leboncoin, eBay | France |
| Mondial Relay | Vinted | Belgium, Spain, Italy, Netherlands, Germany |
| Mondial Relay + An Post (two labels) | Vinted | Ireland |
| Colissimo | Vinted, Leboncoin, eBay | France |
| Chronopost Shop2Shop / Chrono Relais | Leboncoin, Vinted | France, Belgium, Spain, Italy |
| DHL Express | Vinted | Belgium |

These were checked with real labels in December 2026. Carriers change their labels from time to time: the page is then printed whole until the
template is updated. A page that is already 4x6 is printed as it is.

## What you need

- A **USB label printer that understands TSPL**, with 4x6 inch (100 x 150 mm) labels. Many thermal printers do; look for "TSPL" in the data
  sheet. Printers that only understand ZPL, EPL or ESC/POS do not work.
- A **Linux machine with Docker** that is always on, connected **by cable**: the container has its own network address (macvlan), which does not
  work over Wi-Fi in most cases. Docker Desktop on Mac or Windows does not work.
- The printer must appear in `/dev/usb` on that machine.

| | Tested | Should work, not tested |
|---|---|---|
| Printer | Munbyn ITPP941, 203 dpi | other TSPL printers, 300 dpi with `DPI=300` |
| Machine | Synology NAS, DSM 7.4, x86_64, existing macvlan network | other NAS, Linux PC, Raspberry Pi (64-bit), new macvlan network |
| Device | iPhone, Mac | iPad |

If you try something in the last column, please say how it went in an issue.

## Installation

```sh
git clone https://github.com/ordimans/airprint-label-4x6.git
cd airprint-label-4x6
cp .env.example .env        # then edit it: address, network card, name
docker compose up -d --build
```

1. In `.env`, choose a **free address** outside the range your router gives out, and check the network card with `ip route | grep default`.
2. If the machine already has a macvlan network (Pi-hole, Home Assistant...), use the two `COMPOSE_FILE` and `LAN_NETWORK` lines of `.env`: Docker
   accepts only one per network card.
3. The first start is in **test mode**: nothing is printed. Print a label from your phone, then look at the pictures in `data/test-output`.
4. When they are right, set `MODE=print` in `.env` and run `docker compose up -d` again. The test pictures, which show addresses, are erased at that
   moment.

On a Synology, use SSH and put `sudo` before `docker`. The machine that runs the container cannot reach its address: this is how macvlan works.
Test from a phone or another computer.

### Let an AI assistant do it

Paste this into an assistant that can run commands, such as [Claude Code](https://claude.com/claude-code):

```text
I want to install https://github.com/ordimans/airprint-label-4x6 at home: it makes a USB 4x6 label printer available in AirPrint and crops
A4 shipping labels to 4x6 by itself. Read its README.md, .env.example and docker-compose.yml first, then guide me one step at a time.

1. Ask me for: the machine that will run it (NAS, Raspberry Pi, Linux PC), how you can reach it (SSH, or commands that I copy), the model of
   my printer, and the sites and carriers I use.
2. Check, without changing anything: Docker and Docker Compose, the processor, the printer in /dev/usb, the network card (ip route), the
   local network, existing macvlan networks (docker network ls), and whether another program uses the printer. Look up whether my printer
   understands TSPL and its resolution. If something blocks the installation, tell me before going further.
3. Propose a free address outside the DHCP range, let me confirm it, then write .env with MODE=test. Never change the settings of
   the machine, of its print service or of another container without my agreement.
4. Build and start the container, read its log, and check from another device that the printer and http://IP_ADDRESS:8080 answer.
5. Have me print one real label from my phone. Look at the pictures in data/test-output with me: right label, right direction, whole
   barcodes. Nothing must come out of the printer at this stage.
6. For each label that is not recognised, help me create a template with the web page. Shipping labels show people's addresses: do not send
   them to any online service, do not commit them, and delete the test files at the end.
7. Only when I agree, set MODE=print, restart, and print a single label. Then tell me how to stop, update and remove everything.
```

Two more prompts, to add a carrier and to build a similar project from nothing, are in [docs/PROMPTS.md](docs/PROMPTS.md).

## Adding a label

Open `http://IP_ADDRESS:8080` from a computer or a phone.

1. Drop the full-page PDF of the label. Its barcodes are found and a frame is proposed.
2. Adjust the frame, turn it if needed, and choose which barcodes identify this label. The 4x6 result is shown on the right.
3. Give it a name and save. The next label of this kind is cropped by itself.

Saving is refused if a barcode is cut, or if the label could be confused with another one. A page without a barcode cannot be recognised.

Your templates are in `data/templates`. One file per label, only positions, no address:

```json
{
  "name": "Colissimo (Vinted, Leboncoin)",
  "page": "landscape",
  "barcodes": [
    {"type": "Code128", "length": 28, "x": 0.235, "y": 0.645, "angle": 0},
    {"type": "Aztec", "length": 0, "x": 0.345, "y": 0.395, "angle": 0}
  ],
  "labels": [
    {"box": [0, 0, 0.5, 1], "rotate": 0}
  ]
}
```

`x`, `y` and `box` (left, top, right, bottom) are fractions of the page from its top left corner. `length` is the number of characters, 0 for any.
`rotate` turns the label clockwise. Several entries in `labels` print several labels.

**Share it**: click Download, add the file to `app/templates/` and open a pull request, or paste it in an issue. Never post a real label, even
with names hidden: barcodes contain data too.

## Security

- The printer and the web page are open to everyone **on your local network**, without a password, like most home printers. Never open their
  ports to the Internet.
- Put `WEB=off` in `.env` when you do not need the web page.
- The container can only reach USB printers, and opens the printer only while a label is being sent (less than a second): other programs can go on using it.

## Troubleshooting

| Problem | What to do |
|---|---|
| The printer does not show up | Phone and machine must be on the same network, without a guest network or "client isolation". Read `docker logs airprint-label`. |
| `Pool overlaps` or `network ... conflicts` at start | A macvlan network already exists: see step 2 of the installation. |
| `Printer switched off or unplugged` | Run `ls /dev/usb` on the machine. If it is empty, check the cable, then `sudo modprobe usblp`. |
| `Printer used by another program` | Another program keeps the printer open. The label waits up to 5 minutes. |
| The whole page comes out, reduced | The label is not recognised: add it with the web page. The log says why. |
| Too light, too dark, or shifted from label to label | Change `DENSITY` or `GAP_MM`, then `docker compose up -d`. Calibrate the roll with the printer's button. |
| `Currently printing another job` | One document at a time. Print again when the first one is out. |

**Update**: `git pull && docker compose up -d --build`. **Remove**: `docker compose down`, then delete the folder (with `sudo`: `data` belongs to root). Nothing is installed on the machine itself.

## How it works

`ippeveprinter` (from CUPS) and Avahi announce an AirPrint printer that takes A4, Letter and 4x6 pages. The phone sends the original page, as a
PDF. The barcodes are read with zxing-cpp and compared with the templates, in the four directions. The page is cut with pypdf, drawn by
Poppler, turned into pure black and white without dithering, and sent to the printer in TSPL. The build changes one text in `ippeveprinter`, so
that it announces PDF.

Tests use invented labels: `docker run --rm airprint-label-4x6 python -m unittest discover -s /tests`.

## License

[MIT](LICENSE). This project has no link with the carriers, web sites and brands named here; their names belong to their owners.
