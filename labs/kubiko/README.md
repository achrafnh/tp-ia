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

## Architecture deux modèles et latence

Kubiko sépare la conversation de la lecture d’image, sans second passage LLM par défaut :

| Demande | Route | Image envoyée ? |
| --- | --- | --- |
| Notes, tâches, rappels, calcul, heure | Code déterministe local | Non |
| Conversation, suivi, rédaction, contexte personnel, classification web | Modèle texte | Non |
| « Regarde ça », « tu vois quoi ? », couleur d’un objet, lecture d’une erreur, première question sur une photo | Modèle vision, qui répond directement | Oui, image courante seulement |
| Suivi après une description (« Et ça sert à quoi ? ») | Modèle texte, avec la description dans l’historique partagé | Non |

L’historique conservé est textuel : une ancienne image n’est pas renvoyée à chaque tour. Une nouvelle question visuelle explicite renvoie seulement la photo fournie ou la trame caméra courante. Les demandes `/local`, de rédaction et de contexte personnel restent sur la route texte, comme avant. Whisper est chargé une fois par processus puis réutilisé entre les questions.

Sans réglage, le comportement reste rétrocompatible : `gemma3:4b` sert pour le texte et la vision. Les candidats à évaluer — **pas encore benchmarkés sur la machine d’Achraf** — sont `qwen3:1.7b` pour le texte et `qwen3-vl:2b-instruct` pour la vision. Pour le modèle texte, vérifier sur la machine que le tag choisi répond sans phase « thinking » visible ou lente ; sinon choisir un tag instruct/non-thinking disponible localement.

```bash
cd ~/tp-ia-labs/labs/kubiko

# Défaut historique : Gemma pour les deux routes
python3 kubiko.py objet.jpg --micro --piper reponse.wav --play

# Candidats deux modèles, par variables d’environnement
KUBIKO_TEXT_MODEL=qwen3:1.7b \
KUBIKO_VISION_MODEL=qwen3-vl:2b-instruct \
KUBIKO_DEBUG=1 \
~/kubiko-micro/.venv/bin/python kubiko.py objet.jpg --micro --piper reponse.wav --play

# Équivalent en options CLI
~/kubiko-micro/.venv/bin/python kubiko.py objet.jpg --micro --piper reponse.wav --play \
  --text-model qwen3:1.7b --vision-model qwen3-vl:2b-instruct
```

Configuration disponible, avec priorité CLI > environnement > défaut :

| Réglage | Variable | Option | Défaut |
| --- | --- | --- | --- |
| Modèle partagé | `KUBIKO_MODEL` | `--model` | `gemma3:4b` |
| Modèle texte | `KUBIKO_TEXT_MODEL` | `--text-model` | modèle partagé |
| Modèle vision | `KUBIKO_VISION_MODEL` | `--vision-model` | modèle partagé |
| Contexte Ollama | `KUBIKO_NUM_CTX` | `--num-ctx` | `8192` |
| Tokens de réponse hors rédaction | `KUBIKO_NUM_PREDICT` | `--num-predict` | `192` |
| Maintien chargé par Ollama | `KUBIKO_KEEP_ALIVE` | `--keep-alive` | `10m` |
| Affichage route + timings | `KUBIKO_DEBUG=1` | — | désactivé |
| Timeout Ollama (s) | `KUBIKO_OLLAMA_TIMEOUT` | `--ollama-timeout` | `180` |
| Arrêt sur silence | `KUBIKO_VAD=0` pour désactiver | `--no-vad` | activé |
| Silence d’arrêt (ms) | `KUBIKO_SILENCE_MS` | `--silence-ms` | `800` |
| Durée max question (s) | `KUBIKO_RECORD_MAX_SECONDS` | `--record-max-seconds` | `12` |
| Seuil de parole VAD (RMS) | `KUBIKO_VAD_THRESHOLD` | — | `0.02` |
| Timings JSONL (sans contenu) | `KUBIKO_TIMINGS_JSONL=timings.jsonl` | — | désactivé |

Une demande de rédaction explicite garde une limite plus large (`700` tokens minimum) pour ne pas tronquer un brouillon. Le script vérifie que chaque modèle demandé est installé localement et refuse un modèle distant ; il ne télécharge rien.

### Matériel connu et point à valider

