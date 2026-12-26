# Brancher Kubiko sur la DFRobot DFR1154

La carte enregistre ta question, envoie une photo lorsqu’une demande visuelle est reconnue et lit la réponse. Les deux premiers essais se font en USB-C. Une fois appairée, la carte peut échanger par Wi-Fi et recevoir son alimentation depuis un chargeur USB-C. Whisper, Ollama et Piper tournent sur le ThinkPad.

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

## 1. Vérifier le micro et le haut-parleur en USB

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

## 2. Vérifier la caméra en USB

Vise un objet reconnaissable, puis demande une photo. Cette commande vérifie le JPEG reçu de la carte et l’enregistre dans un nouveau fichier.

```bash
"$PYTHON" kubiko.py --carte "$PORT" --test-camera essai-camera.jpg
xdg-open essai-camera.jpg
```

Vérifie le cadrage et la netteté. Pour dialoguer dès cette étape, lance `"$PYTHON" kubiko.py --carte "$PORT"` et tape « Regarde ça ». Le modèle vision et Piper doivent être installés pour cette conversation.

## 3. Appairer la carte au serveur IA en Wi-Fi

Effectue l’appairage depuis le serveur qui exécutera Kubiko, avec la carte encore en USB. Il faut le nouveau firmware, Python 3.13 ou ultérieur avec TLS-PSK, et un Wi-Fi 2,4 GHz permettant à la carte de joindre le serveur sur le port TCP 8465. Une réservation DHCP évite de devoir refaire l’appairage après un changement d’adresse.

```bash
ip -brief -4 addr show
IP_SERVEUR=192.168.1.120  # remplacer par l’adresse LAN du serveur
"$PYTHON" kubiko.py --carte "$PORT" --configurer-wifi "$IP_SERVEUR"
"$PYTHON" kubiko.py --serveur-carte "$IP_SERVEUR"
```

Saisis le nom et le mot de passe du réseau à l’invite. Kubiko crée une clé d’appairage propre à cette installation dans `~/.config/kubiko/dfr1154.key` et envoie la configuration par USB. La carte la conserve en mémoire flash. Les échanges radio utilisent TLS avec cette clé. Seul le port Kubiko doit être joignable depuis la carte, Ollama reste sur la boucle locale. [API TLS de Python](https://docs.python.org/3/library/ssl.html#ssl.SSLContext.set_psk_server_callback) · [Client TLS Espressif](https://github.com/espressif/arduino-esp32/blob/3.2.1/libraries/NetworkClientSecure/src/NetworkClientSecure.h)

Quand le serveur affiche « Carte connectée », alimente la carte depuis un chargeur USB-C pour tester la reconnexion. Après le redémarrage et la connexion, appuie brièvement sur **BOOT**, puis parle pendant que le voyant est allumé. **« Salut »** teste la chaîne vocale. **« Regarde ça »** ajoute une capture de la caméra. Le serveur conserve la conversation jusqu’à la déconnexion. Ctrl+C arrête le serveur.

Pour isoler un problème de Wi-Fi, tu peux aussi lancer le serveur avec `--test-carte` ou `--test-camera photo-wifi.jpg`. Il exécute alors un seul diagnostic dès la connexion de la carte et se termine. Si le serveur reste en attente, vérifie le SSID, l’IP LAN et l’accès au port 8465 depuis ce réseau. Si la clé serveur change, refais l’appairage par USB.

La lecture commence une fois le WAV Piper prêt. Les cinq secondes de prise de son et la synthèse complète entrent donc dans le délai ressenti.

Les affectations matérielles suivent les exemples du fabricant. [Micro et sortie I²S](https://wiki.dfrobot.com/dfr1154/docs/21377) · [Caméra](https://wiki.dfrobot.com/dfr1154/docs/21371)
