#!/usr/bin/env python3
"""Compare des modèles Ollama déjà installés, sans en télécharger aucun.

Exemples :
    python3 benchmark.py --dry-run --models gemma3:4b,qwen3:1.7b
    python3 benchmark.py --models gemma3:4b,qwen3:1.7b --runs 3 --warmup 1
    python3 benchmark.py --models gemma3:4b,qwen3-vl:2b-instruct \
        --image objet.jpg --prompt "Qu’est-ce que tu vois ? Réponds en deux phrases."

Le premier texte reçu est le proxy du premier token utile à la voix. Le script
ne mesure ni Whisper ni Piper : il isole le modèle pour comparer les routes.
"""
import argparse
import base64
import json
import statistics
import sys
import time
from dataclasses import asdict, dataclass
from http.client import HTTPConnection
from pathlib import Path

DEFAULT_PROMPTS = (
    "Réponds en français, en deux phrases maximum : comment vas-tu ?",
    "Explique simplement, en deux phrases, à quoi sert un conteneur Docker.",
)


@dataclass
class BenchmarkResult:
    model: str
    prompt_index: int
    run: int
    warmup: bool
    first_text_seconds: float | None
    total_seconds: float | None
    characters: int
    words: int
    answer: str
    error: str | None = None


def parse_models(values):
    models = []
    for value in values or []:
        for model in value.split(","):
            model = model.strip()
            if model and model not in models:
                models.append(model)
    return models


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--models", action="append", required=True,
        help="Modèles déjà installés, séparés par des virgules ; option répétable",
    )
    parser.add_argument("--prompt", action="append", help="Prompt à tester ; option répétable")
    parser.add_argument("--image", type=Path, help="Image JPG/PNG optionnelle, envoyée à chaque modèle")
    parser.add_argument("--runs", type=int, default=3, help="Mesures par modèle et par prompt (défaut : 3)")
    parser.add_argument("--warmup", type=int, default=1, help="Tours de chauffe exclus des moyennes (défaut : 1)")
    parser.add_argument("--num-ctx", type=int, default=8192, help="Contexte Ollama (défaut : 8192)")
    parser.add_argument("--num-predict", type=int, default=192, help="Tokens maximum (défaut : 192)")
    parser.add_argument("--keep-alive", default="10m", help="keep_alive Ollama (défaut : 10m)")
    parser.add_argument("--host", default="127.0.0.1", help="Hôte Ollama local (défaut : 127.0.0.1)")
    parser.add_argument("--port", type=int, default=11434, help="Port Ollama (défaut : 11434)")
    parser.add_argument("--timeout", type=float, default=300, help="Timeout par requête en secondes (défaut : 300)")
    parser.add_argument("--dry-run", action="store_true", help="Affiche le plan sans contacter Ollama")
    parser.add_argument("--mock", action="store_true", help="Résultats simulés, sans contacter Ollama")
    parser.add_argument("--json", type=Path, help="Écrit aussi le rapport complet en JSON")
    return parser


def validate_args(parser, args):
    if args.runs <= 0 or args.warmup < 0:
        parser.error("--runs doit être positif et --warmup ne peut pas être négatif")
    if args.num_ctx <= 0 or args.num_predict <= 0 or args.port <= 0 or args.timeout <= 0:
        parser.error("--num-ctx, --num-predict, --port et --timeout doivent être positifs")
    if args.image and not args.image.is_file():
        parser.error(f"Image introuvable : {args.image}")


def request_body(model, prompt, image_b64, args):
    message = {"role": "user", "content": prompt}
    if image_b64:
        message["images"] = [image_b64]
    keep_alive = args.keep_alive
    try:
        keep_alive = int(keep_alive)
    except (TypeError, ValueError):
        pass
    return {
        "model": model,
        "stream": True,
        "messages": [
            {
                "role": "system",
                "content": "Tu es Kubiko. Réponds en français sauf demande contraire, brièvement et sans inventer.",
            },
            message,
        ],
        "keep_alive": keep_alive,
        "options": {"num_ctx": args.num_ctx, "num_predict": args.num_predict},
    }


