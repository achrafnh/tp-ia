# TP 01 · Kubiko : assistant local rapide (texte + vision + voix)

**Auteur : [Achraf Nhaila](https://github.com/achrafnh)** · Branche de travail `orbite/kubiko-latence` — **pas de merge sans validation d'Achraf sur son ThinkPad.**

Objectif : un assistant de bureau **vraiment rapide** en local. Critère principal : le délai entre la fin de parole et le premier mot entendu. Tout le reste (modèles, routes, voix) sert ce critère.

**Carte DFRobot DFR1154** · [Brancher la carte en USB-C, installer le firmware et tester le micro, le haut-parleur et la caméra](firmware/README.md).

## Résultats mesurés le 22 décembre 2026 (ThinkPad d'Achraf, 100 % CPU)

Machine : ThinkPad P16s Gen 4 AMD, Kubuntu, 32 Go de RAM, Ryzen AI 7 PRO 350. Ollama installé via **snap** (`snap run ollama …`), aucun service systemd. `ollama ps` : **100 % CPU** pour les trois modèles, Radeon 860M intégrée non utilisée.

| Route | Modèle | 1er texte (médiane) | Total (médiane) | Verdict |
|---|---|---|---|---|
| Texte | `gemma3:4b` | ~0,15 s | ~1,3 s | ✅ défaut texte |
| Texte | `qwen3:1.7b` | ~4,6 s | ~5,3 s | ❌ phase de réflexion, trop lent |
| Vision | `qwen3-vl:2b-instruct` | ~0,10 / 0,08 s | ~1,35 / 0,34 s | ✅ défaut vision |
| Vision | `gemma3:4b` | ~0,24 / 0,22 s | ~1,76 / 0,71 s | correct, plus lent |

Défauts du code alignés sur ces mesures : **texte `gemma3:4b`, vision `qwen3-vl:2b-instruct`**, configurables (voir plus bas). Les 34 tests unitaires passaient chez Achraf ce jour-là.

Problèmes vus en usage réel le même jour, corrigés dans le code depuis : un « Bonjour » passait par le modèle et répondait longuement en anglais ; langue parfois jugée incertaine ; génération de 23 s, lecture à 25 s. Corrections : chemin rapide sans LLM pour les phrases simples, réponse dans la langue de l'utilisateur, réponses vocales courtes (80 tokens max en mode voix, 2 phrases).

---

## TP enchaîné — à faire dans l'ordre, sans refaire une étape déjà faite

Chaque étape suppose la précédente terminée. Si une commande a déjà été lancée avec succès, ne la relance pas : passe à l'étape suivante.

### Étape 0 — Prérequis (une seule fois)

- Python 3, le venv micro `~/kubiko-micro/.venv` (faster-whisper, numpy), le modèle Whisper dans `~/kubiko-micro/whisper-base`, la voix Piper `fr_FR-siwis-medium` dans `~/kubiko-voix`, `arecord` et `paplay` présents.
- Webcam libre (aucune autre application dessus) : la vision capture une image fraîche quand tu dis « regarde ça ». Aucune photo à préparer. OpenCV (`opencv-python`) ou `ffmpeg` pour la capture.

Vérification rapide :

```bash
cd ~/tp-ia/labs/kubiko
python3 --version
~/kubiko-micro/.venv/bin/python --version
ls ~/kubiko-voix
which arecord paplay
ls /dev/video*
```

### Étape 1 — Récupérer la branche

Si ton dossier actuel a des modifications non commitées à garder, clone à part (option B). Sinon, option A.

```bash
# Option A — dossier propre
cd ~/tp-ia
git status --short --branch
git fetch origin
git switch orbite/kubiko-latence
git pull --ff-only
cd labs/kubiko
git log -1 --oneline
```

```bash
# Option B — clone séparé, sans toucher à ton dossier
git clone --branch orbite/kubiko-latence https://github.com/achrafnh/tp-ia.git ~/tp-ia-orbite
cd ~/tp-ia-orbite/labs/kubiko
git log -1 --oneline
```

Dans la suite, `labs/kubiko` désigne le dossier de l'option choisie.

### Étape 2 — Ollama : vérifier, démarrer si besoin, modèles

Sur le ThinkPad d'Achraf, Ollama est en **snap** : préfixe chaque commande par `snap run`. Si Ollama est installé en service chez toi, enlève le préfixe.

```bash
snap run ollama list
```

- Si la liste répond : Ollama tourne, ne lance rien d'autre.
- Si erreur de connexion : démarre-le dans un terminal dédié, laissé ouvert pendant les tests. Si tu obtiens « address already in use », il tourne déjà : c'est bon, continue.

```bash
snap run ollama serve
```

Télécharge **seulement les modèles absents** de la liste (Kubiko et le benchmark ne téléchargent jamais rien) :

```bash
snap run ollama pull gemma3:4b
snap run ollama pull qwen3-vl:2b-instruct
snap run ollama list
```

`qwen3:1.7b` n'est plus nécessaire : écarté par le benchmark texte (réflexion trop lente). Ne le télécharge que pour refaire la comparaison.

### Étape 3 — Préchauffer et vérifier CPU/GPU

Le premier appel charge le modèle et fausse les mesures : préchauffe avant de chronométrer.

```bash
snap run ollama run gemma3:4b "Réponds en une phrase : prêt ?"
snap run ollama run qwen3-vl:2b-instruct "Réponds en une phrase : prêt ?"
snap run ollama ps
```

Dans `ollama ps`, relève la colonne **PROCESSOR** de chaque modèle. Le 22/12/2026 : `100% CPU` partout, Radeon non utilisée. Si un jour tu vois du GPU, note-le : les chiffres changeront.

### Étape 4 — Tests unitaires (hors ligne, sans Ollama)

```bash
cd ~/tp-ia/labs/kubiko
python3 -m py_compile kubiko.py benchmark.py camera_live.py test_kubiko_latency.py test_kubiko_voice.py test_kubiko_fast.py test_kubiko_camera.py
python3 -m unittest discover -p 'test_*.py'
```

Attendu : `OK`. Tout échec se rapporte avec la sortie complète.

### Étape 5 — Benchmark (optionnel si déjà fait)

À ne refaire que si tu changes de modèle ou de machine. Mêmes prompts pour les deux modèles, chauffe exclue des médianes.

```bash
python3 benchmark.py \
  --models 'gemma3:4b,qwen3:1.7b' \
  --prompt 'Réponds en français, en deux phrases maximum : comment vas-tu ?' \
  --prompt 'Explique simplement, en deux phrases, à quoi sert un conteneur Docker.' \
  --runs 3 --warmup 1 --json benchmark-texte.json
```

```bash
python3 benchmark.py \
  --models 'gemma3:4b,qwen3-vl:2b-instruct' \
  --image objet.jpg \
  --prompt 'Qu’est-ce que tu vois ? Réponds en deux phrases, sans inventer.' \
  --prompt 'De quelle couleur est l’objet principal ? Réponds en une phrase.' \
  --runs 3 --warmup 1 --json benchmark-vision.json
```

Le benchmark mesure 1er texte et total côté modèle. Il ne mesure ni Whisper ni Piper : le délai fin de parole → premier son se lit à l'étape 6.

### Étape 6 — Lancer Kubiko : une seule commande

```bash
cd ~/tp-ia/labs/kubiko
KUBIKO_DEBUG=1 ~/kubiko-micro/.venv/bin/python kubiko.py --micro --piper reponse.wav --play
```

C'est tout : pas de photo en argument, pas de modèle à régler (texte Gemma, vision Qwen sont les défauts internes). Quand tu dis « regarde ça, qu'est-ce que tu vois ? », Kubiko capture la webcam à cet instant et décrit ce qu'il voit. Si la webcam est occupée, il le dit à voix haute et la conversation continue. Au prompt, **Entrée** pour parler après le bip ; l'enregistrement s'arrête après 800 ms de silence (max 12 s). `--silence-ms 1200` si ça coupe tes fins de phrase, `--no-vad` pour l'ancien mode 5 s fixes. **Ctrl+C** interrompt une génération, **Ctrl+D** ferme.

Avec `KUBIKO_DEBUG=1`, chaque tour affiche la route (`Route text/vision · modèle · raison`) et les **timings** en secondes depuis la fin de parole : transcription, premier token, première clause TTS, premier son. C'est là qu'on juge la rapidité réelle. Pour conserver les mesures sans contenu de conversation :

```bash
KUBIKO_DEBUG=1 KUBIKO_TIMINGS_JSONL=timings.jsonl \
~/kubiko-micro/.venv/bin/python kubiko.py --micro --piper reponse.wav --play
```

### Étape 7 — Scénario de validation (dans l'ordre)

1. **« Bonjour »** → réponse immédiate, en français, sans « Kubiko réfléchit ». Même test avec « Hello » → réponse en anglais. « Salam » → darija.
2. **« Comment vas-tu ? »** → immédiat aussi (chemin rapide).
3. **Question texte** — « Explique simplement à quoi sert un conteneur Docker. » → route `text`, Gemma, réponse courte lue par Piper, première clause entendue avant la fin de génération.
4. **Question vision** — montre quelque chose à la webcam : « Regarde ça, qu’est-ce que tu vois ? » → capture fraîche, route `vision`, Qwen3-VL, description sans invention.
5. **Suivi sans image** — « Et ça sert à quoi ? » → route `text`, l'ancienne image n'est pas renvoyée.
6. **Nouvelle question vision** — « Regarde ça, de quelle couleur est l’objet principal ? » → nouvelle capture, route `vision` à nouveau.
7. **Alternance texte → vision → texte** sans relancer : observer un éventuel rechargement de modèle et le délai au premier son après chaque changement. `snap run ollama ps` dans un autre terminal pendant l'alternance.

### Étape 8 — Résultats à rapporter

- [ ] Commit testé (`git log -1 --oneline`) et tests unitaires `OK` ou sortie d'échec.
- [ ] « Bonjour » / « Hello » / « Salam » : délai ressenti, langue de la réponse.
- [ ] Lignes `Timings` texte et vision : transcription, premier token, première clause, premier son — surtout le **délai fin de parole → premier mot**.
- [ ] Voix Piper : première clause avant la fin de réponse, prononciation, ressenti robotique ou non.
- [ ] `ollama ps` : CPU ou GPU, répartition.
- [ ] Toute erreur exacte (modèle absent, micro, Piper, transcription vide, timeout).

---

## Comment ça marche

| Demande | Route | Image envoyée ? |
|---|---|---|
| Salutations, merci, au revoir, « ça va » (FR/EN/darija) | **Chemin rapide local, aucun LLM** | Non |
| Notes, tâches, rappels, calcul, heure | Code déterministe local | Non |
| Conversation, suivi, rédaction, contexte personnel | Modèle texte (`gemma3:4b`) | Non |
| « Regarde ça », couleur d'un objet, lecture d'erreur | Capture webcam fraîche, modèle vision (`qwen3-vl:2b-instruct`), répond directement | Oui, capture du moment seulement, rien n'est conservé |
| Suivi après une description | Modèle texte, description dans l'historique | Non |

- **Langue** : Kubiko répond dans la langue de la dernière phrase (français, anglais, darija). Phrase courte ambiguë → français, jamais de demande de répétition pour cause de langue « incertaine ».
- **Réponses courtes en voix** : 2 phrases / 40 mots visés, 80 tokens max en mode voix (`VOICE_NUM_PREDICT`), 96 hors voix. La rédaction explicite garde une marge large (700 tokens).
- **Voix** : Piper reçoit la première clause dès qu'elle est assez longue, texte nettoyé pour la parole (markdown, emoji, nombres, heures, liens). eSpeak NG (`--voix`) est l'ancienne voix facultative, robotique : ne pas l'utiliser pour juger Kubiko.
- **Historique** textuel partagé, anciennes images jamais renvoyées. Whisper chargé une fois par processus. Enregistrement arrêté sur silence (VAD), pas 5 s fixes.
- **Local d'abord** : modèles locaux vérifiés, aucun téléchargement automatique, image temporaire, micro seulement pendant l'enregistrement. Recherche web seulement avec `--web` explicite.

### Configuration (CLI > environnement > défaut)

| Réglage | Variable | Option | Défaut |
|---|---|---|---|
| Modèle partagé (les deux routes) | `KUBIKO_MODEL` | `--model` | — |
| Modèle texte | `KUBIKO_TEXT_MODEL` | `--text-model` | `gemma3:4b` |
| Modèle vision | `KUBIKO_VISION_MODEL` | `--vision-model` | `qwen3-vl:2b-instruct` |
| Contexte Ollama | `KUBIKO_NUM_CTX` | `--num-ctx` | `8192` |
| Tokens de réponse hors rédaction | `KUBIKO_NUM_PREDICT` | `--num-predict` | `96` |
| Maintien chargé | `KUBIKO_KEEP_ALIVE` | `--keep-alive` | `10m` |
| Route + timings | `KUBIKO_DEBUG=1` | — | désactivé |
| Timings JSONL (sans contenu) | `KUBIKO_TIMINGS_JSONL=timings.jsonl` | — | désactivé |
| Silence d'arrêt (ms) | `KUBIKO_SILENCE_MS` | `--silence-ms` | `800` |
| Durée max question (s) | `KUBIKO_RECORD_MAX_SECONDS` | `--record-max-seconds` | `12` |

### Dépannage court

- **Webcam occupée / aucune image** : ferme l'application qui utilise la webcam (visio, navigateur), puis redemande « regarde ça ». Kubiko le signale à voix haute sans planter. Capture via OpenCV ou `ffmpeg` ; `--no-camera` désactive la capture, `--camera-live` ajoute l'aperçu en direct (optionnel).
- **`address already in use`** au `serve` : Ollama tourne déjà, continue.
- **`systemctl … ollama.service not found`** : normal en installation snap, utilise `snap run ollama …`.
- **Modèle absent** : `snap run ollama list`, puis `pull` manuel du tag exact. Rien n'est téléchargé automatiquement.
- **Réponse lente malgré le benchmark** : regarde les `Timings` — transcription, premier token ou première clause ? Une réponse longue coûte cher en CPU : c'est pour ça que le mode voix est limité à 80 tokens.
- **Vision lente ou refus « je ne peux pas prendre de photo »** (constaté le 22/12/2026 : 22 s en webcam pleine résolution, contre ~0,10 s de premier texte au benchmark sur petite image) : corrigé dans le code — image redimensionnée à 640 px / JPEG 80 avant envoi, contexte vision 4096, 64 tokens max, modèles pré-chargés au démarrage, consigne de description directe et refus filtré (relance puis demande de rapprocher, jamais lu à voix haute). Qwen3-VL 2B reste le défaut vision mesuré ; `llama3.2-vision` (11B) serait plus lourd sur CPU, pas plus rapide. **Repli mesuré si Qwen reste lent ou refuse après correction** : Gemma, déjà installé, en vision le temps d'un test comparatif (premier texte ~0,24 s au benchmark) —

```bash
KUBIKO_DEBUG=1 KUBIKO_VISION_MODEL=gemma3:4b ~/kubiko-micro/.venv/bin/python kubiko.py --micro --piper reponse.wav --play
```

  Ne change le défaut qu'après mesure des deux sur la même phrase webcam.
- **Micro/Piper** : `which arecord paplay`, venv `~/kubiko-micro/.venv`, voix dans `~/kubiko-voix`. Sans micro, tape les questions : routes et chemin rapide restent testables.
- **CPU seulement** : constaté le 22/12/2026. L'activation GPU (Vulkan/ROCm) est un chantier séparé, pas un réglage à improviser pendant un benchmark.

## Suite prévue

1. Valider le délai fin de parole → premier mot après les corrections du 22/12/2026.
2. Carte DFRobot DFR1154 reçue le 22/12/2026 : test 1 (enregistrer 5 s, relire sur le haut-parleur), puis caméra, Wi-Fi et API privée vers ce serveur. Le cerveau reste sur la machine d'Achraf, la carte est le corps (micro, caméra, haut-parleur, yeux).
3. Voix moins robotique : tester Pocket TTS / Kokoro derrière la même interface que Piper.
4. GPU intégré : vérifier si Ollama peut utiliser la Radeon 860M (Vulkan) et remesurer.
