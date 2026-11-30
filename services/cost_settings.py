
"""Persistência dos parâmetros de custos de frete."""

from analytics.truck import antt, consumo_tabela, preco_gasolina_max
from services.db import connect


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

        # Carrega os valores padrão da ANTT.
        conn.executemany("""
            INSERT OR IGNORE INTO cost_antt (eixos, ccd, cc)
            VALUES (?, ?, ?)
        """, [
            (eixos, dados["ccd"], dados["cc"])
            for eixos, dados in antt.items()
        ])

        # Carrega os preços de combustível padrão.
        conn.executemany("""
            INSERT OR IGNORE INTO cost_fuel_prices (uf, price)
            VALUES (?, ?)
        """, [
            (uf, preco)
            for uf, preco in preco_gasolina_max.items()
        ])

        # Carrega os consumos padrão.
        conn.executemany("""
            INSERT OR IGNORE INTO cost_consumption (
                categoria, eixos, pavimento, consumption
            )
            VALUES (?, ?, ?, ?)
        """, [
            (categoria, eixos, pavimento, consumo)
            for (categoria, eixos, pavimento), consumo
            in consumo_tabela.items()
        ])


def get_cost_parameters():
    """Retorna os parâmetros de custos armazenados no banco."""

    with connect("settings") as conn:
        antt_data = conn.execute("""
            SELECT eixos, ccd, cc
            FROM cost_antt
        """).fetchall()

        fuel_data = conn.execute("""
            SELECT uf, price
            FROM cost_fuel_prices
        """).fetchall()

        consumption_data = conn.execute("""
            SELECT categoria, eixos, pavimento, consumption
            FROM cost_consumption
        """).fetchall()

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
    }