Machine de référence actuelle, confirmée par Achraf : **ThinkPad P16s Gen 4 AMD, Kubuntu 26.04, 32 Go de RAM, AMD Ryzen AI 7 PRO 350 8 cœurs / 16 threads**. D’après les configurations Lenovo de ce modèle, le graphique intégré est une **Radeon 860M**, avec NPU Ryzen AI ; aucune quantité de VRAM dédiée n’est affirmée ici. Garder deux petits modèles chauds est plausible côté RAM avec 32 Go, mais cela ne prouve ni la vitesse ni l’absence de swap entre modèles : l’usage réel du GPU intégré par Ollama, la quantification et la taille d’image décideront. Il faut benchmarker sur cette machine, en alternant aussi texte → vision → texte dans l’application pour observer un éventuel rechargement Ollama.

Avant d’interpréter les chiffres, vérifier si Ollama tourne sur CPU ou s’il utilise le GPU intégré AMD via Vulkan/ROCm. Ne pas supposer que le GPU ou le NPU est utilisé parce qu’ils existent dans la machine :

```bash
# Pendant ou juste après un benchmark, dans un autre terminal Kubuntu
ollama ps

# Selon le mode d’installation d’Ollama sur Kubuntu, consulter ses logs
journalctl --user -u ollama --no-pager -n 200
# ou, si le service est système :
journalctl -u ollama --no-pager -n 200
```

Dans `ollama ps`, relever la colonne de processeur indiquée pour chaque modèle chargé. Dans les logs de démarrage et de chargement, chercher les mentions explicites de Vulkan, ROCm, du GPU Radeon détecté, des couches déchargées sur GPU ou, au contraire, d’un repli CPU. Consigner ce résultat avec le benchmark : un même modèle n’a pas la même signification en CPU seul et avec GPU intégré. Le NPU Ryzen AI ne doit pas être présenté comme utilisé par Ollama sans preuve explicite dans les logs ou la documentation de la version installée.

### Benchmark reproductible

`benchmark.py` compare uniquement des modèles déjà installés dans Ollama. Il ne télécharge aucun modèle, n’utilise ni micro ni caméra, et rapporte le temps avant le premier texte reçu, le temps total, la longueur et les erreurs. Ce n’est pas encore le délai complet fin de parole → premier son, car Whisper et Piper sont volontairement exclus pour isoler le modèle.

```bash
cd ~/tp-ia-labs/labs/kubiko

# Aucun contact avec Ollama : plan, puis rapport simulé
python3 benchmark.py --dry-run --models 'gemma3:4b,qwen3:1.7b' --runs 3 --warmup 1
python3 benchmark.py --mock --models 'gemma3:4b,qwen3:1.7b' --runs 2 --warmup 1

# Vérifier d’abord ce qui est déjà installé
ollama list

# Route texte : mêmes prompts, chauffe exclue des médianes
python3 benchmark.py \
  --models 'gemma3:4b,qwen3:1.7b' \
  --prompt 'Réponds en français, en deux phrases maximum : comment vas-tu ?' \
  --prompt 'Explique simplement, en deux phrases, à quoi sert un conteneur Docker.' \
  --runs 3 --warmup 1 --json benchmark-texte.json

# Route vision : même image non sensible pour les deux modèles
python3 benchmark.py \
  --models 'gemma3:4b,qwen3-vl:2b-instruct' \
  --image objet.jpg \
  --prompt 'Qu’est-ce que tu vois ? Réponds en deux phrases, sans inventer.' \
  --prompt 'De quelle couleur est l’objet principal ? Réponds en une phrase.' \
  --runs 3 --warmup 1 --json benchmark-vision.json
```

Si un candidat n’apparaît pas dans `ollama list`, le benchmark rapportera une erreur sans le télécharger. Le téléchargement reste une décision manuelle séparée, par exemple `ollama pull qwen3:1.7b` ou `ollama pull qwen3-vl:2b-instruct`, après avoir accepté la taille et la licence du modèle.

Protocole de validation sur Kubuntu : fermer les applications lourdes, relever `ollama ps` et les logs Ollama pour savoir si l’inférence est en CPU ou sur la Radeon 860M via Vulkan/ROCm, garder la même image et les mêmes prompts, faire une chauffe puis au moins trois mesures, et juger aussi la qualité en français et en darija, l’OCR d’un écran d’erreur non sensible, le refus de deviner sur image floue et l’alternance texte/vision dans Kubiko. Un modèle plus rapide mais qui hallucine ou comprend mal la darija n’est pas un gain.

Tests hors ligne du routeur et du benchmark, sans Ollama, réseau, micro ni caméra :

```bash
cd ~/tp-ia-labs/labs/kubiko
python3 -m py_compile kubiko.py benchmark.py camera_live.py test_kubiko_latency.py test_kubiko_voice.py
python3 -m unittest -v test_kubiko_latency.py test_kubiko_voice.py
```

