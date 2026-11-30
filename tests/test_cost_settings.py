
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
