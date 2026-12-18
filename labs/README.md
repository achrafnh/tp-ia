# Travaux pratiques IA

**Auteur : [Achraf Nhaila](https://github.com/achrafnh)**

Ce dossier complète le [TP de tokenisation](../test-tokenisation.py). Aucun exercice ne nécessite un compte d’entreprise, des données réelles ou un accès à un environnement professionnel.

## Par où commencer ?

| TP | Compétence | Résultat à montrer |
| --- | --- | --- |
| [Kubiko : assistant visuel local](kubiko/) | Appeler un modèle avec une photo, conserver la conversation, afficher le résultat et l’écouter | L’assistant identifie un objet puis répond correctement à « Et ça sert à quoi ? ». |
| [Agent Jenkins → GitLab CI](jenkins-gitlab/) | Appeler un outil de recherche d’équivalence, puis faire valider sa réponse par le programme | Un brouillon CI pour le cas approuvé ; pas de brouillon quand un contrôle reste inconnu. |

Ces deux TP partagent le même principe : **le modèle propose, le code encadre et vérifie**. Dans Kubiko, le programme envoie la photo et garde l’historique ; le modèle formule la réponse. Dans la migration, le programme décide si une équivalence est autorisée.

بالدارجة: الموديل كيقترح، والبرنامج هو اللي كيتأكّد قبل ما يقبل النتيجة.

[Voir les dix projets suivants et leurs critères de validation](parcours.md).

## Journal de validation

Pour chaque séance de 45–60 minutes, conserve les commandes, un cas qui réussit, un cas limite et ce qui reste à vérifier. Ne publie pas les photos privées, les jetons, les fichiers de configuration internes ni les sorties qui les contiennent.

- [ ] Je sais relancer l’exercice sans aide.
- [ ] J’ai testé le cas normal et un échec.
- [ ] Je peux expliquer quelle décision est prise par le modèle, et laquelle est imposée par le code.
- [ ] Je peux nommer une limite avant une mise en production.

Révisions J+1 : expliquer sans relire. J+3 : changer une seule entrée. J+7 : refaire le cas d’échec. J+30 : revoir la preuve et justifier le prochain choix d’architecture.