### Voix : cascade actuelle et pistes

L’architecture voix actuelle est une **cascade** : Whisper (transcription locale) → LLM texte/vision → Piper par phrase. C’est le bon choix pour Kubiko : elle garde le contrôle du texte, la vision, les outils déterministes et le fonctionnement hors ligne. Piper, une fois chargé, n’est pas le goulot principal ; c’est le temps avant la première phrase du LLM. Deux améliorations sont donc actives sur cette branche : la première **clause** assez longue (virgule, deux-points) part en synthèse sans attendre le point final, et le texte est normalisé pour la voix (Markdown/emoji retirés, abréviations et unités développées) sans changer le texte affiché.

Pistes TTS à benchmarker ensuite sur le ThinkPad, derrière la même interface, en mesurant premier son et naturel en français/darija : **Pocket TTS** de Kyutai (environ 100M de paramètres, CPU, français, streaming), **Kokoro** voix `ff_siwis` (82M, plus naturel, premier son plus lent), puis **Qwen3-TTS** ou **Kyutai TTS 1.6B** (plus lourds, orientés GPU). Le speech-to-speech natif type **Moshi** (environ 200 ms) est écarté pour la V1 : modèle 7B pour vrai GPU, surtout anglais, sans vision ni outils.

L’enregistrement micro s’arrête désormais sur **silence** (800 ms par défaut, max 12 s, aucune parole abandonnée après 6 s) au lieu des 5 s fixes ; `--no-vad` restaure l’ancien comportement. Si l’arrêt coupe tes fins de phrase, augmente `--silence-ms` (par exemple `1200`) ; s’il ne s’arrête jamais dans une pièce bruyante, augmente `KUBIKO_VAD_THRESHOLD` (par exemple `0.04`). Avec `KUBIKO_DEBUG=1`, chaque tour affiche les timings depuis la fin de parole : transcription, premier token, première clause TTS, premier son. `KUBIKO_TIMINGS_JSONL=timings.jsonl` les enregistre en local, sans question ni réponse.


## Tester la branche `orbite/kubiko-latence`

Cette branche est une branche de travail d’Orbite : routeur texte/vision, modèles configurables, benchmark et protocole de test. **Pas de merge tant qu’Achraf n’a pas validé les résultats sur son ThinkPad.** On continue à améliorer sur cette branche avant tout merge vers `labs/kubiko-et-migration-ci`.

Machine de test visée : ThinkPad P16s Gen 4 AMD, Kubuntu 26.04, 32 Go de RAM, Ryzen AI 7 PRO 350, Radeon 860M intégrée. Les commandes ci-dessous supposent le dépôt dans `~/tp-ia-labs`, l’environnement micro dans `~/kubiko-micro/.venv` et la voix Piper dans `~/kubiko-voix`, comme dans l’installation actuelle.

### Étape 1 — Récupérer la branche sans écraser ton travail

D’abord, regarde l’état de ton dépôt actuel. Si `git status` montre des modifications non commitées que tu veux garder, ne change pas de branche dans ce dossier : utilise le clone séparé de l’option B.

```bash
cd ~/tp-ia-labs
git status --short --branch
```

**Option A — ton dossier actuel est propre :**

```bash
cd ~/tp-ia-labs
git fetch origin
git switch -c orbite/kubiko-latence --track origin/orbite/kubiko-latence
# Si la branche locale existe déjà :
# git switch orbite/kubiko-latence
# git pull --ff-only
cd ~/tp-ia-labs/labs/kubiko
git log -1 --oneline
```

**Option B — clone séparé, sans toucher à ton dossier actuel :**

```bash
git clone --branch orbite/kubiko-latence https://github.com/achrafnh/tp-ia.git ~/tp-ia-orbite
cd ~/tp-ia-orbite/labs/kubiko
git log -1 --oneline
```

Dans la suite, remplace `~/tp-ia-labs/labs/kubiko` par `~/tp-ia-orbite/labs/kubiko` si tu as choisi l’option B. Ne copie pas de photo personnelle dans Git : les images et WAV sont ignorés par `.gitignore`, mais vérifie quand même avec `git status` avant tout commit de ta part.

### Étape 1 bis — Avant de tester : démarrer Ollama et précharger les modèles

À faire **avant** les tests unitaires avec modèles, le benchmark réel et le lancement de l’application. Les tests hors ligne de l’étape 3 et le benchmark `--dry-run`/`--mock` de l’étape 4 ne contactent pas Ollama et peuvent être lancés sans cette étape.

**1. Vérifier qu’Ollama tourne, sans casser l’installation existante.** Selon le mode d’installation, l’une de ces deux commandes doit montrer un service actif :

