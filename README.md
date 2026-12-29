# 🚚 Freight Offer Portal

![Python](https://img.shields.io/badge/Python-306998?style=for-the-badge&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-172334?style=for-the-badge&logo=flask&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-075985?style=for-the-badge&logo=sqlite&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-150458?style=for-the-badge&logo=pandas&logoColor=white)
![pytest](https://img.shields.io/badge/pytest-186D77?style=for-the-badge&logo=pytest&logoColor=white)

**Quem pode levar essa carga e por quanto?** O portal reúne a oferta de frete, a negociação com transportadoras e o acompanhamento da confirmação no SAP. O histórico de viagens ajuda o operador a escolher quem convidar para a próxima rota.

[Rodar a demo](#-demo-local) · [Guia completo](DEMO.md) · [Administração](README_ADMIN.md) · [Testes](#-testes)

## 🗺️ Da oferta à confirmação

| Etapa | O que acontece |
| --- | --- |
| 01 · Preparar | O operador informa origem, destino e características da carga. |
| 02 · Comparar | O portal considera o peso, o histórico de rotas e a região de destino para sugerir transportadoras. |
| 03 · Negociar | Operador e transportadora acompanham as propostas e a decisão no portal. |
| 04 · Conferir | A equipe acompanha a confirmação no SAP e consulta o histórico da operação. |

## ☕ Demo local

Com um ambiente virtual Python ativo, instale as dependências e gere uma chave exclusiva para a demonstração.

```bash
python -m pip install -r requirements.txt
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Crie um arquivo `.env` na raiz seguindo o [guia da demo](DEMO.md). Defina `APP_ENV=demo`, use a chave gerada em `DEMO_FLASK_SECRET_KEY` e configure `DEMO_ADMIN_EMAIL` e `DEMO_ADMIN_PASSWORD` com um e-mail fictício e uma senha exclusiva de pelo menos 12 caracteres. Deixe `PRODUCAO` vazio.

```bash
python app.py
```

Abra [localhost na porta 5000](http://127.0.0.1:5000) e entre com a conta de demonstração. Na primeira execução o portal cria uma unidade, transportadoras fictícias, três fretes e um histórico sintético em `data_demo/`.

**Pra explorar**, abra uma oferta, confira a rota e compare as transportadoras sugeridas. Para testar o outro lado da negociação, configure a senha opcional das contas fictícias conforme o guia.

## 🧱 Onde está cada parte

| Pasta | Responsabilidade |
| --- | --- |
| [routes](routes/) | Rotas HTTP e controle dos fluxos de acesso e operação |
| [services](services/) | Ofertas, custos, recomendações e persistência |
| [analytics](analytics/) | Histórico, indicadores e parâmetros de análise |
| [templates](templates/) e [static](static/) | Telas, mapas, estilos e interações |
| [tests](tests/) | Cenários de teste das regras de negócio |

## 🧪 Testes

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Os arquivos Parquet, bancos e credenciais ficam no ambiente local. O [gerador da demo](services/demo_setup.py) recria o histórico sintético quando necessário. Para testar, mantenha os dados reais fora de `data_demo/`.
