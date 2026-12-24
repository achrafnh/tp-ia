# Parcours AI Platform & GenAI Architect

**Auteur : [Achraf Nhaila](https://github.com/achrafnh)**

Lead DevOps / DevSecOps. Ce dépôt documente mon passage de l’industrialisation des plateformes à l’exploitation des services IA.

## Lancer Kubiko

Une seule commande. Pas de photo à préparer, pas de modèle à régler : Kubiko discute au micro, répond à voix haute (Piper), et quand tu lui dis « regarde ça », il capture la webcam à cet instant et décrit ce qu'il voit.

```bash
cd ~/tp-ia/labs/kubiko
git pull --ff-only
KUBIKO_DEBUG=1 ~/kubiko-micro/.venv/bin/python kubiko.py --micro --piper reponse.wav --play
```

Au prompt, **Entrée** pour parler après le bip ; l'enregistrement s'arrête après 800 ms de silence. **Ctrl+C** interrompt, **Ctrl+D** ferme.

**Carte DFRobot DFR1154** · [Brancher la carte en USB-C, installer le firmware et tester le micro, le haut-parleur et la caméra](labs/kubiko/firmware/README.md).

### Tester, dans l'ordre

1. **« Bonjour »** → réponse immédiate en français. **« Hello »** → en anglais. **« Salam »** → darija.
2. **« Explique simplement à quoi sert un conteneur Docker. »** → réponse courte lue à voix haute.
3. Montre quelque chose à la webcam : **« Regarde ça, qu'est-ce que tu vois ? »** → Kubiko capture une image fraîche et la décrit.
4. **« Et ça sert à quoi ? »** → suivi en conversation, sans nouvelle capture.

Note le délai entre la fin de ta phrase et le premier mot entendu : c'est le critère principal. Si la webcam est occupée par une autre application, Kubiko le dit à voix haute et la conversation continue.

### Prérequis (une seule fois, déjà faits sur le ThinkPad)

- Ollama démarré (en snap : `snap run ollama list` doit répondre ; sinon `snap run ollama serve` dans un terminal dédié), modèles `gemma3:4b` (texte) et `qwen3-vl:2b-instruct` (vision) présents dans `snap run ollama list` — ce sont les défauts internes, rien à passer en commande.
- Venv micro `~/kubiko-micro/.venv`, voix Piper dans `~/kubiko-voix`, webcam libre.
- Branche `orbite/kubiko-latence` récupérée (`git switch orbite/kubiko-latence` la première fois).

Options avancées et TP complet : [labs/kubiko/README.md](labs/kubiko/README.md).

## Le reste du dépôt

- [Mes projets et contributions : code, commits et résultats](portfolio.md)
- [Travaux pratiques : Kubiko et migration Jenkins → GitLab CI](labs/README.md)
- [Premier TP : tokenisation](test-tokenisation.py)

Les projets en cours sont indiqués comme tels. Les exercices utilisent des données fictives ou non sensibles.