```bash
# Ollama installé en service utilisateur
systemctl --user status ollama --no-pager

# Ou Ollama installé en service système
systemctl status ollama --no-pager

# Dans les deux cas, le test simple :
ollama list
```

Si `ollama list` répond, Ollama tourne : ne lance rien d’autre. Si les deux services sont absents ou inactifs et que `ollama list` échoue avec une erreur de connexion, démarre Ollama manuellement dans un **terminal dédié** et laisse-le ouvert pendant les tests :

```bash
ollama serve
```

Ne lance pas `ollama serve` si un service Ollama tourne déjà : le port `11434` serait déjà pris. Ferme ce terminal dédié ou fais **Ctrl+C** dedans quand les tests sont terminés.

**2. Vérifier les modèles installés, télécharger seulement ce qui manque.**

```bash
ollama list
```

- **Obligatoire dans tous les modes** — modèle par défaut, texte et vision : `gemma3:4b`.
- **Obligatoire seulement en mode deux modèles** : `qwen3:1.7b` pour le texte et `qwen3-vl:2b-instruct` pour la vision.
- **Optionnels en mode Gemma seul** : les deux modèles Qwen ci-dessus, nécessaires uniquement pour la comparaison du benchmark et le scénario deux modèles.

Télécharge uniquement les modèles absents de `ollama list`, après avoir accepté leur taille et leur licence. Kubiko et `benchmark.py` ne téléchargent rien automatiquement :

```bash
# Obligatoire
ollama pull gemma3:4b

# Obligatoires seulement pour le mode deux modèles / la comparaison Qwen
ollama pull qwen3:1.7b
ollama pull qwen3-vl:2b-instruct

# Vérifier le résultat
ollama list
```

**3. Préchauffer chaque modèle que tu vas tester.** Le premier appel charge le modèle en mémoire et fausse les mesures : fais-le avant de chronométrer, pour chaque modèle du mode choisi. Place-toi d’abord dans le dossier Kubiko pour la photo de test vision :

```bash
cd ~/tp-ia-labs/labs/kubiko

# Gemma, obligatoire
ollama run gemma3:4b "Réponds en une phrase : prêt ?"

# Mode deux modèles seulement : texte Qwen
ollama run qwen3:1.7b "Réponds en une phrase : prêt ?"

# Mode deux modèles seulement : vision Qwen, avec la même photo non sensible
ollama run qwen3-vl:2b-instruct "./objet.jpg Décris cet objet en une phrase, sans inventer."
```

Sortie attendue : une réponse courte en une phrase pour chaque commande, puis retour au prompt du terminal. Si Qwen texte affiche une longue phase de réflexion avant sa phrase, note-le : c’est le comportement « thinking » à rapporter, pas un préchauffage réussi. Si une commande échoue avec un modèle introuvable, reviens au point 2 ; si elle échoue avec une erreur de connexion, reviens au point 1.

Variante par l’API locale, qui garde explicitement le modèle chargé dix minutes comme le font Kubiko et le benchmark avec leur `keep_alive` par défaut :

```bash
curl -s http://127.0.0.1:11434/api/generate -d '{"model":"gemma3:4b","prompt":"Réponds en une phrase : prêt ?","stream":false,"keep_alive":"10m"}'
curl -s http://127.0.0.1:11434/api/generate -d '{"model":"qwen3:1.7b","prompt":"Réponds en une phrase : prêt ?","stream":false,"keep_alive":"10m"}'
```

**4. Vérifier ce qui est chargé et sur quoi ça tourne.**

```bash
ollama ps
```

À relever : chaque modèle préchauffé doit apparaître comme chargé, avec la colonne de processeur indiquée par Ollama — CPU, GPU ou répartition. C’est ce relevé, avec les logs de l’étape 5, qui dit si l’inférence utilise la Radeon 860M via Vulkan/ROCm ou seulement le CPU. Si un modèle préchauffé n’apparaît plus, il a été déchargé entre-temps : relance son préchauffage juste avant le benchmark ou le scénario concerné.

Seulement après ces quatre points, passe aux étapes suivantes : prérequis, tests, benchmark réel, puis application.

### Étape 2 — Vérifier les prérequis

```bash
cd ~/tp-ia-labs/labs/kubiko
ollama --version
ollama list
python3 --version
~/kubiko-micro/.venv/bin/python --version
ls -l objet.jpg
ls ~/kubiko-voix
which arecord paplay
```

À vérifier :

