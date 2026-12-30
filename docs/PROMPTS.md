# Prompts

For an AI assistant that can read files and run commands, such as [Claude Code](https://claude.com/claude-code). The prompt that installs and configures the
project is in the [README](../README.md#let-an-ai-assistant-do-it).

Pour un assistant IA capable de lire des fichiers et de lancer des commandes, comme Claude Code. Le prompt qui installe et configure le projet est dans le
[README en français](../README.fr.md#le-faire-faire-par-un-assistant-ia).

## Add a carrier

```text
In this copy of airprint-label-4x6, add a template for the label in the PDF I give you (path: ...). Read the "Adding a label" part of README.md and
app/templates.py first. Read the barcodes with labels.read_codes, choose the ones that every label of this kind has in the same place, and leave
out those that may be missing. Write one JSON file in data/templates. Check with labels.prepare that this PDF is cropped, that the picture is
upright and complete, and that the included templates still pass the tests. If I have a second label of the same kind, check it too. Show me the
picture before finishing. The PDF shows addresses: do not copy it into the repository, do not send it anywhere, and put nothing from it in the JSON
file except types, lengths and positions.
```

## Build a similar project from nothing

For another printer language, another label size or another way of working.

```text
Build a Docker container for a Linux machine that makes my USB label printer (model: ..., language: TSPL / ZPL / ..., resolution: ..., label size:
...) available in AirPrint, and that crops full-page shipping labels by itself.

- Network: local only, with its own address (macvlan). Announce the printer with Avahi and receive jobs with ippeveprinter. iPhones need TLS (-K) and
  _universal; announce A4 and Letter next to the label size, with margins at 0, and PDF and URF as formats.
- Cropping: recognise each page by the type, length, position and direction of its barcodes, in the four directions. One JSON file per label. Read the
  barcodes again after the cut. In case of doubt, print the whole page, reduced: never guess.
- Drawing: at the resolution of the printer, pure black and white, no dithering.
- USB: open the device for one label at a time, try again when it is busy, wait until it is ready before closing it, and never send again a label that
  has started.
- A small web page to create a template with the mouse, with a preview. It must refuse a template that cuts a barcode or matches another label.
- Privacy: documents in memory, erased after printing, no document names in the log, no real label in the repository. Tests use invented labels.
- Start in a test mode that saves pictures instead of printing. Print on paper only when I agree, one label first.

Before writing code, check my machine without changing anything, and tell me what could prevent this from working.
```

---

## Ajouter un transporteur

```text
Dans cette copie d'airprint-label-4x6, ajoute un modèle pour le bordereau du PDF que je te donne (chemin : ...). Lis d'abord la partie « Ajouter un bordereau »
de README.fr.md et app/templates.py. Lis les codes-barres avec labels.read_codes, choisis ceux que tous les bordereaux de ce type ont au même endroit, et
écarte ceux qui peuvent manquer. Écris un fichier JSON dans data/templates. Vérifie avec labels.prepare que ce PDF est recadré, que l'image est à l'endroit et
complète, et que les modèles inclus passent toujours les tests. Si j'ai un deuxième bordereau du même type, vérifie-le aussi. Montre-moi l'image avant de
terminer. Le PDF montre des adresses : ne le copie pas dans le dépôt, ne l'envoie nulle part, et ne mets rien de son contenu dans le fichier JSON, sauf les types,
les longueurs et les positions.
```

## Refaire un projet semblable à partir de rien

Pour un autre langage d'imprimante, une autre taille d'étiquette ou un autre fonctionnement.

```text
Construis un conteneur Docker pour une machine Linux qui rend mon imprimante d'étiquettes USB (modèle : ..., langage : TSPL / ZPL / ..., résolution : ...,
taille d'étiquette : ...) disponible en AirPrint, et qui recadre tout seul les bordereaux d'envoi en page entière.

- Réseau : local seulement, avec sa propre adresse (macvlan). Annonce l'imprimante avec Avahi et reçois les documents avec ippeveprinter. L'iPhone exige TLS (-K)
  et _universal ; annonce l'A4 et le Letter en plus de la taille d'étiquette, avec des marges à 0, et les formats PDF et URF.
- Recadrage : reconnais chaque page au type, à la longueur, à la position et au sens de ses codes-barres, dans les quatre sens. Un fichier JSON par bordereau.
  Relis les codes-barres après la coupe. En cas de doute, imprime la page entière réduite : jamais de coupe au hasard.
- Rendu : à la résolution de l'imprimante, noir et blanc pur, sans tramage.
- USB : ouvre le périphérique pour une seule étiquette à la fois, réessaie s'il est occupé, attends qu'il soit prêt avant de le fermer, et ne renvoie jamais une
  étiquette commencée.
- Une petite page web pour créer un modèle à la souris, avec un aperçu. Elle doit refuser un modèle qui coupe un code-barres ou qui correspond à un autre bordereau.
- Vie privée : documents en mémoire, effacés après l'impression, pas de nom de document dans le journal, aucun vrai bordereau dans le dépôt. Les tests utilisent des
  étiquettes inventées.
- Commence par un mode test qui enregistre des images au lieu d'imprimer. N'imprime sur papier qu'avec mon accord, une seule étiquette d'abord.

Avant d'écrire du code, vérifie ma machine sans rien modifier, et dis-moi ce qui pourrait empêcher que cela marche.
```
