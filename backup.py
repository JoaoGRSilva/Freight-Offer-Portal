import sqlite3, shutil
from datetime import datetime
from pathlib import Path

ORIGEM = Path("data")
DESTINO = Path("backups") / datetime.now().strftime("%d-%m-%Y_%H%M")
DESTINO.mkdir(parents=True, exist_ok=True)


for nome in ("frete.db", "users.db", "settings.db"):
    origem = ORIGEM / nome
    if not origem.exists:
        continue

    with sqlite3.connect(origem) as src, sqlite3.connect(DESTINO / nome) as dst:
        src.backup(dst)

for antigo in sorted(Path("backups").iterdir())[:-14]:
    shutil.rmtree(antigo)