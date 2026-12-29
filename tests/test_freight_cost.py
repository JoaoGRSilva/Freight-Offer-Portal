
from services import freight_cost
from services.cost_settings import (
    initialize_cost_settings,
    get_cost_parameters,
    update_cost_parameters,
)
import pytest


def test_calcular_custos_utiliza_parametros_atualizados(isolated_databases):
    initialize_cost_settings()

    parametros = get_cost_parameters()


    parametros["antt"][2]["ccd"] = 2.00
    parametros["antt"][2]["cc"] = 100.00
    parametros["fuel_prices"]["SP"] = 5.00
    parametros["consumption"][("medio", 2, "r")] = 2.00

    update_cost_parameters(
        antt_data=parametros["antt"],
        fuel_prices=parametros["fuel_prices"],
        consumption_data=parametros["consumption"],
        diesel_share_percent=40,
    )

    resultado = freight_cost.calcular_custos(
        uf="SP",
        peso_kg=10000,
        eixos=2,
        categoria="medio",
        trechos=[
            {
                "distancia_km": 100,
                "pavimento": "r",
            }
        ],
    )

    assert resultado["antt"] == 300.00
    assert resultado["distancia_total_km"] == 100
    assert resultado["litros_totais"] == 50
    assert resultado["custo_combustivel"] == 250
    assert resultado["mercado"] == pytest.approx(250 / 0.40)
