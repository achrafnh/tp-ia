# Projets et contributions

**Auteur : [Achraf Nhaila](https://github.com/achrafnh)**

Lead DevOps / DevSecOps. Ce portfolio relie mes contributions publiques en build, CI/CD et observabilité à mon parcours pratique en ingénierie des plateformes IA.

## Contributions publiques vérifiables

| Domaine | Projet et preuve | Contribution remontée dans Git |
| --- | --- | --- |
| Docker / BuildKit | [demo-buildkit : Dockerfile et application de test](https://github.com/achrafnh/demo-buildkit/commit/a08a63916f04560268147122233c14b53d9f05e1) | Ajout d'une petite application Python avec Dockerfile et dépendances pour tester BuildKit. |
| CI et Kubernetes | [kubernetes-devsecops : modification du Jenkinsfile](https://github.com/achrafnh/kubernetes-devsecops/commit/02c081144bf8a3c296ed705ec4da708e0c0445cb) | Mise à jour du pipeline Jenkins dans un TP Kubernetes. Lien vers ma modification, pas une revendication de l'ensemble du dépôt. |
| Observabilité | [Prometheus / Grafana : configuration Compose](https://github.com/achrafnh/Prometheus-Grafana-docker-compose/commit/2067ea404ae2680cbed9eefcdbb1befbf7a9e583) | Modification des ports de la stack dans `docker-compose.yml`. |

## IA : exercices réalisés et projets en validation

- **Tokenisation — TP réalisé.** [Voir le commit](https://github.com/achrafnh/tp-ia/commit/40c4d28b0e3245fd6ea6e509db1998be67d3c712) : comparaison des tokens et de leurs identifiants en français et en anglais.
- **Inférence locale — expérimentation réalisée.** Avec Ollama et Qwen 2.5 0.5B, mesures client en streaming du délai avant le premier texte et du temps total ; calcul du débit à partir des métriques Ollama. Sur deux essais avec 40 tokens générés, le délai avant le premier texte était de 0,59 s puis 0,02 s ; le temps total de 1,06 s puis 0,51 s ; le débit de 84,7 puis 81,8 tokens/s. Ce sont deux mesures locales, pas un benchmark. Elles ne suffisent pas à établir la cause de l’écart.
- **[Kubiko](labs/kubiko/) — prototype d’assistant visuel.** Code et TP disponibles ; la qualité avec de vraies images, l’audio et l’intégration physique restent à démontrer.
- **[Agent Jenkins → GitLab CI](labs/jenkins-gitlab/) — prototype sur données fictives.** Cas simulés vérifiés avec et sans équivalent approuvé. Appel réel au modèle et parité Jenkins/GitLab non validés.
- **[Suite du parcours](labs/parcours.md).** Objectifs à venir, pas une liste de compétences déjà acquises.

Chaque nouveau projet doit dire ce que j’ai fait, comment le reproduire, quel résultat j’ai observé et ce qui reste à vérifier. Les travaux confidentiels d’entreprise ne sont pas publiés ici.
