# Brancher Kubiko sur la DFRobot DFR1154

La carte enregistre ta question, envoie une photo lorsqu’une demande visuelle est reconnue et lit la réponse. Le câble USB-C transporte les données et alimente la carte. Whisper, Ollama et Piper tournent sur le ThinkPad.

## Branchement

Carte débranchée, raccorde le haut-parleur à **SPK** (MX1.25 à deux contacts). DFRobot recommande un modèle **8 Ω / 1 W** ou **4 Ω / 1,5 W**. Le micro et la caméra sont déjà intégrés. Relie ensuite la carte au ThinkPad avec un **câble USB-C de données**. Les connecteurs VIN et Gravity peuvent rester libres. [Repérage des connecteurs DFRobot](https://wiki.dfrobot.com/dfr1154/)

## Installer le firmware une fois

1. Dans le gestionnaire de cartes d’Arduino IDE, installe **esp32 by Espressif Systems 3.2.1**. Si le paquet est absent, ajoute `https://espressif.github.io/arduino-esp32/package_esp32_index.json` aux URL de gestionnaire de cartes dans les préférences.
2. Ouvre [kubiko_dfr1154.ino](kubiko_dfr1154/kubiko_dfr1154.ino). Choisis **ESP32S3 Dev Module**, **Flash Size 16MB**, **OPI PSRAM**, **USB Mode Hardware CDC and JTAG**, **USB CDC On Boot Enabled**.
3. Sélectionne le port de la DFR1154 qui apparaît au branchement. **Téléverser** remplace le firmware actuellement sur la carte. Ferme le moniteur série après le téléversement pour libérer le port.

Pour reproduire la compilation avec Arduino CLI et le même paquet installé, depuis `labs/kubiko` :

```bash
arduino-cli compile --fqbn esp32:esp32:esp32s3:CDCOnBoot=cdc,USBMode=hwcdc,PSRAM=opi,FlashSize=16M firmware/kubiko_dfr1154
```

## Vérifier le micro et le haut-parleur

Depuis la racine du dépôt, utilise le port qui correspond à ta carte. Sous Linux, un chemin dans `/dev/serial/by-id/` reste pratique si le numéro ACM change.

```bash
cd labs/kubiko
PYTHON=~/kubiko-micro/.venv/bin/python
"$PYTHON" -m pip install -r requirements.txt
"$PYTHON" -m serial.tools.list_ports -v
PORT=/dev/ttyACM0
"$PYTHON" kubiko.py --carte "$PORT" --test-carte
```

Parle pendant les cinq secondes où le voyant est allumé. Tu dois entendre tes propres mots sur le haut-parleur de la carte. Ce test fonctionne avant de démarrer Ollama. Si le port est occupé, ferme le moniteur série. Si le firmware est introuvable, vérifie le port et le réglage USB CDC.

## Premier échange

Avec les modèles et la voix du [TP Kubiko](../README.md) installés sur le ThinkPad :

```bash
"$PYTHON" kubiko.py --carte "$PORT"
```

- Tape **Salut**. Le haut-parleur doit lire la réponse courte. Cela teste la synthèse et le transfert sans utiliser le micro.
- Appuie sur **Entrée** puis dis **« Regarde ça »** pendant que le voyant est allumé. La carte enregistre cinq secondes. Après transcription, Kubiko demande une image JPEG de 320 × 240 à la carte et lui renvoie la réponse à lire.
- Tape **« Et ça sert à quoi ? »** pour continuer sur la description précédente. Pour une session sans image, ajoute `--no-camera`. Pour sortir, tape `/quitter`.

Cette version utilise exclusivement le câble pour la liaison carte–PC. La lecture commence une fois le WAV Piper prêt. Les cinq secondes de prise de son et la synthèse complète entrent donc dans le délai ressenti.

Les affectations matérielles suivent les exemples du fabricant. [Micro et sortie I²S](https://wiki.dfrobot.com/dfr1154/docs/21377) · [Caméra](https://wiki.dfrobot.com/dfr1154/docs/21371)