- `ollama list` doit montrer au minimum `gemma3:4b`. Les candidats `qwen3:1.7b` et `qwen3-vl:2b-instruct` peuvent être absents à ce stade : le benchmark et Kubiko ne téléchargent rien.
- `objet.jpg` doit être une photo nette et non sensible d’un objet courant, sans visage ni document. Si tu n’en as pas dans ce dossier, copie-en une sous ce nom avant les tests vision.
- Le venv micro et la voix Piper existants doivent répondre. Si `arecord` ou `paplay` manquent, note-le : les tests clavier et benchmark restent possibles, mais pas le scénario micro/Piper complet.

Téléchargement optionnel des candidats, **seulement si tu acceptes leur taille et leur licence** — ce n’est pas automatique :

```bash
ollama pull qwen3:1.7b
ollama pull qwen3-vl:2b-instruct
ollama list
```

### Étape 3 — Lancer les tests hors ligne

Aucun Ollama, réseau, micro ni caméra n’est nécessaire pour cette étape :

```bash
cd ~/tp-ia-labs/labs/kubiko
python3 -m py_compile kubiko.py benchmark.py camera_live.py test_kubiko_latency.py test_kubiko_voice.py
python3 -m unittest -v test_kubiko_latency.py test_kubiko_voice.py
python3 kubiko.py --help
python3 benchmark.py --help
```

Résultat attendu : compilation sans erreur et tests unitaires en `OK`. Si un test échoue, copie la sortie complète : c’est un résultat à rapporter, pas un détail à contourner.

### Étape 4 — Benchmark sans Ollama, puis avec les vrais modèles

D’abord le plan et le rapport simulé, sans contacter Ollama :

```bash
cd ~/tp-ia-labs/labs/kubiko
python3 benchmark.py --dry-run --models 'gemma3:4b,qwen3:1.7b' --runs 3 --warmup 1
python3 benchmark.py --mock --models 'gemma3:4b,qwen3:1.7b' --runs 2 --warmup 1
```

Puis la route texte, Gemma actuel contre candidat Qwen, mêmes prompts pour les deux :

```bash
python3 benchmark.py \
  --models 'gemma3:4b,qwen3:1.7b' \
  --prompt 'Réponds en français, en deux phrases maximum : comment vas-tu ?' \
  --prompt 'Explique simplement, en deux phrases, à quoi sert un conteneur Docker.' \
  --runs 3 --warmup 1 --json benchmark-texte.json
```

Puis la route vision, même image non sensible pour les deux :

```bash
python3 benchmark.py \
  --models 'gemma3:4b,qwen3-vl:2b-instruct' \
  --image objet.jpg \
  --prompt 'Qu’est-ce que tu vois ? Réponds en deux phrases, sans inventer.' \
  --prompt 'De quelle couleur est l’objet principal ? Réponds en une phrase.' \
  --runs 3 --warmup 1 --json benchmark-vision.json
```

Le benchmark rapporte le temps avant le premier texte reçu, le temps total, la longueur des réponses, les erreurs et les médianes, chauffe exclue. Il ne mesure ni Whisper ni Piper : ce n’est pas encore le délai fin de parole → premier son. Si un modèle est absent, il rapporte une erreur sans le télécharger ; décide alors explicitement de le `pull` ou de sauter cette comparaison.

### Étape 5 — Vérifier CPU ou Radeon 860M

Pendant un benchmark ou juste après, dans un **autre terminal** :

```bash
ollama ps
```

Relevé exact à faire : pour chaque modèle chargé, note la colonne de processeur affichée par `ollama ps` (CPU, GPU ou répartition), ainsi que la taille et le contexte si affichés. Ensuite, selon le mode d’installation d’Ollama, lis ses logs :

```bash
# Ollama en service utilisateur
journalctl --user -u ollama --no-pager -n 200

# Ou Ollama en service système
journalctl -u ollama --no-pager -n 200
```

Dans les logs, cherche les mentions explicites de Vulkan, ROCm, du GPU Radeon détecté, des couches déchargées sur GPU, ou au contraire d’un repli CPU. Note la conclusion avec les chiffres du benchmark : CPU seul ou Radeon 860M via Vulkan/ROCm. Ne présente pas le NPU Ryzen AI comme utilisé sans preuve explicite dans les logs ou la documentation de ta version d’Ollama.

### Étape 6 — Lancer Kubiko en mode défaut, puis en deux modèles

D’abord le comportement historique, Gemma pour les deux routes, avec affichage de la route :

```bash
cd ~/tp-ia-labs/labs/kubiko
KUBIKO_DEBUG=1 \
~/kubiko-micro/.venv/bin/python kubiko.py objet.jpg --micro --piper reponse.wav --play
```

