from services.db import connect

with connect("settings") as conn:
    print("TABELAS:")

    tabelas = conn.execute("""
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
        ORDER BY name
    """).fetchall()

    if not tabelas:
        print("Nenhuma tabela encontrada.")
    else:
        for tabela in tabelas:
            print("-", tabela["name"])