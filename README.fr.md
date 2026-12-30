# AirPrint pour imprimantes d'étiquettes 4x6 USB, avec recadrage automatique

[English](README.md)

Imprimez un bordereau d'envoi depuis un iPhone, un iPad ou un Mac sur une imprimante d'étiquettes USB branchée à un NAS ou à une petite machine
Linux. Sans application, sans pilote, sans cloud. Si le bordereau est sur une page A4 entière, il est recadré tout seul en 4x6.

![La page des modèles : le bordereau sur la page A4 à gauche, le résultat 4x6 à droite](docs/editor.fr.png)

- **AirPrint** : l'imprimante apparaît dans la fenêtre d'impression habituelle.
- **Recadrage automatique** : la page est reconnue à ses codes-barres, coupée, tournée si besoin et ajustée au format 4x6.
- **Jamais de coupe au hasard** : une page inconnue est imprimée entière et réduite. Après une coupe, les codes-barres sont relus ; s'il en manque
  un, c'est la page entière qui sort.
- **Vos propres bordereaux** : une page web sur votre réseau permet d'en ajouter un à la souris, sans code.
- **Privé** : tout reste sur votre machine. Les documents sont gardés en mémoire et effacés après l'impression.

## Bordereaux reconnus

| Transporteur | Vu sur | Pays |
|---|---|---|
| Mondial Relay / InPost | Vinted, Leboncoin, eBay | France |
| Mondial Relay | Vinted | Belgique, Espagne, Italie, Pays-Bas, Allemagne |
| Mondial Relay + An Post (deux étiquettes) | Vinted | Irlande |
| Colissimo | Vinted, Leboncoin, eBay | France |
| Chronopost Shop2Shop / Chrono Relais | Leboncoin, Vinted | France, Belgique, Espagne, Italie |
| DHL Express | Vinted | Belgique |

Vérifié avec de vrais bordereaux en décembre 2026. Les transporteurs changent parfois leurs bordereaux : la page sort alors entière, le temps de
mettre le modèle à jour. Une page déjà au format 4x6 est imprimée telle quelle.

## Ce qu'il faut

- Une **imprimante d'étiquettes USB qui comprend le TSPL**, avec des étiquettes 4x6 pouces (100 x 150 mm). C'est le cas de beaucoup d'imprimantes
  thermiques ; cherchez « TSPL » dans la fiche technique. Celles qui ne comprennent que le ZPL, l'EPL ou l'ESC/POS ne marchent pas.
- Une **machine Linux avec Docker**, toujours allumée et reliée **par câble** : le conteneur a sa propre adresse réseau (macvlan), ce qui ne marche
  généralement pas en Wi-Fi. Docker Desktop sur Mac ou Windows ne convient pas.
- L'imprimante doit apparaître dans `/dev/usb` sur cette machine.

| | Testé | Devrait marcher, non testé |
|---|---|---|
| Imprimante | Munbyn ITPP941, 203 dpi | autres imprimantes TSPL, 300 dpi avec `DPI=300` |
| Machine | NAS Synology, DSM 7.4, x86_64, réseau macvlan existant | autres NAS, PC Linux, Raspberry Pi (64 bits), nouveau réseau macvlan |
| Appareil | iPhone, Mac | iPad |

Si vous essayez quelque chose de la dernière colonne, dites dans une issue si cela marche.

## Installation

```sh
git clone https://github.com/ordimans/airprint-label-4x6.git
cd airprint-label-4x6
cp .env.example .env        # puis modifiez-le : adresse, carte réseau, nom
docker compose up -d --build
```

1. Dans `.env`, choisissez une **adresse libre**, hors de la plage distribuée par votre box, et vérifiez la carte réseau avec `ip route | grep default`.
2. Si la machine a déjà un réseau macvlan (Pi-hole, Home Assistant...), utilisez les deux lignes `COMPOSE_FILE` et `LAN_NETWORK` de `.env` : Docker
   n'en accepte qu'un par carte réseau.
3. Le premier lancement est en **mode test** : rien n'est imprimé. Imprimez un bordereau depuis le téléphone, puis regardez les images dans
   `data/test-output`.
4. Si elles sont bonnes, mettez `MODE=print` dans `.env` et relancez `docker compose up -d`. Les images de test, qui montrent des adresses, sont effacées à ce
   moment-là.

Sur un Synology, passez par SSH et mettez `sudo` devant `docker`. La machine qui fait tourner le conteneur ne peut pas joindre son adresse : c'est le
fonctionnement normal du macvlan. Testez depuis un téléphone ou un autre ordinateur.

### Le faire faire par un assistant IA

