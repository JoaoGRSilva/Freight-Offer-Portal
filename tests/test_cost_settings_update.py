
import pytest

from services import cost_settings


@pytest.fixture
def initialized_settings(isolated_databases):
    cost_settings.initialize_cost_settings()
    return cost_settings.get_cost_parameters()


def test_update_cost_parameters_persists_values(initialized_settings):
    params = initialized_settings

    antt = {
        eixos: {"ccd": dados["ccd"] + 1, "cc": dados["cc"] + 1}
        for eixos, dados in params["antt"].items()
    }

    fuel = {
        uf: price + 1
        for uf, price in params["fuel_prices"].items()
    }

    consumption = {
        key: value + 1
        for key, value in params["consumption"].items()
    }

    cost_settings.update_cost_parameters(
        antt_data=antt,
        fuel_prices=fuel,
        consumption_data=consumption,
    )

    updated = cost_settings.get_cost_parameters()

    assert updated["antt"] == antt
    assert updated["fuel_prices"] == fuel
    assert updated["consumption"] == consumption


def test_update_rejects_negative_fuel_price(initialized_settings):
    params = initialized_settings

    fuel = dict(params["fuel_prices"])
    first_uf = next(iter(fuel))
    fuel[first_uf] = -1

    with pytest.raises(ValueError, match="Preço de combustível"):
        cost_settings.update_cost_parameters(
            antt_data=params["antt"],
            fuel_prices=fuel,
            consumption_data=params["consumption"],
        )


def test_update_rejects_missing_antt_entry(initialized_settings):
    params = initialized_settings
    antt = dict(params["antt"])
    antt.pop(next(iter(antt)))

    with pytest.raises(ValueError, match="estrutura dos parâmetros ANTT"):
        cost_settings.update_cost_parameters(
            antt_data=antt,
            fuel_prices=params["fuel_prices"],
            consumption_data=params["consumption"],
        )


def test_update_rejects_zero_consumption(initialized_settings):
    params = initialized_settings
    consumption = dict(params["consumption"])
    first_key = next(iter(consumption))
    consumption[first_key] = 0

    with pytest.raises(ValueError, match="Consumo"):
        cost_settings.update_cost_parameters(
            antt_data=params["antt"],
            fuel_prices=params["fuel_prices"],
            consumption_data=consumption,
        )
