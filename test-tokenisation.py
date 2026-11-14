
from transformers import AutoTokenizer

tokenizer = AutoTokenizer.from_pretrained("bert-base-multilingual-cased")

phrases = [
    "Bonjour, je suis ingénieur DevOps.",
    "Hello, I am a DevOps engineer.",
    "Kubernetes déploie des applications.",
    "L'intelligence artificielle est intéressante."
]

for phrase in phrases:
    tokens = tokenizer.tokenize(phrase)
    ids = tokenizer.encode(phrase, add_special_tokens=False)

    print("Phrase :", phrase)
    print("Tokens :", tokens)
    print("IDs    :", ids)
    print("Nombre :", len(ids))
    print("-" * 45)
