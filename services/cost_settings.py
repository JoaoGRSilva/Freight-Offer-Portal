"""Persistência dos parâmetros de custos de frete."""

import math

from analytics import config as C
from analytics.truck import antt, consumo_tabela, preco_gasolina_max
from services.db import connect


PERCENTUAL_DIESEL_PADRAO = 0.41


def initialize_cost_settings():
    """Cria as tabelas e carrega os valores padrão sem sobrescrever alterações."""

    with connect("settings") as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS cost_antt (
                eixos INTEGER PRIMARY KEY,
                ccd REAL NOT NULL,
                cc REAL NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS cost_fuel_prices (
                uf TEXT PRIMARY KEY,
                price REAL NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS cost_consumption (
                categoria TEXT NOT NULL,
                eixos INTEGER NOT NULL,
                pavimento TEXT NOT NULL,
                consumption REAL NOT NULL,
                PRIMARY KEY (categoria, eixos, pavimento)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS cost_market_parameters (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                diesel_share REAL NOT NULL
            )
        """)

        if C.IS_DEMO:
            # Valores deliberadamente fictícios: não reproduzem tabelas internas.
            antt_inicial = {
                2: {"ccd": 2.50, "cc": 200.00},
                3: {"ccd": 3.00, "cc": 230.00},
                4: {"ccd": 3.50, "cc": 260.00},
                5: {"ccd": 4.00, "cc": 290.00},
                6: {"ccd": 4.50, "cc": 320.00},
                7: {"ccd": 5.00, "cc": 350.00},
                9: {"ccd": 5.50, "cc": 380.00},
            }
            precos_iniciais = {
                uf: 6.00 for uf in preco_gasolina_max
            }
            consumo_inicial = {}
            fatores_categoria = {"baixo": 0.0, "medio": 0.4, "alto": 0.8}
            for categoria, fator in fatores_categoria.items():
                for eixos in antt_inicial:
                    for pavimento in ("r", "c"):
                        base_consumo = 4.0 - (eixos * 0.18) - fator
                        if pavimento == "c":
                            base_consumo -= 0.3
                        consumo_inicial[(categoria, eixos, pavimento)] = max(
                            1.2, round(base_consumo, 2)
                        )
        else:
            antt_inicial = antt
            precos_iniciais = preco_gasolina_max
            consumo_inicial = consumo_tabela

        conn.executemany("""
            INSERT OR IGNORE INTO cost_antt (eixos, ccd, cc)
            VALUES (?, ?, ?)
        """, [
            (eixos, dados["ccd"], dados["cc"])
            for eixos, dados in antt_inicial.items()
        ])

        conn.executemany("""
            INSERT OR IGNORE INTO cost_fuel_prices (uf, price)
            VALUES (?, ?)
        """, [
            (uf, preco)
            for uf, preco in precos_iniciais.items()
        ])

        conn.executemany("""
            INSERT OR IGNORE INTO cost_consumption (
                categoria, eixos, pavimento, consumption
            )
            VALUES (?, ?, ?, ?)
        """, [
            (categoria, eixos, pavimento, consumo)
            for (categoria, eixos, pavimento), consumo
            in consumo_inicial.items()
        ])

        conn.execute("""
            INSERT OR IGNORE INTO cost_market_parameters (id, diesel_share)
            VALUES (1, ?)
        """, (PERCENTUAL_DIESEL_PADRAO,))


def get_cost_parameters():
    """Retorna os parâmetros de custos armazenados no banco."""

    with connect("settings") as conn:
        antt_data = conn.execute("""
            SELECT eixos, ccd, cc FROM cost_antt
        """).fetchall()

        fuel_data = conn.execute("""
            SELECT uf, price FROM cost_fuel_prices
        """).fetchall()

        consumption_data = conn.execute("""
            SELECT categoria, eixos, pavimento, consumption
            FROM cost_consumption
        """).fetchall()

        market_data = conn.execute("""
            SELECT diesel_share
            FROM cost_market_parameters
            WHERE id = 1
        """).fetchone()

    return {
        "antt": {
            row["eixos"]: {"ccd": row["ccd"], "cc": row["cc"]}
            for row in antt_data
        },
        "fuel_prices": {
            row["uf"]: row["price"]
            for row in fuel_data
        },
        "consumption": {
            (row["categoria"], row["eixos"], row["pavimento"]):
                row["consumption"]
            for row in consumption_data
        },
        "market_diesel_share": (
            market_data["diesel_share"]
            if market_data else PERCENTUAL_DIESEL_PADRAO
        ),
    }


def update_cost_parameters(
    *,
    antt_data,
    fuel_prices,
    consumption_data,
    diesel_share_percent=None,
):
    """Atualiza os parâmetros existentes, validando todos os valores."""

    current = get_cost_parameters()

    def validate_number(value, label, *, allow_zero=False):
        try:
            if isinstance(value, bool):
                raise ValueError

            number = float(value)

            if not math.isfinite(number):
                raise ValueError

            if number < 0 or (not allow_zero and number == 0):
                raise ValueError

            return number

        except (TypeError, ValueError, OverflowError):
            condition = "maior ou igual a zero" if allow_zero else "maior que zero"
            raise ValueError(
                f"{label} deve ser um número válido {condition}."
            )

    if not isinstance(antt_data, dict) or set(antt_data) != set(current["antt"]):
        raise ValueError("A estrutura dos parâmetros ANTT é inválida.")

    if not isinstance(fuel_prices, dict) or set(fuel_prices) != set(current["fuel_prices"]):
        raise ValueError("A estrutura dos preços de combustível é inválida.")

    if not isinstance(consumption_data, dict) or set(consumption_data) != set(current["consumption"]):
        raise ValueError("A estrutura dos consumos é inválida.")

    validated_antt = {}

    for eixos, values in antt_data.items():
        if not isinstance(values, dict):
            raise ValueError("Parâmetros ANTT inválidos.")

        validated_antt[eixos] = {
            "ccd": validate_number(
                values.get("ccd"),
                f"CCD para {eixos} eixos",
                allow_zero=True,
            ),
            "cc": validate_number(
                values.get("cc"),
                f"CC para {eixos} eixos",
                allow_zero=True,
            ),
        }

    validated_fuel = {
        uf: validate_number(price, f"Preço de combustível de {uf}")
        for uf, price in fuel_prices.items()
    }

    validated_consumption = {
        key: validate_number(
            value,
            f"Consumo de {key[0]} / {key[1]} eixos / {key[2]}",
        )
        for key, value in consumption_data.items()
    }

    if diesel_share_percent is None:
        validated_diesel_share = current["market_diesel_share"]
    else:
        percentual = validate_number(
            diesel_share_percent,
            "Percentual de participação do diesel",
        )

        if percentual > 100:
            raise ValueError(
                "O percentual de participação do diesel não pode ser maior que 100."
            )

        validated_diesel_share = percentual / 100

    with connect("settings") as conn:
        conn.executemany("""
            UPDATE cost_antt
            SET ccd = ?, cc = ?
            WHERE eixos = ?
        """, [
            (values["ccd"], values["cc"], eixos)
            for eixos, values in validated_antt.items()
        ])

        conn.executemany("""
            UPDATE cost_fuel_prices
            SET price = ?
            WHERE uf = ?
        """, [
            (price, uf)
            for uf, price in validated_fuel.items()
        ])

        conn.executemany("""
            UPDATE cost_consumption
            SET consumption = ?
            WHERE categoria = ? AND eixos = ? AND pavimento = ?
        """, [
            (value, categoria, eixos, pavimento)
            for (categoria, eixos, pavimento), value
            in validated_consumption.items()
        ])

        conn.execute("""
            UPDATE cost_market_parameters
            SET diesel_share = ?
            WHERE id = 1
        """, (validated_diesel_share,))