def _post_json(connection, path, body):
    connection.request(
        "POST", path, body=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    response = connection.getresponse()
    if response.status != 200:
        with response:
            detail = response.read(4096).decode(errors="replace")
        raise ValueError(f"HTTP {response.status} ({detail})")
    return response


def verify_local_model(connection, model):
    """Vérifie qu’Ollama connaît un modèle local ; ne télécharge rien."""
    with _post_json(connection, "/api/show", {"model": model}) as response:
        info = json.load(response)
    if info.get("remote_host") or info.get("remote_model") or not info.get("model_info"):
        raise ValueError(f"Le modèle {model} n’est pas confirmé comme installé localement.")


def consume_stream(lines, *, clock=time.perf_counter, started=None):
    """Consomme un flux Ollama et renvoie (premier texte, total, réponse)."""
    started = clock() if started is None else started
    first_text_at = None
    answer = ""
    done = False
    for line in lines:
        if isinstance(line, bytes):
            line = line.decode("utf-8", errors="replace")
        if not line.strip():
            continue
        event = json.loads(line)
        if event.get("error"):
            raise ValueError(str(event["error"]))
        chunk = event.get("message", {}).get("content", "")
        if chunk:
            if first_text_at is None:
                first_text_at = clock()
            answer += chunk
        if event.get("done"):
            done = True
            break
    if not done:
        raise ValueError("Le flux Ollama s’est interrompu.")
    answer = answer.strip()
    if not answer:
        raise ValueError("Le modèle n’a pas renvoyé de texte.")
    finished = clock()
    return (
        None if first_text_at is None else first_text_at - started,
        finished - started,
        answer,
    )


def run_once(model, prompt, prompt_index, run, warmup, image_b64, args, *, connection_factory=HTTPConnection):
    started = time.perf_counter()
    try:
        connection = connection_factory(args.host, args.port, timeout=args.timeout)
        try:
            verify_local_model(connection, model)
            body = request_body(model, prompt, image_b64, args)
            # Le chrono du modèle commence juste avant /api/chat, après la
            # vérification locale qui ne doit pas fausser la comparaison.
            started = time.perf_counter()
            with _post_json(connection, "/api/chat", body) as response:
                first, total, answer = consume_stream(response, started=started)
        finally:
            connection.close()
        return BenchmarkResult(
            model, prompt_index, run, warmup, first, total,
            len(answer), len(answer.split()), answer,
        )
    except Exception as error:  # Le rapport doit conserver les échecs par modèle.
        return BenchmarkResult(
            model, prompt_index, run, warmup, None, time.perf_counter() - started,
            0, 0, "", f"{type(error).__name__}: {error}",
        )


def mock_result(model, prompt_index, run, warmup):
    # Valeurs déterministes uniquement pour tester le rapport sans Ollama.
    base = 0.40 + 0.05 * prompt_index + 0.01 * run
    answer = "Réponse simulée pour tester le rapport."
    return BenchmarkResult(
        model, prompt_index, run, warmup, base, base + 0.20,
        len(answer), len(answer.split()), answer,
    )


def collect_results(models, prompts, image_b64, args, *, runner=run_once):
    results = []
    for model in models:
        for prompt_index, prompt in enumerate(prompts, start=1):
            for run in range(1, args.warmup + args.runs + 1):
                warmup = run <= args.warmup
                if args.mock:
                    results.append(mock_result(model, prompt_index, run, warmup))
                else:
                    results.append(runner(model, prompt, prompt_index, run, warmup, image_b64, args))
    return results


def summarize(results):
    summary = {}
    for result in results:
        if result.warmup:
            continue
        key = (result.model, result.prompt_index)
        summary.setdefault(key, []).append(result)
    rows = []
    for (model, prompt_index), items in summary.items():
        ok = [item for item in items if not item.error]
        rows.append({
            "model": model,
            "prompt_index": prompt_index,
            "runs": len(items),
            "errors": len(items) - len(ok),
            "median_first_text_seconds": (
                statistics.median(item.first_text_seconds for item in ok) if ok else None
            ),
            "median_total_seconds": statistics.median(item.total_seconds for item in ok) if ok else None,
            "median_characters": statistics.median(item.characters for item in ok) if ok else None,
        })
    return rows


def format_seconds(value):
    return "—" if value is None else f"{value:.2f} s"


def print_report(results, prompts):
    print("\nRésultats (chauffe exclue des médianes)")
    print("Modèle | Prompt | Mesures | Erreurs | Médiane 1er texte | Médiane total | Médiane caractères")
    for row in summarize(results):
        characters = row["median_characters"]
        count = "—" if characters is None else f"{characters:.0f}"
        print(
            f"{row['model']} | {row['prompt_index']} | {row['runs']} | {row['errors']} | "
            f"{format_seconds(row['median_first_text_seconds'])} | "
            f"{format_seconds(row['median_total_seconds'])} | "
            f"{count}"
        )
    print("\nDétail")
    for result in results:
        label = "chauffe" if result.warmup else f"mesure {result.run}"
        if result.error:
            print(f"- {result.model} · prompt {result.prompt_index} · {label} · ERREUR {result.error}")
        else:
            print(
                f"- {result.model} · prompt {result.prompt_index} · {label} · "
                f"1er texte {format_seconds(result.first_text_seconds)} · "
                f"total {format_seconds(result.total_seconds)} · "
                f"{result.characters} caractères · {result.answer!r}"
            )
    print("\nPrompts")
    for index, prompt in enumerate(prompts, start=1):
        print(f"{index}. {prompt}")


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    validate_args(parser, args)
    models = parse_models(args.models)
    if not models:
        parser.error("Indique au moins un modèle avec --models")
    prompts = args.prompt or list(DEFAULT_PROMPTS)
    image_b64 = None
    if args.image:
        image_b64 = base64.b64encode(args.image.read_bytes()).decode("ascii")

    plan = {
        "models": models,
        "prompts": prompts,
        "image": str(args.image) if args.image else None,
        "runs": args.runs,
        "warmup": args.warmup,
        "num_ctx": args.num_ctx,
        "num_predict": args.num_predict,
        "keep_alive": args.keep_alive,
        "ollama": f"{args.host}:{args.port}",
        "downloads_models": False,
    }
    if args.dry_run:
        print(json.dumps({"dry_run": True, "plan": plan}, ensure_ascii=False, indent=2))
        return 0

    results = collect_results(models, prompts, image_b64, args)
    print_report(results, prompts)
    if args.json:
        args.json.write_text(
            json.dumps(
                {
                    "plan": plan,
                    "summary": summarize(results),
                    "results": [asdict(result) for result in results],
                },
                ensure_ascii=False,
                indent=2,
            ) + "\n",
            encoding="utf-8",
        )
        print(f"\nRapport JSON : {args.json}")
    return 1 if any(result.error and not result.warmup for result in results) else 0


if __name__ == "__main__":
    sys.exit(main())
