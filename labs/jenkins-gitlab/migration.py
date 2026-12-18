"""TP : migration Jenkins fictive, proposition GitLab uniquement."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener

FIXTURE = """pipeline {
  agent any
  stages {
    stage('Build') {
      steps {
        sh 'mvn -B verify'
        archiveArtifacts artifacts: 'target/*.jar'
        __GATE__()
      }
    }
  }
}
"""
CONTRACT = re.escape(FIXTURE).replace("__GATE__", r"([a-zA-Z][a-zA-Z0-9_]*)")
CATALOG = {"companySecurityScan": {"path": "demo/ci-templates",
                                    "ref": "v1.2.0", "file": "/security.yml"}}
TOOL = {"type": "function", "function": {
    "name": "lookup_rule", "description": "Cherche l'équivalent approuvé d'une étape Jenkins.",
    "parameters": {"type": "object", "required": ["step"], "properties": {
        "step": {"type": "string"}}}}}


def propose_call(gate, source, model):
    if not model:
        # Simule uniquement la décision du LLM pour le test hors ligne.
        return {"name": "lookup_rule", "arguments": {"step": gate}}
    body = {"model": model, "stream": False, "tools": [TOOL],
            "messages": [{"role": "user", "content":
                "Appelle lookup_rule avec le nom exact de la fonction de sécurité "
                "dans cet exemple Jenkins, sans les parenthèses.\n" + source}]}
    req = Request("http://127.0.0.1:11434/api/chat",
                  data=json.dumps(body).encode(),
                  headers={"Content-Type": "application/json"})
    with build_opener(ProxyHandler({})).open(req, timeout=120) as response:
        calls = json.load(response)["message"].get("tool_calls", [])
    return calls[0]["function"] if len(calls) == 1 else {}


def propose(source, model=None):
    matched = re.fullmatch(CONTRACT, source.strip() + "\n")
    if not matched:
        return None, "Structure Jenkins non prise en charge : revue humaine."
    gate = matched.group(1)
    call = propose_call(gate, source, model)
    if call != {"name": "lookup_rule", "arguments": {"step": gate}}:
        return None, "Appel proposé absent ou invalide : revue humaine."
    rule = CATALOG.get(gate)
    if rule is None:
        return None, f"Pas d'équivalent approuvé pour {gate}."
    yaml = f"""# BROUILLON DE TP : template et projet fictifs, ne pas exécuter.
include:
  - project: '{rule['path']}'
    ref: '{rule['ref']}'
    file: '{rule['file']}'

stages: [build, test]

build_java:
  stage: build
  script:
    - mvn -B verify
  artifacts:
    paths:
      - target/*.jar
"""
    return yaml, "Build et archive traduits ; gate référencé. Parité non démontrée."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=["mapped", "unknown", "unsupported"],
                        default="mapped")
    parser.add_argument("--ollama", metavar="MODELE", help="Appeler Ollama local au lieu du mock")
    parser.add_argument("--out", type=Path, required=True, help="Nouveau dossier de sortie")
    args = parser.parse_args()
    gate = "companySecurityScan" if args.case != "unknown" else "newSecurityScan"
    source = FIXTURE.replace("__GATE__", gate)
    if args.case == "unsupported":
        source = source.replace("agent any", "agent none")
    args.out.mkdir(parents=False, exist_ok=False)
    try:
        yaml, note = propose(source, args.ollama)
    except (OSError, KeyError, TypeError, ValueError, IndexError, AttributeError) as error:
        yaml, note = None, f"Réponse du moteur indisponible ou invalide ({type(error).__name__})."
    status = "PROPOSITION" if yaml else "BLOQUÉ"
    report = {
        "statut": status,
        "cas": args.case,
        "source_sha256": hashlib.sha256(source.encode()).hexdigest(),
        "moteur": args.ollama or "mock",
        "résultat": note,
        "à_vérifier": ["triggers", "runner et image", "secrets par référence",
                       "artefacts consommés", "échec bloquant du scan"],
    }
    (args.out / "rapport.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
    if yaml:
        (args.out / ".gitlab-ci.proposed.yml").write_text(yaml, encoding="utf-8")
    print(f"{status} : {note}")
    return 0 if yaml else 2


if __name__ == "__main__":
    raise SystemExit(main())