Puis les deux modèles candidats, toujours avec la route affichée :

```bash
cd ~/tp-ia-labs/labs/kubiko
KUBIKO_TEXT_MODEL=qwen3:1.7b \
KUBIKO_VISION_MODEL=qwen3-vl:2b-instruct \
KUBIKO_DEBUG=1 \
~/kubiko-micro/.venv/bin/python kubiko.py objet.jpg --micro --piper reponse.wav --play
```

Équivalent en options CLI, si tu préfères :

```bash
~/kubiko-micro/.venv/bin/python kubiko.py objet.jpg --micro --piper reponse.wav --play \
  --text-model qwen3:1.7b --vision-model qwen3-vl:2b-instruct
```

Avec `KUBIKO_DEBUG=1`, chaque question affiche une ligne du type `Route text · <modèle> · <raison>` ou `Route vision · <modèle> · <raison>`, puis une ligne `Timings` (secondes depuis la fin de parole : transcription, premier token, première clause TTS, premier son). Au prompt, appuie sur **Entrée** pour parler après le bip : l’enregistrement s’arrête tout seul après 800 ms de silence (max 12 s). Vérifie qu’il ne coupe pas tes fins de phrase et qu’une question courte ne dure plus 5 s. En cas de coupure, relance avec `--silence-ms 1200` ; pour comparer avec l’ancien comportement, `--no-vad` (5 s fixes). **Ctrl+C** interrompt une génération sans fermer la session, **Ctrl+D** ferme la session en mode micro.

Pour garder les mesures d’une session de test, ajoute `KUBIKO_TIMINGS_JSONL=timings.jsonl` devant la commande : une ligne JSON par tour, route/modèle/images/durées, aucun contenu de conversation. Le fichier est ignoré par Git.

### Étape 7 — Scénario manuel pas à pas

Fais ce scénario dans la session deux modèles, puis, si le temps le permet, le même en mode défaut Gemma pour comparer. Note la ligne `Route ...`, le temps ressenti jusqu’au premier son et la qualité de chaque réponse.

1. **Question texte** — « Comment vas-tu ? Réponds en deux phrases. »
   Attendu : route `text`, modèle texte, aucune image envoyée.
2. **Question vision** — « Qu’est-ce que tu vois sur la photo ? »
   Attendu : route `vision`, modèle vision, réponse directe sans second passage, objet reconnu sans détail inventé.
3. **Suivi sans image** — « Et ça sert à quoi ? »
   Attendu : route `text`, réponse sur le même objet à partir de la description déjà dans l’historique, ancienne image non renvoyée.
4. **Nouvelle question vision** — « De quelle couleur est l’objet principal ? »
   Attendu : route `vision` à nouveau, seule l’image courante est renvoyée.
5. **Alternance texte → vision → texte** — pose une question texte, puis une question vision, puis une question texte, sans relancer le script.
   À observer : un éventuel rechargement ou swap de modèle par Ollama malgré les 32 Go de RAM, et le délai supplémentaire au premier son après chaque changement de route. Refais `ollama ps` dans l’autre terminal pendant cette alternance.
6. **Qualité** — repose une question simple en français, puis une en darija, par exemple sur l’objet de la photo.
   À juger : compréhension, réponses courtes adaptées à la voix, absence d’invention sur un détail non visible.

### Étape 8 — Résultats à rapporter

Rapporte ces éléments, même partiels, avant toute décision de merge :

- [ ] Branche et commit testés : sortie de `git log -1 --oneline`.
- [ ] Tests unitaires : `OK` ou sortie d’échec complète.
- [ ] Benchmark texte : temps avant premier texte et temps total, médianes, pour `gemma3:4b` et `qwen3:1.7b` (ou erreur si absent).
- [ ] Benchmark vision : mêmes chiffres pour `gemma3:4b` et `qwen3-vl:2b-instruct` sur la même image.
- [ ] `ollama ps` pendant/après : CPU ou Radeon 860M, répartition affichée, conclusion des logs Vulkan/ROCm ou repli CPU.
- [ ] Routes affichées par `KUBIKO_DEBUG=1` pour les étapes 1 à 5 du scénario, et délai ressenti jusqu’au premier son.
- [ ] Alternance texte → vision → texte : rechargement/swap observé ou non, délai au premier son après changement.
- [ ] Qualité français et darija, hallucinations éventuelles, réponses trop longues pour la voix.
- [ ] Arrêt sur silence : question courte sans attendre 5 s, fins de phrase non coupées (sinon valeur `--silence-ms` nécessaire), pièce bruyante ou non.
- [ ] Lignes `Timings` de `KUBIKO_DEBUG=1` (ou `timings.jsonl`) pour texte et vision : transcription, premier token, première clause, premier son.
- [ ] Voix Piper : première clause entendue avant la fin de la réponse, prononciation des nombres/unités/abréviations, coupures de prosodie éventuelles.
- [ ] Toute erreur exacte : modèle absent, micro, Piper, transcription vide, timeout.

