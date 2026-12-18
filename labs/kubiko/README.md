# TP 01 · Kubiko : conversation avec une photo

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

Pose les deux mêmes questions. 👀 indique l’attente et 🙂 l’affichage. La durée correspond au **temps total par requête**, pas au temps jusqu’au premier token : le script n’utilise pas le streaming. L’historique est en mémoire pendant la session et est renvoyé au modèle ; relancer le script le réinitialise.

## 3. Ajouter une voix (facultatif)

```bash
sudo apt install espeak-ng
python3 kubiko.py objet.jpg --voix
```

Tu dois entendre la réponse affichée. La voix de synthèse sert à tester le branchement, pas à juger le rendu final. Pas d’entrée micro dans cette version.

## 4. Vérifier la qualité

| Cas | Résultat attendu |
| --- | --- |
| Photo nette | L’objet est reconnu sans détail inventé. |
| Question « Et ça sert à quoi ? » | La réponse parle du même objet. |
| Photo floue, nouvelle session | Le modèle dit qu’il ne sait pas ou demande une meilleure photo. S’il devine, note l’échec. |
| Photo manquante | Le script affiche un diagnostic et quitte. |

Pour comparer à ChatGPT, pose les deux mêmes questions sur une photo non sensible, puis compare la justesse, la prudence et le temps de réponse.

## Dépannage

- `Connection refused` : vérifie que le service Ollama est lancé (`ollama list`).
- Modèle introuvable : relance `ollama pull gemma3:4b`.
- Le script envoie la photo et le dialogue à ton serveur Ollama local (`127.0.0.1`). N’ajoute pas tes photos personnelles à Git.

**Question de validation :** pourquoi la deuxième question fonctionne-t-elle dans la même session, mais peut échouer après avoir relancé le script ?

Sources : [Vision Ollama](https://docs.ollama.com/capabilities/vision) · [API Chat](https://docs.ollama.com/api/chat) · [Gemma 3 4B](https://ollama.com/library/gemma3:4b) · [eSpeak NG](https://github.com/espeak-ng/espeak-ng).
