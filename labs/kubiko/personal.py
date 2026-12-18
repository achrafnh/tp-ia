"""Outils personnels exécutés localement à partir des demandes explicites."""
import ast
import operator
import os
import re
import sqlite3
import time
from contextlib import closing, contextmanager
from datetime import datetime, timedelta
from decimal import Decimal, DecimalException
from pathlib import Path
from threading import Event, Thread

HELP = """Tu peux me parler ou écrire une demande.
• Idées, explications, brouillons, traductions et résumés — « Donne-moi trois idées de projets Python »
• Recherche officielle avec --web — « Quels sont les matchs de foot ce soir ? »
• Calcul et heure — « Calcule 15 % de 240 », « Quelle heure est-il ? »
• Notes — « Note que le code couleur est bleu », « Mes notes », « Supprime la note 1 »
• Tâches — « Ajoute une tâche : préparer la démo », « Mes tâches », « Termine la tâche 2 »
• Rappels — « Rappelle-moi dans 10 minutes de faire une pause », « Mes rappels », « Annule le rappel 3 »
• /local pour discuter en privé, /web pour chercher, /nouveau pour repartir de zéro, /quitter pour sortir."""

KINDS = {"note": "Note", "tâche": "Tâche", "rappel": "Rappel"}
NUMBERS = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5,
           "six": 6, "sept": 7, "huit": 8, "neuf": 9, "dix": 10, "quinze": 15,
           "vingt": 20, "trente": 30}
NUMBER = r"(?:\d{1,8}|" + "|".join(NUMBERS) + ")"
UNITS = {"seconde": 1, "minute": 60, "heure": 3600, "jour": 86400}


def number(text):
    return int(text) if text.isdecimal() else NUMBERS[text.casefold()]


def database_path():
    root = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share"
    return Path(root) / "kubiko" / "assistant.sqlite3"


@contextmanager
def database():
    path = database_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL,
            body TEXT NOT NULL, due REAL, done INTEGER NOT NULL DEFAULT 0
        )""")
        yield db


def show_items(kind):
    with database() as db:
        rows = db.execute(
            "SELECT id, body, due FROM items WHERE kind=? AND done=0 ORDER BY due, id", (kind,)
        ).fetchall()
    if not rows:
        return f"Aucun {kind} en attente." if kind == "rappel" else f"Aucune {kind} enregistrée."
    lines = []
    for identifier, body, due in rows:
        when = datetime.fromtimestamp(due).strftime(" · %d/%m à %H h %M") if due else ""
        lines.append(f"{KINDS[kind]} {identifier}{when} — {body}")
    return "\n".join(lines)


def save(kind, body, due=None):
    body = body.strip(" :,\n")
    if not body:
        return f"Quel contenu veux-tu ajouter à la rubrique {kind} ?"
    with database() as db:
        identifier = db.execute(
            "INSERT INTO items(kind, body, due) VALUES (?, ?, ?)", (kind, body, due)
        ).lastrowid
    if due:
        when = datetime.fromtimestamp(due)
        return f"Rappel {identifier} prévu le {when:%d/%m à %H h %M min %S s}. {body}"
    return f"{KINDS[kind]} {identifier} enregistrée. {body}"


def reminder(request):
    delay = re.fullmatch(
        rf"dans ({NUMBER}) (secondes?|minutes?|heures?|jours?)\b[ ,:]*(.+)", request, re.I
    )
    if delay:
        amount, unit, body = delay.groups()
        seconds = number(amount) * UNITS[unit.lower().rstrip("s")]
        if not 0 < seconds <= 366 * 86400:
            return "Indique un délai entre une seconde et un an."
        return save("rappel", re.sub(r"^d(?:e |['’])", "", body, flags=re.I), time.time() + seconds)

    clock = re.fullmatch(
        r"(?:(aujourd.hui|demain) )?à (\d{1,2})\s*(?:h(?:eures?)?|:)\s*(\d{2})?\b[ ,:]*(.+)",
        request, re.I,
    )
    if clock:
        day, hour, minute, body = clock.groups()
        if int(hour) < 24 and int(minute or 0) < 60:
            now = datetime.now()
            when = now.replace(hour=int(hour), minute=int(minute or 0), second=0, microsecond=0)
            if day and day.casefold() == "demain":
                when += timedelta(days=1)
            if when <= now:
                return "Cette heure est passée. Précise « demain » pour le jour suivant."
            return save("rappel", re.sub(r"^d(?:e |['’])", "", body, flags=re.I), when.timestamp())
    return "Essaie « Rappelle-moi dans 10 minutes de partir » ou « Rappelle-moi demain à 9 h de partir »."


def notify_due():
    if not database_path().exists():
        return
    with database() as db:
        if not db.execute("SELECT 1 FROM items WHERE done=0 AND due<=? LIMIT 1", (time.time(),)).fetchone():
            return
        # Deux sessions ouvertes peuvent consulter le même agenda.
        rows = db.execute(
            "UPDATE items SET done=1 WHERE done=0 AND due<=? RETURNING id, body", (time.time(),)
        ).fetchall()
    for identifier, body in rows:
        print(f"\n\a⏰ Rappel {identifier} — {body}", flush=True)


@contextmanager
def reminder_service():
    stop = Event()

    def watch():
        while not stop.wait(1):
            try:
                notify_due()
            except (OSError, sqlite3.Error) as error:
                print(f"Rappels indisponibles. {error}", flush=True)
                return

    try:
        notify_due()
    except (OSError, sqlite3.Error) as error:
        print(f"Rappels indisponibles. {error}", flush=True)
    worker = Thread(target=watch, daemon=True)
    worker.start()
    try:
        yield
    finally:
        stop.set()
        worker.join()


OPERATIONS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def evaluate(node):
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return Decimal(str(node.value))
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        value = evaluate(node.operand)
        return -value if isinstance(node.op, ast.USub) else value
    if isinstance(node, ast.BinOp) and type(node.op) in OPERATIONS:
        return OPERATIONS[type(node.op)](evaluate(node.left), evaluate(node.right))
    raise ValueError("Opération inconnue.")


def calculate(text):
    expression = re.sub(r"^(?:calcule(?:-moi)?|combien (?:font|fait|vaut))\s*[: ]", "", text)
    expression = expression.replace(",", ".").replace("×", "*").replace("÷", "/").replace("−", "-")
    for word, symbol in (("plus", "+"), ("moins", "-"), ("fois", "*"), ("divisé par", "/")):
        expression = re.sub(rf"\b{word}\b", symbol, expression)
    expression = re.sub(r"(?<=\d)\s*x\s*(?=\d)", "*", expression)
    expression = re.sub(r"\s*(?:%|pour cent)\s*de\s*", "/100*", expression)
    if not re.fullmatch(r"[\d.()+*/\s-]+", expression) or not re.search(r"\d.*[+*/-]", expression):
        return None
    if len(expression) > 160 or re.search(r"\d{29,}", expression):
        return "Le calcul est trop long."
    try:
        result = evaluate(ast.parse(expression.strip(), mode="eval").body)
    except (SyntaxError, ValueError, DecimalException):
        return "Calcul impossible. Vérifie les opérations et les divisions par zéro."
    return "Résultat = " + format(result.normalize(), "f").replace(".", ",")


def context_for(question):
    """Seules les rubriques citées par l'utilisateur sont chargées pour ce tour."""
    kinds = re.findall(r"\bmes (notes|tâches|rappels)\b", question.casefold())
    return "\n".join(show_items(kind[:-1]) for kind in dict.fromkeys(kinds))


