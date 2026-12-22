# Parcours AI Platform & GenAI Architect

**Auteur : [Achraf Nhaila](https://github.com/achrafnh)**

Lead DevOps / DevSecOps. Ce dépôt documente mon passage de l’industrialisation des plateformes à l’exploitation des services IA.

## Lancer Kubiko

Kubiko est l’assistant local rapide du dépôt : conversation au micro, vision sur photo, voix Piper, modèles 100 % locaux via Ollama. Critère principal : le délai entre la fin de parole et le premier mot entendu. Le TP complet, enchaîné étape par étape, est dans [labs/kubiko/README.md](labs/kubiko/README.md) ; ci-dessous, le lancement rapide.

### Prérequis courts

- Ollama installé et démarré. Sur mon ThinkPad (Kubuntu), Ollama est en **snap** : chaque commande est préfixée par `snap run`. Si Ollama est installé en service chez toi, enlève le préfixe.
- Modèles locaux : texte `gemma3:4b`, vision `qwen3-vl:2b-instruct` (défauts choisis par benchmark le 22 décembre 2026, 100 % CPU). Kubiko ne télécharge jamais rien : récupère les modèles absents à la main.
- Python 3, le venv micro `~/kubiko-micro/.venv` (faster-whisper, numpy), le modèle Whisper dans `~/kubiko-micro/whisper-base`, la voix Piper `fr_FR-siwis-medium` dans `~/kubiko-voix`, `arecord` et `paplay` présents.
- Une photo non sensible `objet.jpg` (ou `objet.png`) dans `labs/kubiko` pour les questions vision. Pas de visage, pas de document.

Vérifier Ollama et les modèles, télécharger seulement les absents :

```bash
snap run ollama list
snap run ollama pull gemma3:4b
snap run ollama pull qwen3-vl:2b-instruct
snap run ollama list
```

Si `snap run ollama list` répond, Ollama tourne déjà : ne lance rien d’autre. En cas d’erreur de connexion, démarre-le dans un terminal dédié laissé ouvert (`snap run ollama serve`) ; « address already in use » signifie qu’il tourne déjà.

### Récupérer la branche et aller dans le dossier

```bash
cd ~/tp-ia
git status --short --branch
git fetch origin
git switch orbite/kubiko-latence
git pull --ff-only
cd labs/kubiko
git log -1 --oneline
```

### Lancer Kubiko (micro + Piper + debug)

```bash
cd ~/tp-ia/labs/kubiko
KUBIKO_DEBUG=1 \
~/kubiko-micro/.venv/bin/python kubiko.py objet.jpg --micro --piper reponse.wav --play
```

Aucune variable de modèle à régler : texte Gemma et vision Qwen sont les défauts. Au prompt, **Entrée** pour parler après le bip ; l’enregistrement s’arrête après 800 ms de silence (max 12 s). **Ctrl+C** interrompt une génération, **Ctrl+D** ferme. Avec `KUBIKO_DEBUG=1`, chaque tour affiche la route choisie et les timings depuis la fin de parole : transcription, premier token, première clause TTS, premier son.

Variante image PNG (si ta photo s’appelle `objet.png`) :

```bash
cd ~/tp-ia/labs/kubiko
KUBIKO_DEBUG=1 \
~/kubiko-micro/.venv/bin/python kubiko.py objet.png --micro --piper reponse.wav --play
```

Sans micro, tape les questions au clavier : les routes texte/vision et le chemin rapide restent testables.

### Options principales

| Option | Rôle |
|---|---|
| `--micro` | Questions au micro (Whisper), arrêt sur silence |
| `--piper reponse.wav` | Voix Piper, réponse entière conservée dans le WAV |
| `--play` | Lecture audio dès la première clause complète |
| `--text-model <modèle>` | Modèle de conversation (défaut `gemma3:4b`) |
| `--vision-model <modèle>` | Modèle vision (défaut `qwen3-vl:2b-instruct`) |
| `--model <modèle>` | Même modèle pour les deux routes |
| `KUBIKO_DEBUG=1` | Affiche route, modèle et timings à chaque tour |
| `--no-vad` | Ancien enregistrement fixe de 5 s, sans arrêt sur silence |
| `--silence-ms 1200` | Silence d’arrêt plus long si tes fins de phrase sont coupées |

Exemple avec modèles explicites (équivalent aux défauts) :

```bash
cd ~/tp-ia/labs/kubiko
KUBIKO_DEBUG=1 \
~/kubiko-micro/.venv/bin/python kubiko.py objet.jpg --micro --piper reponse.wav --play \
  --text-model gemma3:4b --vision-model qwen3-vl:2b-instruct
```

### Scénario de test rapide

1. **« Bonjour »** → réponse immédiate en français, sans passer par le modèle. **« Hello »** → réponse en anglais. **« Salam »** → darija.
2. **Question texte** — « Explique simplement à quoi sert un conteneur Docker. » → route `text`, Gemma, réponse courte lue par Piper.
3. **Question vision** — « Regarde ça, qu’est-ce que tu vois ? » → route `vision`, Qwen3-VL, description de la photo sans invention.
4. **Suivi sans image** — « Et ça sert à quoi ? » → route `text`, l’ancienne image n’est pas renvoyée.

Note le délai fin de parole → premier mot à chaque étape : c’est le chiffre qui décide si Kubiko est un vrai assistant rapide.

Pour le TP complet (prérequis détaillés, préchauffage, tests unitaires, benchmark, dépannage) : [labs/kubiko/README.md](labs/kubiko/README.md).

## Le reste du dépôt

- [Mes projets et contributions : code, commits et résultats](portfolio.md)
- [Travaux pratiques : Kubiko et migration Jenkins → GitLab CI](labs/README.md)
- [Premier TP : tokenisation](test-tokenisation.py)

Les projets en cours sont indiqués comme tels. Les exercices utilisent des données fictives ou non sensibles.