Collez ce texte dans un assistant capable de lancer des commandes, comme [Claude Code](https://claude.com/claude-code) :

```text
Je veux installer https://github.com/ordimans/airprint-label-4x6 chez moi : ce projet rend une imprimante d'étiquettes 4x6 USB disponible en
AirPrint et recadre tout seul les bordereaux A4 en 4x6. Lis d'abord README.fr.md, .env.example et docker-compose.yml, puis guide-moi une étape
à la fois.

1. Demande-moi : la machine qui le fera tourner (NAS, Raspberry Pi, PC Linux), comment tu peux y accéder (SSH, ou commandes que je copie), le
   modèle de mon imprimante, et les sites et transporteurs que j'utilise.
2. Vérifie, sans rien modifier : Docker et Docker Compose, le processeur, l'imprimante dans /dev/usb, la carte réseau (ip route), le réseau
   local, les réseaux macvlan existants (docker network ls), et si un autre programme utilise l'imprimante. Cherche si mon imprimante comprend
   le TSPL et quelle est sa résolution. Si quelque chose bloque l'installation, dis-le-moi avant de continuer.
3. Propose une adresse libre hors de la plage DHCP, fais-la-moi confirmer, puis écris .env avec MODE=test. Ne change jamais les réglages de la
   machine, de son service d'impression ou d'un autre conteneur sans mon accord.
4. Construis et lance le conteneur, lis son journal, et vérifie depuis un autre appareil que l'imprimante et http://IP_ADDRESS:8080 répondent.
5. Fais-moi imprimer un vrai bordereau depuis mon téléphone. Regarde avec moi les images de data/test-output : bonne étiquette, bon sens,
   codes-barres entiers. Rien ne doit sortir de l'imprimante à ce stade.
6. Pour chaque bordereau non reconnu, aide-moi à créer un modèle avec la page web. Les bordereaux montrent des adresses : ne les envoie à aucun
   service en ligne, ne les mets pas dans git, et supprime les fichiers d'essai à la fin.
7. Seulement avec mon accord, mets MODE=print, relance, et imprime une seule étiquette. Explique-moi ensuite comment arrêter, mettre à jour et
   tout retirer.
```

Deux autres prompts, pour ajouter un transporteur et pour refaire un projet semblable à partir de rien, sont dans [docs/PROMPTS.md](docs/PROMPTS.md).

## Ajouter un bordereau

Ouvrez `http://IP_ADDRESS:8080` (l'adresse choisie) depuis un ordinateur ou un téléphone.

1. Déposez le PDF du bordereau, page entière. Ses codes-barres sont repérés et un cadre est proposé.
2. Ajustez le cadre, tournez-le si besoin, et choisissez les codes-barres qui identifient ce bordereau. Le résultat 4x6 s'affiche à droite.
3. Donnez-lui un nom et enregistrez. Le prochain bordereau de ce type est recadré tout seul.

L'enregistrement est refusé si un code-barres est coupé, ou si le bordereau peut être confondu avec un autre. Une page sans code-barres ne peut pas être
reconnue.

Vos modèles sont dans `data/templates`. Un fichier par bordereau, seulement des positions, aucune adresse :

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

`x`, `y` et `box` (gauche, haut, droite, bas) sont des fractions de la page depuis son coin haut gauche. `length` est le nombre de caractères, 0 pour
n'importe lequel. `rotate` tourne l'étiquette dans le sens des aiguilles d'une montre. Plusieurs lignes dans `labels` impriment plusieurs étiquettes.

**Le partager** : cliquez sur Télécharger, ajoutez le fichier dans `app/templates/` et ouvrez une pull request, ou collez-le dans une issue. Ne publiez
jamais un vrai bordereau, même avec les noms masqués : les codes-barres contiennent aussi des données.

## Sécurité

- L'imprimante et la page web sont ouvertes à tout **votre réseau local**, sans mot de passe, comme la plupart des imprimantes de maison. N'ouvrez jamais
  leurs ports sur Internet.
- Mettez `WEB=off` dans `.env` quand vous n'avez pas besoin de la page web.
- Le conteneur n'a accès qu'aux imprimantes USB, et n'ouvre l'imprimante que pendant l'envoi d'une étiquette (moins d'une seconde) : d'autres programmes
  peuvent continuer à s'en servir.

## Dépannage

| Problème | Que faire |
|---|---|
| L'imprimante n'apparaît pas | Le téléphone et la machine doivent être sur le même réseau, sans réseau invité ni « isolation des clients ». Lisez `docker logs airprint-label`. |
| `Pool overlaps` ou `network ... conflicts` au lancement | Un réseau macvlan existe déjà : voir l'étape 2 de l'installation. |
| `Printer switched off or unplugged` (éteinte ou débranchée) | Lancez `ls /dev/usb` sur la machine. Si c'est vide, vérifiez le câble, puis `sudo modprobe usblp`. |
| `Printer used by another program` (déjà utilisée) | Un autre programme garde l'imprimante ouverte. L'étiquette attend jusqu'à 5 minutes. |
| La page entière sort, réduite | Le bordereau n'est pas reconnu : ajoutez-le avec la page web. Le journal dit pourquoi. |
| Trop clair, trop foncé, ou décalé d'une étiquette à l'autre | Changez `DENSITY` ou `GAP_MM`, puis `docker compose up -d`. Calibrez le rouleau avec le bouton de l'imprimante. |
| `Currently printing another job` | Un document à la fois. Relancez quand le premier est sorti. |

**Mettre à jour** : `git pull && docker compose up -d --build`. **Retirer** : `docker compose down`, puis supprimez le dossier (avec `sudo` : `data` appartient à root). Rien n'est installé sur la
machine elle-même.

## Comment ça marche

`ippeveprinter` (de CUPS) et Avahi annoncent une imprimante AirPrint qui accepte les pages A4, Letter et 4x6. Le téléphone envoie la page d'origine, en PDF.
Les codes-barres sont lus avec zxing-cpp et comparés aux modèles, dans les quatre sens. La page est coupée avec pypdf, dessinée par Poppler, convertie en
noir et blanc pur sans tramage, puis envoyée à l'imprimante en TSPL. La construction modifie un texte dans `ippeveprinter`, pour qu'il annonce le PDF.

Les tests utilisent des étiquettes inventées : `docker run --rm airprint-label-4x6 python -m unittest discover -s /tests`.

## Licence

[MIT](LICENSE). Ce projet n'a aucun lien avec les transporteurs, sites et marques cités ; leurs noms appartiennent à leurs propriétaires.
