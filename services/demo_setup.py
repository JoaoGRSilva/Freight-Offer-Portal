"""Inicialização isolada de dados sintéticos para apresentações."""
from __future__ import annotations

import os
from datetime import date, timedelta

import pandas as pd

from analytics import config as C
from services.carrier_repository import list_carriers, save_carrier
from services.db import connect
from services.plant_repository import save_plant
from services.user_repository import list_users, save_user


DEMO_PLANT = {
    "code": "9001",
    "name": "Unidade Demonstrativa",
    "zip_code": "00000-000",
    "city": "Cidade Exemplo",
    "state": "SP",
}

DEMO_CARRIERS = (
    "Transportadora Horizonte",
    "Logística Exemplo",
    "Cargas do Vale",
)


def prepare_demo_directory() -> None:
    """Recusa iniciar a Demo sobre uma pasta preexistente não identificada."""
    if not C.IS_DEMO:
        raise RuntimeError("prepare_demo_directory só pode rodar em APP_ENV=demo.")

    C.DATA_DIR.mkdir(parents=True, exist_ok=True)
    marker = C.DATA_DIR / ".demo_environment"
    if marker.exists():
        return

    arquivos_existentes = [
        path for path in C.DATA_DIR.rglob("*")
        if path.is_file()
    ]
    if arquivos_existentes:
        raise RuntimeError(
            "A pasta data_demo já contém arquivos, mas não possui o marcador "
            ".demo_environment. Por segurança, a aplicação não vai utilizá-la. "
            "Verifique se ela está vazia ou mova os arquivos para outro local "
            "antes de iniciar a Demo."
        )

    marker.write_text(
        "Ambiente demonstrativo criado pela aplicação. Dados fictícios.\n",
        encoding="utf-8",
    )



def _ensure_admin() -> None:
    email = (os.getenv("DEMO_ADMIN_EMAIL") or "").strip().lower()
    password = os.getenv("DEMO_ADMIN_PASSWORD") or ""

    if not email or len(password) < 12:
        raise RuntimeError(
            "Configure DEMO_ADMIN_EMAIL e DEMO_ADMIN_PASSWORD "
            "com uma senha de pelo menos 12 caracteres."
        )

    users = list_users()

    existing = next(
        (u for u in users if u.email.lower() == email),
        None,
    )

    if existing and existing.role != "internal":
        raise RuntimeError(
            "O e-mail configurado para o administrador Demo "
            "já pertence a uma conta de transportadora."
        )

    # Cria o administrador ou sincroniza as credenciais
    # configuradas no Render com a conta existente.
    save_user(
        name="Administrador da Demonstração",
        email=email,
        password=password,
        profile="admin",
        carrier="",
        plants=[],
        active=True,
        user_id=existing.id if existing else None,
    )


def _ensure_carriers() -> None:
    existentes = {c["name"] for c in list_carriers()}
    for name in DEMO_CARRIERS:
        if name not in existentes:
            save_carrier(name=name, aliases=[name])


def _ensure_carrier_users() -> None:
    password = os.getenv("DEMO_CARRIER_PASSWORD") or ""
    if len(password) < 12:
        return

    emails = {
        "Transportadora Horizonte": "horizonte@demo.invalid",
        "Logística Exemplo": "logistica@demo.invalid",
        "Cargas do Vale": "vale@demo.invalid",
    }
    existentes = {u.email.lower() for u in list_users()}
    for carrier, email in emails.items():
        if email not in existentes:
            save_user(
                name=f"Usuário {carrier}",
                email=email,
                password=password,
                profile="carrier",
                carrier=carrier,
                plants=[],
                active=True,
            )


def _historico_sintetico() -> pd.DataFrame:
    hoje = date.today()
    cidades = ("Cidade Alfa", "Cidade Beta", "Cidade Gama")
    ceps = ("12345001", "12345002", "12345003")
    rows = []

    for carrier_index, carrier in enumerate(DEMO_CARRIERS):
        for trip in range(1, 5):
            criada = hoje - timedelta(days=trip * 18 + carrier_index * 3)
            finalizada = criada + timedelta(days=2 + (trip % 3))
            rows.append({
                "freight_id": f"DEMO-{carrier_index + 1}-{trip:03d}",
                "pd_header": f"PED-DEMO-{carrier_index + 1}-{trip:03d}",
                "issuing_plant_code": DEMO_PLANT["code"],
                "service_agent_description": carrier,
                "sla_met": bool((trip + carrier_index) % 4 != 0),
                "negotiated_value": float(1100 + carrier_index * 120 + trip * 35),
                "quantity": float(9000 + trip * 500),
                "service_agent_group": "VBR6",
                "customer_city": cidades[(trip - 1) % len(cidades)],
                "cep": ceps[(trip - 1) % len(ceps)],
                "created_on": pd.Timestamp(criada),
                "due_date": pd.Timestamp(criada + timedelta(days=3)),
                "finish_date": pd.Timestamp(finalizada),
                "billing_date": pd.Timestamp(finalizada + timedelta(days=1)),
                "savings_value": float(80 + carrier_index * 15 + trip * 5),
                "lead_time_days": float((finalizada - criada).days),
                "year_month": criada.strftime("%Y-%m"),
                "customer_region": "SP",
                "customer_name": f"Cliente Demonstrativo {trip}",
                "customer_id": f"CLI-DEMO-{trip:03d}",
            })

    return pd.DataFrame(rows)