Les fichiers `benchmark-texte.json` et `benchmark-vision.json` contiennent le rapport complet : garde-les pour les partager ou les relire, sans les committer avec des données sensibles.

### Dépannage court

- **Modèle absent** : vérifie `ollama list` et l’orthographe exacte des tags. Kubiko et `benchmark.py` ne téléchargent rien ; un `ollama pull ...` reste une décision manuelle.
- **Qwen « thinking »** : si le modèle texte produit une phase de réflexion visible ou lente avant de répondre, note-le avec le temps avant premier texte. Il faudra alors choisir un tag instruct/non-thinking disponible plutôt que forcer ce tag.
- **Micro ou Piper** : vérifie `which arecord paplay`, le venv `~/kubiko-micro/.venv` et la voix dans `~/kubiko-voix`. Sans micro, tape les questions au clavier : le routage et les lignes `Route ...` restent testables. Si Piper échoue, le texte et le WAV sont conservés ; note le message exact.
- **Modèle en CPU seulement** : si `ollama ps` et les logs montrent un repli CPU, les chiffres ne jugent pas la Radeon 860M. Note-le tel quel ; l’activation Vulkan/ROCm sera un chantier séparé, pas un réglage à improviser pendant le benchmark.
- **`Connection refused`** : vérifie qu’Ollama tourne avec `ollama list` avant de relancer Kubiko ou le benchmark. Les erreurs Ollama indiquent désormais l’action : démarrage, `ollama pull <modèle>` si absent, ou `ollama ps` en cas de timeout.
- **Enregistrement coupé trop tôt / jamais arrêté** : ajuste `--silence-ms` (plus grand si coupé) ou `KUBIKO_VAD_THRESHOLD` (plus grand si le bruit de fond empêche l’arrêt) ; `--no-vad` revient aux 5 s fixes.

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
2. Vérifie que la ligne `Tu as dit : …` reprend la question, puis que le modèle vision répond que le chat est roux et que Piper lit la réponse.
3. Appuie de nouveau sur **Entrée** et garde le silence. Si Whisper renvoie une transcription vide, Kubiko affiche `Aucune parole transcrite` et revient au prompt sans appeler de modèle.

Le micro s’ouvre uniquement pendant les cinq secondes déclenchées par **Entrée**. La transcription est locale et le WAV du micro est temporaire. Tu peux aussi taper une question. Dans ce mode, **Ctrl+D** ferme la session. Sans `--micro`, **Entrée** sur une ligne vide ferme la session comme en mode clavier.

### Poser une question à des sources officielles

L'option `--web` active la recherche pour la session. Une fois l'environnement micro préparé, installe le lecteur de pages HTML avec `~/kubiko-micro/.venv/bin/python -m pip install beautifulsoup4`.

Pour poser des questions au clavier ou au micro et entendre la réponse, lance Kubiko avec Ollama en service sur le PC.

```bash
cd ~/tp-ia-labs/labs/kubiko
~/kubiko-micro/.venv/bin/python kubiko.py --web --micro --piper reponse.wav --play
```

Pour garder aussi l'aperçu vidéo, utilise `~/kubiko-micro/.venv/bin/python kubiko.py --camera-live --web`. Appuie sur **Entrée** et parle après le bip. Essaie « Quels sont les matchs de Coupe de France ce soir ? » ou « Combien d’habitants compte la France en 2026 ? ».

Le modèle texte classe chaque question sur le PC. Pour les horaires de foot, Kubiko consulte le calendrier de la FIFA et convertit les horaires dans le fuseau du PC. Il affiche jusqu'à cinq rencontres par demande. Pour un prochain match sans date, la recherche directe couvre les sélections masculines du Maroc et de la France sur les 180 jours à venir.

Pour une recherche générale, Kubiko envoie des mots-clés textuels à Bing et ouvre les pages HTTPS de domaines officiels référencés dans `sources.py`. Il affiche le titre, le lien et un extrait vérifié dans le texte de la page. Si la recherche ne permet pas de confirmer la réponse, il le signale. Indique l'équipe, le pays ou l'année dans la question pour préciser la recherche.

