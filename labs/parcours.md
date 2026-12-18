# Suite du parcours : projets et preuves attendues

**Auteur : [Achraf Nhaila](https://github.com/achrafnh)**

Les deux [TP prêts à lancer](README.md) sont Kubiko et l’agent Jenkins → GitLab CI. Les projets ci-dessous sont la suite du parcours, pas des TP déjà implémentés. Ne démarre pas tous les outils à la fois.

| Projet | À construire | Preuve de validation |
| --- | --- | --- |
| 1. Ollama local | Service d’inférence derrière une petite API ; Kubiko en est un premier client | Mesurer premier texte et temps total à froid puis à chaud ; prouver que le modèle et sa version sont identifiables. |
| 2. vLLM sur Kubernetes | Déploiement d’un modèle avec point de contrôle d’état, budget mémoire et modèle fixé à une révision | Comparer un appel et des appels simultanés ; distinguer saturation et simple réponse plus longue. Vérifier le GPU avant toute location. |
| 3. KServe | Deux révisions d’un modèle avec une procédure de mise en service | Prouver qu’une requête arrive à la version attendue puis revenir à la version précédente. |
| 4. MLflow, GitLab CI et Argo CD | Entraînement reproductible à partir d’un jeu de données public et promotion d’un artefact versionné | Retrouver la version des données, du code et du modèle depuis une exécution ; bloquer une régression simulée. |
| 5. RAG local | Recherche dans des documents synthétiques, réponse avec sources | Vérifier une bonne citation, un document hors sujet et une question sans réponse ; comparer à un modèle sans recherche. |
| 6. Observabilité | Tableau de bord latence, débit, erreurs et usage des ressources | Injecter un ralentissement contrôlé et identifier s’il vient de la file, du modèle ou du client. |
| 7. Sécurité | Accès à l’API, politique de secrets, TLS et contrôles sur les sorties | Présenter un test autorisé et un test refusé ; démontrer qu’aucune valeur secrète ne figure dans les logs ou les prompts. |
| 8. Multi-tenant bancaire fictif | Environnements isolés, quotas et séparation des données | Deux locataires fictifs ; prouver qu’un client ne peut pas consulter les données de l’autre. |
| 9. TrésoChat | Assistant de trésorerie sur des scénarios fictifs avec calculs déterministes | Réconcilier des réponses avec des exemples vérifiés ; faire signaler les données manquantes au lieu de les inventer. |
| 10. Architecture d’entreprise | Proposition de bout en bout avec coûts, risques, responsabilités et exploitation | Défendre deux alternatives, leurs compromis et un plan de sortie en revue d’architecture. |

Au départ, garde un README, des commandes reproductibles et une trace des résultats. Ajoute Helm, CI, GitOps, tests et runbook quand leur présence répond à un besoin réel du projet.
