"""Importação inicial das transportadoras a partir do histórico (rodar UMA vez).

Agrupa os pares (service_agent, service_agent_description) pelo nome normalizado
(sem acento/pontuação/LTDA/S.A.) e cria uma transportadora por grupo, com todos
os códigos SAP e nomes encontrados.

Uso (na raiz do projeto, com o .venv ativo):
    python scripts/importar_transportadoras.py            # só mostra o que faria
    python scripts/importar_transportadoras.py --apply    # grava no banco

FAÇA UMA CÓPIA de data/users.db antes de usar --apply.
"""
import argparse
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from analytics import config as C  # noqa: E402
from services import carrier_repository as repo  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="grava no banco")
    ap.add_argument("--parquet", default=str(C.PARQUET_PATH))
    args = ap.parse_args()

    df = pd.read_parquet(args.parquet, columns=["service_agent", "service_agent_description"])
    df = df.dropna(subset=["service_agent_description"])
    df["service_agent_description"] = df["service_agent_description"].astype(str).str.strip()
    df = df[df["service_agent_description"].ne("")]

    nomes = defaultdict(Counter)   # chave normalizada -> contagem de nomes originais
    codigos = defaultdict(set)     # chave normalizada -> códigos SAP
    for code, name in zip(df["service_agent"], df["service_agent_description"]):
        key = repo.normalize_name(name)
        if not key:
            continue
        nomes[key][name] += 1
        if pd.notna(code) and str(code).strip():
            codigos[key].add(str(code).strip())

    repo.initialize_carriers()
    novos = existentes = 0
    for key in sorted(nomes):
        principal = nomes[key].most_common(1)[0][0]
        todos = sorted(nomes[key])
        cods = sorted(codigos[key])
        ja = repo.resolve_carrier_id(principal)
        if ja:
            existentes += 1
            if args.apply:
                for c in cods:
                    try:
                        repo.add_sap_code(ja, c)
                    except ValueError as exc:
                        print("  aviso:", exc)
            continue
        novos += 1
        flag = "  <-- vários códigos" if len(cods) > 1 else ""
        print(f"+ {principal}  codigos={cods}{flag}")
        if args.apply:
            try:
                repo.save_carrier(principal, aliases=todos, sap_codes=cods)
            except ValueError as exc:
                print("  ERRO:", exc)

    print(f"\n{novos} nova(s), {existentes} já cadastrada(s). "
          f"{'GRAVADO.' if args.apply else 'Simulação: use --apply para gravar.'}")
    if args.apply:
        repo.backfill_users_from_carrier_name()
        print("Usuários de transportadora existentes foram vinculados (carrier_id).")


if __name__ == "__main__":
    main()