Les images, le son et l'historique restent sur le PC. Whisper, les modèles texte/vision et Piper fonctionnent localement. La recherche est facultative et sans clé API. Le lanceur `run-offline.sh` refuse `--web`.

### Utiliser la webcam en direct (facultatif)

Depuis une session graphique Linux, ajoute [OpenCV](https://docs.opencv.org/4.x/dd/d43/tutorial_py_video_display.html) à l’environnement micro, puis lance Kubiko.

```bash
cd ~/tp-ia-labs/labs/kubiko
~/kubiko-micro/.venv/bin/python -m pip install opencv-python
~/kubiko-micro/.venv/bin/python kubiko.py --camera-live
```

L’aperçu affiche la webcam `/dev/video0`. Dans le terminal, appuie sur **Entrée**, attends le bip, puis pose ta question. Kubiko repère la fin de la parole dans les cinq secondes capturées. Si la question est visuelle, il envoie au modèle vision la dernière image disponible à cet instant ; sinon, il répond avec le modèle texte sans envoyer les trames capturées. Les images restent en mémoire et l’historique conserve le texte des échanges. Si le flux s’arrête, Kubiko ferme l’aperçu et n’envoie pas d’ancienne image.

Piper lit la réponse. Ajoute `--piper reponse.wav` pour conserver le WAV. Ferme l’aperçu ou appuie sur **Échap** dans sa fenêtre, ou sur **Ctrl+D** dans le terminal, pour libérer la webcam.

Pour tester, montre un objet rouge, demande « De quelle couleur est cet objet ? », puis remplace-le par un objet vert après ta phrase. La réponse doit porter sur l’objet rouge. À la question suivante, Kubiko doit se servir de l’image de l’objet vert.

### Tester hors ligne et comparer une ou quatre images

Une fois les modèles configurés, Whisper et la voix Piper téléchargés, `run-offline.sh` lance Kubiko et un serveur Ollama dédié à `127.0.0.1:11434` dans un espace réseau limité à la boucle locale. Il utilise les modèles déjà installés, désactive le cloud d’Ollama et fonctionne sans compte ni clé API. La sortie audio passe par la prise Unix locale de PulseAudio. Le lanceur utilise `bwrap` (paquet `bubblewrap`) et `curl`. [Configuration locale d’Ollama](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features)

```bash
cd ~/tp-ia-labs/labs/kubiko
bash run-offline.sh --camera-live --images 1
bash run-offline.sh --camera-live --images 4
```

Dans chaque session, montre la même scène et demande « Tu vois quoi maintenant ? ». Effectue un premier tour pour charger le modèle vision en mémoire, puis compare la ligne `Fin de parole → début de lecture` au tour suivant. Elle mesure le temps entre la fin de parole détectée et le démarrage du flux audio signalé par `paplay`. Avec `--images 4`, Kubiko envoie les quatre dernières trames disponibles à la fin de la parole, dans l’ordre chronologique. Les trames restent en mémoire.

Mesures historiques sur ce PC, hors ligne, avec Gemma, la même question enregistrée et des trames de test de la photo du chat. Gemma était déjà chargé. Le début du son a été mesuré sur la sortie audio locale de test.

| Images | Fin de parole au début du son | Fin de parole à la fin du modèle |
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

Si le premier tour révèle quand même le code, l’essai ne teste pas le rappel visuel : recommence. La question explicite sur le code est visuelle, donc Kubiko renvoie la photo au modèle vision. En revanche, un suivi non visuel comme « Et ça sert à quoi ? » utilise la description textuelle déjà dans l’historique et ne renvoie pas l’image.

بالدارجة: بدّل غير الكود فالتصويرة وشوف واش الجواب كيتبدّل معاه، وإلا ما بانش الكود خاصّو يقول ما قريتوش.

## Dépannage

- `Connection refused` : vérifie que le service Ollama est lancé (`ollama list`).
- Modèle introuvable : vérifie `ollama list` et les noms configurés (`--text-model`, `--vision-model`). Kubiko et `benchmark.py` ne téléchargent rien ; un `ollama pull ...` reste manuel.
- Le script envoie la photo et le dialogue à ton serveur Ollama local (`127.0.0.1`). N’ajoute pas tes photos personnelles à Git.

**Question de validation :** pourquoi un suivi non visuel fonctionne-t-il dans la même session sans renvoyer l’image, mais peut-il échouer après avoir relancé le script ?

Sources : [Vision Ollama](https://docs.ollama.com/capabilities/vision) · [API Chat](https://docs.ollama.com/api/chat) · [Gemma 3 4B](https://ollama.com/library/gemma3:4b) · [eSpeak NG](https://github.com/espeak-ng/espeak-ng).
