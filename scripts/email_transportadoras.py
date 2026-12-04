"""Preenche os e-mails de aviso das transportadoras em lote, via planilha.

  1) python scripts/emails_transportadoras.py exportar
        -> cria um CSV na pasta de dados do ambiente ativo (abra no Excel e preencha a coluna "email")
  2) python scripts/emails_transportadoras.py importar
        -> lê o CSV e grava os e-mails (linhas com e-mail vazio são ignoradas)

Não apague nem altere a coluna "id". Salve como CSV (separado por ponto e vírgula).
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from analytics import config as C  # noqa: E402
from services import carrier_repository as repo  # noqa: E402

ARQUIVO = C.DATA_DIR / "transportadoras_emails.csv"


def exportar():
    repo.initialize_carriers()
    ARQUIVO.parent.mkdir(parents=True, exist_ok=True)
    with open(ARQUIVO, "w", newline="", encoding="utf-8-sig") as f:   # utf-8-sig: acentos no Excel
        w = csv.writer(f, delimiter=";")
        w.writerow(["id", "nome", "codigos_sap", "email"])
        for c in repo.list_carriers():
            w.writerow([c["id"], c["name"], ", ".join(c["sap_codes"]), c["notification_email"] or ""])
    print(f"Planilha criada: {ARQUIVO}")


def importar():
    if not ARQUIVO.exists():
        sys.exit(f"Arquivo não encontrado: {ARQUIVO}. Rode 'exportar' primeiro.")
    ok = erros = 0
    with open(ARQUIVO, newline="", encoding="utf-8-sig") as f:
        for linha in csv.DictReader(f, delimiter=";"):
            email = (linha.get("email") or "").strip()
            if not email:
                continue
            try:
                repo.set_notification_email(int(linha["id"]), email)
                ok += 1
            except (ValueError, KeyError, TypeError) as exc:
                erros += 1
                print(f"  erro na linha {linha.get('nome')!r}: {exc}")
    print(f"{ok} e-mail(s) gravado(s), {erros} erro(s).")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("exportar", "importar"):
        sys.exit(__doc__)
    exportar() if sys.argv[1] == "exportar" else importar()