def handle(question):
    """Les écritures exigent une commande explicite, jamais une sortie de modèle."""
    text = re.sub(r"^(?:kubiko[ ,]+|s.il te plaît[ ,]+)", "", question, flags=re.I).strip()
    command = text.casefold().rstrip(" .!?")
    if command in ("/aide", "aide", "que peux-tu faire", "qu'est-ce que tu sais faire"):
        return HELP
    if re.fullmatch(r"(?:quelle heure est[- ]il|il est quelle heure|donne-moi l.heure|/heure)", command):
        return datetime.now().strftime("Il est %H h %M.")
    if command in ("/date", "quelle est la date", "on est quel jour", "quelle est la date aujourd'hui",
                   "quelle est la date aujourd’hui", "quel jour sommes-nous", "quelle est la date du jour"):
        now = datetime.now()
        day = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")[now.weekday()]
        return f"Nous sommes {day} {now:%d/%m/%Y}."
    match = re.fullmatch(
        r"(?:/|(?:liste |affiche |montre-moi |quels sont |quelles sont |lis-moi )?"
        r"(?:mes |les )?)(notes|tâches|rappels)", command
    )
    if match:
        return show_items(match[1][:-1])
    match = re.fullmatch(rf"(termine la tâche|annule le rappel|supprime la note) (?:numéro )?({NUMBER})", command)
    if match:
        kind = match[1].split()[-1]
        identifier = number(match[2])
        with database() as db:
            if kind == "tâche":
                sql = "UPDATE items SET done=1 WHERE kind=? AND id=? AND done=0"
            else:
                sql = "DELETE FROM items WHERE kind=? AND id=? AND done=0"
            if not db.execute(sql, (kind, identifier)).rowcount:
                return f"{KINDS[kind]} {identifier} introuvable."
        action = {"tâche": "terminée", "note": "supprimée", "rappel": "annulé"}[kind]
        return f"{KINDS[kind]} {identifier} {action}."
    match = re.fullmatch(r"(?:rappelle[- ]moi|/rappel)\s+(.+)", text, re.I)
    if match:
        return reminder(match[1])
    match = re.fullmatch(r"(?:note que|prends une note|ajoute une note|/note|note(?=\s*:))[ :,]+(.+)", text, re.I)
    if match:
        return save("note", match[1])
    match = re.fullmatch(r"(?:ajoute une tâche|ajoute à mes tâches|/tâche)[ :,]+(.+)", text, re.I)
    if match:
        return save("tâche", match[1])
    return calculate(command)
