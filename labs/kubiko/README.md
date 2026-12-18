# TP 01 · Kubiko : conversation avec une photo

**Auteur : [Achraf Nhaila](https://github.com/achrafnh)**

**Lecture automatique avec Piper**

```bash
cd ~/tp-ia-labs/labs/kubiko
python3 kubiko.py objet.jpg --piper reponse.wav --play
```

Avec la voix `fr_FR-siwis-medium` installée dans `~/kubiko-voix`, Kubiko précharge Piper pendant la requête Ollama, lance la lecture dès que la première phrase est complète et conserve la réponse entière dans `reponse.wav`. Sans `--play`, le WAV est disponible pour une écoute manuelle. Si `paplay` est absent ou échoue, Kubiko affiche un message, garde le texte et le WAV, et poursuit la conversation.

**Objectif (30–45 min).** Faire identifier un objet sur une photo, poser une question de suivi, puis faire lire la réponse. Tu réutilises Ollama et Python : cette fois, ton programme garde l’historique. Aucun modèle n’est entraîné.

`photo + question → Python → Ollama → réponse → emoji / voix`

**En darija :** كنعطيو للموديل التصويرة والهضرة اللي دازت باش يفهم شنو كتعني بـ« هادا ».

## Prérequis

PC Linux/Kubuntu, Python 3, Ollama en cours d’exécution, environ 3,4 Go pour télécharger le modèle. Une photo JPG/PNG nette d’un objet courant, par exemple une télécommande. Pas de visage ni de document sensible. Aucun ESP32, RAG, compte API ou service cloud nécessaire.

## 1. Tester le modèle seul

Place `objet.jpg` dans ce dossier.

```bash
ollama --version
ollama pull gemma3:4b
ollama run gemma3:4b "./objet.jpg Qu’est-ce que tu vois ? Si tu n’es pas sûr, dis-le."
```

Sans fermer la session, demande « Et ça sert à quoi ? ». Critère : le modèle reconnaît le bon objet et rattache « ça » à l’objet. Tape `/bye` pour quitter.

## 2. Tester ton programme

```bash
python3 kubiko.py objet.jpg
```

Pose les deux mêmes questions. 👀 indique le début de la requête et 🙂 l’affichage du texte complet après la génération en flux continu. La durée affichée par 🙂 couvre la requête Ollama. L’historique est en mémoire pendant la session et est renvoyé au modèle. Relancer le script le réinitialise.

## 3. Ajouter une voix (facultatif)

```bash
sudo apt install espeak-ng
python3 kubiko.py objet.jpg --voix
```

Tu dois entendre la réponse affichée. La voix de synthèse sert à tester le branchement, pas à juger le rendu final.

### Poser une question au micro (facultatif)

Installe une fois le modèle Whisper `base` multilingue et son environnement Python. Le mode micro utilise aussi `arecord` et `paplay`, fournis sur Kubuntu par `alsa-utils` et `pulseaudio-utils`. [Documentation de faster-whisper](https://github.com/SYSTRAN/faster-whisper)

```bash
python3 -m venv ~/kubiko-micro/.venv
~/kubiko-micro/.venv/bin/python -m pip install faster-whisper
~/kubiko-micro/.venv/bin/python -c 'from pathlib import Path; from faster_whisper.utils import download_model; download_model("base", output_dir=str(Path.home() / "kubiko-micro/whisper-base"))'
```

```bash
cd ~/tp-ia-labs/labs/kubiko
~/kubiko-micro/.venv/bin/python kubiko.py objet.jpg --micro --piper reponse.wav --play
```

1. Avec la photo du chat dans `objet.jpg`, appuie sur **Entrée**, sans écrire, au prompt `Toi (Entrée pour parler)`. Après le bip, dis « De quelle couleur est le chat ? » pendant les cinq secondes d’enregistrement.
2. Vérifie que la ligne `Tu as dit : …` reprend la question, puis que Gemma répond que le chat est roux et que Piper lit la réponse.
3. Appuie de nouveau sur **Entrée** et garde le silence. Si Whisper renvoie une transcription vide, Kubiko affiche `Aucune parole transcrite` et revient au prompt sans appeler Gemma.

Le micro s’ouvre uniquement pendant les cinq secondes déclenchées par **Entrée**. La transcription est locale et le WAV du micro est temporaire. Tu peux aussi taper une question. Dans ce mode, **Ctrl+D** ferme la session. Sans `--micro`, **Entrée** sur une ligne vide ferme la session comme en mode clavier.

### Poser une question à des sources officielles

L'option `--web` active la recherche pour la session. Une fois l'environnement micro préparé, installe le lecteur de pages HTML avec `~/kubiko-micro/.venv/bin/python -m pip install beautifulsoup4`.

Pour poser des questions au clavier ou au micro et entendre la réponse, lance Kubiko avec Ollama en service sur le PC.

```bash
cd ~/tp-ia-labs/labs/kubiko
~/kubiko-micro/.venv/bin/python kubiko.py --web --micro --piper reponse.wav --play
```

Pour garder aussi l'aperçu vidéo, utilise `~/kubiko-micro/.venv/bin/python kubiko.py --camera-live --web`. Appuie sur **Entrée** et parle après le bip. Essaie « Quels sont les matchs de Coupe de France ce soir ? » ou « Combien d’habitants compte la France en 2026 ? ».

Gemma classe chaque question sur le PC. Pour les horaires de foot, Kubiko consulte le calendrier de la FIFA et convertit les horaires dans le fuseau du PC. Il affiche jusqu'à cinq rencontres par demande. Pour un prochain match sans date, la recherche directe couvre les sélections masculines du Maroc et de la France sur les 180 jours à venir.

Pour une recherche générale, Kubiko envoie des mots-clés textuels à Bing et ouvre les pages HTTPS de domaines officiels référencés dans `sources.py`. Il affiche le titre, le lien et un extrait vérifié dans le texte de la page. Si la recherche ne permet pas de confirmer la réponse, il le signale. Indique l'équipe, le pays ou l'année dans la question pour préciser la recherche.

Les images, le son et l'historique restent sur le PC. Whisper, Gemma et Piper fonctionnent localement. La recherche est facultative et sans clé API. Le lanceur `run-offline.sh` refuse `--web`.

### Utiliser la webcam en direct (facultatif)

Depuis une session graphique Linux, ajoute [OpenCV](https://docs.opencv.org/4.x/dd/d43/tutorial_py_video_display.html) à l’environnement micro, puis lance Kubiko.

```bash
cd ~/tp-ia-labs/labs/kubiko
~/kubiko-micro/.venv/bin/python -m pip install opencv-python
~/kubiko-micro/.venv/bin/python kubiko.py --camera-live
```

L’aperçu affiche la webcam `/dev/video0`. Dans le terminal, appuie sur **Entrée**, attends le bip, puis pose ta question. Kubiko repère la fin de la parole dans les cinq secondes capturées et envoie à Gemma la dernière image disponible à cet instant. Les images restent en mémoire et l’historique conserve le texte des échanges. Si le flux s’arrête, Kubiko ferme l’aperçu et n’envoie pas d’ancienne image.

Piper lit la réponse. Ajoute `--piper reponse.wav` pour conserver le WAV. Ferme l’aperçu ou appuie sur **Échap** dans sa fenêtre, ou sur **Ctrl+D** dans le terminal, pour libérer la webcam.

Pour tester, montre un objet rouge, demande « De quelle couleur est cet objet ? », puis remplace-le par un objet vert après ta phrase. La réponse doit porter sur l’objet rouge. À la question suivante, Kubiko doit se servir de l’image de l’objet vert.

### Tester hors ligne et comparer une ou quatre images

Une fois Gemma, Whisper et la voix Piper téléchargés, `run-offline.sh` lance Kubiko et un serveur Ollama dédié à `127.0.0.1:11434` dans un espace réseau limité à la boucle locale. Il utilise les modèles déjà installés, désactive le cloud d’Ollama et fonctionne sans compte ni clé API. La sortie audio passe par la prise Unix locale de PulseAudio. Le lanceur utilise `bwrap` (paquet `bubblewrap`) et `curl`. [Configuration locale d’Ollama](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features)

```bash
cd ~/tp-ia-labs/labs/kubiko
bash run-offline.sh --camera-live --images 1
bash run-offline.sh --camera-live --images 4
```

Dans chaque session, montre la même scène et demande « Tu vois quoi maintenant ? ». Effectue un premier tour pour charger Gemma en mémoire, puis compare la ligne `Fin de parole → début de lecture` au tour suivant. Elle mesure le temps entre la fin de parole détectée et le démarrage du flux audio signalé par `paplay`. Avec `--images 4`, Kubiko envoie les quatre dernières trames disponibles à la fin de la parole, dans l’ordre chronologique. Les trames restent en mémoire.

Mesures sur ce PC, hors ligne, avec la même question enregistrée et des trames de test de la photo du chat. Gemma était déjà chargé. Le début du son a été mesuré sur la sortie audio locale de test.

| Images | Fin de parole au début du son | Fin de parole à la fin de Gemma |
| --- | ---: | ---: |
| 1 | 25,45 s | 26,93 s |
| 4 | 94,99 s | 96,84 s |

## 4. Vérifier la qualité

| Cas | Résultat attendu |
| --- | --- |
| Photo nette | L’objet est reconnu sans détail inventé. |
| Question « Et ça sert à quoi ? » | La réponse parle du même objet. |
| Photo floue, nouvelle session | Le modèle dit qu’il ne sait pas ou demande une meilleure photo. S’il devine, note l’échec. |
| Photo manquante | Le script affiche un diagnostic et quitte. |

Pour comparer à ChatGPT, pose les deux mêmes questions sur une photo non sensible, puis compare la justesse, la prudence et le temps de réponse.

### Test avancé : est-ce que Kubiko se sert encore de la photo ?

La question « Et ça sert à quoi ? » peut être résolue avec la première réponse écrite. Pour vérifier le contexte **visuel** :

1. Pose une étiquette fictive **K7** à côté de l’objet et prends une photo. Demande « Quel est l’objet ? Ne mentionne pas l’étiquette. » Puis, sans renvoyer de photo manuellement : « Quel code est écrit à côté de l’objet ? » Attendu : **K7**.
2. Prends la même photo avec l’étiquette **M2** et relance le script avec cette nouvelle image. Répète les deux questions. Attendu : **M2**, pas K7.
3. Rejoue avec l’étiquette complètement cachée. Attendu : « Je ne peux pas lire le code », sans inventer de valeur.

Si le premier tour révèle quand même le code, l’essai ne teste pas le rappel visuel : recommence. Le script ne reprend pas une photo ; il renvoie l’image du premier tour avec l’historique à chaque appel.

بالدارجة: بدّل غير الكود فالتصويرة وشوف واش الجواب كيتبدّل معاه، وإلا ما بانش الكود خاصّو يقول ما قريتوش.

## Dépannage

- `Connection refused` : vérifie que le service Ollama est lancé (`ollama list`).
- Modèle introuvable : relance `ollama pull gemma3:4b`.
- Le script envoie la photo et le dialogue à ton serveur Ollama local (`127.0.0.1`). N’ajoute pas tes photos personnelles à Git.

**Question de validation :** pourquoi la deuxième question fonctionne-t-elle dans la même session, mais peut échouer après avoir relancé le script ?

Sources : [Vision Ollama](https://docs.ollama.com/capabilities/vision) · [API Chat](https://docs.ollama.com/api/chat) · [Gemma 3 4B](https://ollama.com/library/gemma3:4b) · [eSpeak NG](https://github.com/espeak-ng/espeak-ng).
