# TP 02 · Agent de migration Jenkins → GitLab CI

**Auteur : [Achraf Nhaila](https://github.com/achrafnh)**

**Objectif (45 min)** : produire un brouillon CI et un rapport sans inventer ni retirer de contrôle de sécurité. Prérequis : Python 3, bases Jenkins et GitLab CI. Pas de serveur Jenkins, de compte GitLab ou de jeton.

**Pourquoi un agent ?** Le LLM propose quelle règle consulter. Python autorise l’appel, cherche dans un catalogue approuvé et décide s’il peut émettre un brouillon. Le compilateur du TP accepte volontairement une seule forme de Jenkinsfile fictif ; ce n’est pas un parseur Groovy. L’agent Jenkins (`agent any`) est l’environnement qui exécute la pipeline, pas l’agent IA.

`Jenkinsfile fictif → choix d’outil → vérification Python → catalogue → brouillon + rapport, ou blocage`

بالدارجة: الموديل كيقترح شنو يقلب عليه. بايثون كيتأكّد منو وكيوقف إلا ما لقا حتى شي بديل مصادق عليه.

## 1. Cas nominal sans modèle

Depuis le dossier de ce TP :

```bash
python3 migration.py --case mapped --out out-ok
cat out-ok/rapport.json
cat out-ok/.gitlab-ci.proposed.yml
```

Attendu : `PROPOSITION` et code 0. Retrouve `mvn -B verify`, `target/*.jar` et la référence versionnée au template fictif. Le mock imite une demande d’appel d’outil ; le reste de la chaîne fonctionne vraiment. Le YAML est un brouillon non exécutable tel quel : le projet du template n’existe pas et aucun runner ou image réelle n’est déclaré.

## 2. Contrôle qui doit bloquer

```bash
python3 migration.py --case unknown --out out-missing
echo "$?"
cat out-missing/rapport.json
test ! -e out-missing/.gitlab-ci.proposed.yml && echo "Brouillon absent : OK"
```

Attendu : `BLOQUÉ`, code 2 et aucun YAML. Rejoue avec `--case unsupported --out out-unsupported` : même résultat si le Jenkinsfile ne correspond pas au périmètre. Chaque exécution demande un nouveau dossier pour éviter de confondre un ancien brouillon avec le résultat courant.

## 3. Remplacer le mock par un LLM local, facultatif

Choisis un modèle installé compatible *tool calling* (`ollama list`). Par exemple, si tu as installé le Qwen utilisé dans la séance mentor :

```bash
python3 migration.py --case mapped --out out-real --ollama qwen3:4b-instruct-2507-q4_K_M
```

Le seul appel réseau va vers `127.0.0.1`. Si le modèle ne choisit pas exactement le bon outil avec le bon argument, le TP bloque. Compare la décision et la latence avec le mock. Ne mets aucun code employeur ni aucun secret dans le TP ou dans le dépôt. Ce TP couvre la décision d’appel ; le YAML reste généré par Python, pas par le modèle.

## Validation

- Vérifie les deux résultats : équivalent connu → brouillon ; inconnu → rien à déployer.
- Compare en revue humaine les triggers, le runner et son image, les secrets par référence, le JAR et le comportement si le scan échoue. La simple référence au template ne prouve pas que le scan est bloquant.
- En entreprise, sur un bac à sable autorisé : CI Lint pour la syntaxe, puis tests de parité sur push, MR et tag avec artefacts/échecs comparables. Pas de merge automatique. Une fonction Jenkins peut provenir d’une bibliothèque partagée implicite.

**Question mentor :** si le modèle invente une équivalence pour `newSecurityScan`, quelle partie du programme empêche le pipeline d’être publié ?

Docs : [Migration Jenkins](https://docs.gitlab.com/ci/migration/jenkins/) · [GitLab CI Lint](https://docs.gitlab.com/ci/yaml/lint/) · [Ollama Tool calling](https://docs.ollama.com/capabilities/tool-calling).
