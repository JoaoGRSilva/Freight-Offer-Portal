import pytest

from analytics import config as C
from services import plant_repository


def test_demo_usa_diretorio_de_dados_separado():
    assert C.DATABASES["fretes"].parent == C.DATA_DIR
    assert C.DATABASES["users"].parent == C.DATA_DIR
    assert C.DATABASES["settings"].parent == C.DATA_DIR
    assert C.PARQUET_PATH == C.DATA_DIR / "processed" / "baseEA.parquet"


def test_demo_nao_usa_fallback_de_plantas_reais(
    isolated_databases,
    monkeypatch,
):
    from services.user_repository import initialize_users

    initialize_users()
    monkeypatch.setattr(C, "IS_DEMO", True)
    plant_repository._invalidate_cache()

    try:
        assert plant_repository.known_codes() == set()
    finally:
        plant_repository._invalidate_cache()


def test_demo_recusa_pasta_com_arquivos_sem_marcador(tmp_path, monkeypatch):
    from services.demo_setup import prepare_demo_directory

    monkeypatch.setattr(C, "IS_DEMO", True)
    monkeypatch.setattr(C, "DATA_DIR", tmp_path)
    (tmp_path / "users.db").write_bytes(b"arquivo preexistente")

    with pytest.raises(RuntimeError, match="já contém arquivos"):
        prepare_demo_directory()


def test_demo_inicializa_custos_com_valores_ficticios(
    isolated_databases,
    monkeypatch,
):
    from services.cost_settings import (
        get_cost_parameters,
        initialize_cost_settings,
    )

    monkeypatch.setattr(C, "IS_DEMO", True)
    initialize_cost_settings()

    parametros = get_cost_parameters()

    assert parametros["fuel_prices"]["SP"] == 6.0
    assert parametros["antt"][3]["ccd"] == 3.0
    assert parametros["antt"][3]["cc"] == 230.0
