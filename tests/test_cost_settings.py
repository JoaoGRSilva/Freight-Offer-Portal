import copy
import pytest

from services.cost_settings import (
    initialize_cost_settings,
    get_cost_parameters,
    update_cost_parameters,
)

@pytest.fixture
def isolated_cost_settings_db(tmp_path, monkeypatch):
    from services import db

    monkeypatch.setitem(
        db.DATABASES,
        "settings",
        tmp_path / "settings_test.db",
    )


def test_initialize_cost_settings(isolated_databases):
    from services.cost_settings import (
        initialize_cost_settings,
        get_cost_parameters,
    )

    initialize_cost_settings()

    parameters = get_cost_parameters()

    assert parameters["antt"]
    assert parameters["fuel_prices"]
    assert parameters["consumption"]

    assert 2 in parameters["antt"]
    assert "SP" in parameters["fuel_prices"]
    assert ("medio", 2, "r") in parameters["consumption"]


def test_initialize_does_not_overwrite_existing_values(isolated_databases):
    from services.db import connect
    from services.cost_settings import (
        initialize_cost_settings,
        get_cost_parameters,
    )

    initialize_cost_settings()

    with connect("settings") as conn:
        conn.execute("""
            UPDATE cost_fuel_prices
            SET price = 99.99
            WHERE uf = 'SP'
        """)

    initialize_cost_settings()

    parameters = get_cost_parameters()

    assert parameters["fuel_prices"]["SP"] == 99.99






def test_update_cost_parameters_salva_alteracoes(isolated_databases):
    initialize_cost_settings()

    parametros = get_cost_parameters()

    # Altera um parâmetro de cada tabela.
    parametros["antt"][2]["ccd"] = 2.50
    parametros["fuel_prices"]["SP"] = 5.99
    parametros["consumption"][("medio", 2, "r")] = 3.00

    update_cost_parameters(
        antt_data=parametros["antt"],
        fuel_prices=parametros["fuel_prices"],
        consumption_data=parametros["consumption"],
    )

    atualizados = get_cost_parameters()

    assert atualizados["antt"][2]["ccd"] == 2.50
    assert atualizados["fuel_prices"]["SP"] == 5.99
    assert atualizados["consumption"][("medio", 2, "r")] == 3.00


def test_update_cost_parameters_rejeita_valor_invalido_sem_salvar(
    isolated_databases,
):
    initialize_cost_settings()

    originais = get_cost_parameters()
    parametros = copy.deepcopy(originais)

    parametros["antt"][2]["ccd"] = 999.00
    parametros["fuel_prices"]["SP"] = 0

    with pytest.raises(ValueError):
        update_cost_parameters(
            antt_data=parametros["antt"],
            fuel_prices=parametros["fuel_prices"],
            consumption_data=parametros["consumption"],
        )

    atuais = get_cost_parameters()

    # Nenhuma alteração pode ser salva parcialmente.
    assert atuais == originais



def test_percentual_diesel_inicia_com_41_por_cento(
    isolated_cost_settings_db,
    ):
    from services.cost_settings import (
        initialize_cost_settings,
        get_cost_parameters,
    )

    initialize_cost_settings()

    parametros = get_cost_parameters()

    assert parametros["market_diesel_share"] == pytest.approx(0.41)


def test_update_percentual_diesel():
    from services.cost_settings import (
        initialize_cost_settings,
        get_cost_parameters,
        update_cost_parameters,
    )

    initialize_cost_settings()
    parametros = get_cost_parameters()

    update_cost_parameters(
        antt_data=parametros["antt"],
        fuel_prices=parametros["fuel_prices"],
        consumption_data=parametros["consumption"],
        diesel_share_percent=40,
    )

    atualizados = get_cost_parameters()

    assert atualizados["market_diesel_share"] == pytest.approx(0.40)


def test_update_rejeita_percentual_diesel_acima_de_100():
    from services.cost_settings import (
        initialize_cost_settings,
        get_cost_parameters,
        update_cost_parameters,
    )

    initialize_cost_settings()
    parametros = get_cost_parameters()

    percentual_antes = parametros["market_diesel_share"]

    with pytest.raises(ValueError):
        update_cost_parameters(
            antt_data=parametros["antt"],
            fuel_prices=parametros["fuel_prices"],
            consumption_data=parametros["consumption"],
            diesel_share_percent=101,
        )

    percentual_depois = get_cost_parameters()["market_diesel_share"]

    assert percentual_depois == pytest.approx(percentual_antes)