def _ensure_parquet() -> None:
    caminho = C.PARQUET_PATH
    caminho.parent.mkdir(parents=True, exist_ok=True)
    if caminho.exists():
        return

    try:
        _historico_sintetico().to_parquet(caminho, index=False)
    except ImportError as exc:
        raise RuntimeError(
            "Para gerar o histórico sintético da Demo, instale pyarrow "
            "no ambiente virtual: python -m pip install pyarrow."
        ) from exc


def _ensure_freights() -> None:
    from services.freight_cost import calcular_custos
    from services.freight_repository import (
        listar_fretes,
        publicar_oferta,
        salvar_fretes,
    )

    if listar_fretes():
        return

    planta = {
        "codigo": DEMO_PLANT["code"],
        "nome": DEMO_PLANT["name"],
        "cep": DEMO_PLANT["zip_code"],
        "cidade": DEMO_PLANT["city"],
        "uf": DEMO_PLANT["state"],
    }

    amostras = []
    for index, (destino, peso) in enumerate(
        (("Cidade Alfa", 12000), ("Cidade Beta", 16500), ("Cidade Gama", 21000)),
        start=1,
    ):
        distancia = 150.0 + index * 25
        trechos = [{"distancia_km": distancia, "pavimento": "r"}]
        calculo = calcular_custos(
            uf="SP",
            peso_kg=float(peso),
            eixos=3,
            categoria="medio",
            trechos=trechos,
        )

        amostras.append({
            "num": f"DEMO-{9000 + index}",
            "motoristas": [],
            "possui_motorista": False,
            "status_inicial": "em_preparacao",
            "pedidos": [f"PED-DEMO-{index:03d}"],
            "customer": f"CLI-DEMO-{index:03d}",
            "clientes": [{
                "customer_id": f"CLI-DEMO-{index:03d}",
                "customer_name": f"Cliente Demonstrativo {index}",
            }],
            "pedidos_clientes": [{
                "pedido": f"PED-DEMO-{index:03d}",
                "customer_id": f"CLI-DEMO-{index:03d}",
            }],
            "peso_kg": float(peso),
            "data_carga": date.today().strftime("%d/%m/%Y"),
            "planta": planta,
            "origem": DEMO_PLANT["city"],
            "destino": destino,
            "uf": "SP",
            "stops": [f"{destino}-SP"],
            "transfer_planta": None,
            "tipo": "Direta",
            "troca_nota": False,
            "cep": "12345-001",
            "materiais": [],
            "km_trechos": [distancia],
            "km_estimado": distancia,
            "trechos": trechos,
            "eixos": 3,
            "categoria": "medio",
            "calculo": calculo,
            "recomendacao": {
                "transportadora": DEMO_CARRIERS[(index - 1) % len(DEMO_CARRIERS)],
                "alternativas": [],
            },
        })

    salvar_fretes(amostras)
    for frete in listar_fretes():
        if str(frete.get("num", "")).startswith("DEMO-"):
            publicar_oferta(frete["id"])


def initialize_demo_environment() -> None:
    """Cria dados demonstrativos uma única vez, sem ler dados de desenvolvimento."""
    if not C.IS_DEMO:
        raise RuntimeError("initialize_demo_environment só pode rodar em APP_ENV=demo.")

    save_plant(
        code=DEMO_PLANT["code"],
        name=DEMO_PLANT["name"],
        zip_code=DEMO_PLANT["zip_code"],
        city=DEMO_PLANT["city"],
        state=DEMO_PLANT["state"],
        active=True,
        validation_status="VALIDADO",
        notes="Cadastro fictício exclusivo do ambiente demonstrativo.",
    )
    _ensure_admin()
    _ensure_carriers()
    _ensure_carrier_users()
    from services.carrier_repository import backfill_users_from_carrier_name
    backfill_users_from_carrier_name()
    _ensure_parquet()
    _ensure_freights()
