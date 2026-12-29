# Ambiente de demonstração

A Demo utiliza `data_demo/` e não reutiliza bancos, uploads ou histórico de `data/`.

## 1. Instalar dependências

No terminal do projeto, com a `.venv` ativada:

```powershell
python -m pip install waitress pyarrow
```

## 2. Configurar o `.env`

Não compartilhe o conteúdo deste arquivo. Gere uma chave exclusiva para a Demo:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Copie o resultado localmente para `DEMO_FLASK_SECRET_KEY`. Configure também um e-mail fictício e uma senha forte para o administrador da Demo:

```dotenv
APP_ENV=demo
DEMO_FLASK_SECRET_KEY=COLE_AQUI_A_CHAVE_GERADA
DEMO_ADMIN_EMAIL=admin@demo.invalid
DEMO_ADMIN_PASSWORD=DEFINA_UMA_SENHA_FORTE_COM_12_CARACTERES_OU_MAIS
DEMO_CARRIER_PASSWORD=
PRODUCAO=
```

`DEMO_CARRIER_PASSWORD` é opcional. Se preenchida com pelo menos 12 caracteres, cria contas de demonstração para as transportadoras fictícias. Todas usam a mesma senha configurada:

- `horizonte@demo.invalid`
- `logistica@demo.invalid`
- `vale@demo.invalid`

Não coloque credenciais reais nem reutilize `FLASK_SECRET_KEY` como chave da Demo.

## 3. Inicializar e testar localmente

A pasta `data_demo/` deve estar ausente ou vazia na primeira inicialização.
Se ela já contiver arquivos sem o marcador `.demo_environment`, a aplicação
interrompe a inicialização por segurança. Não copie bancos nem históricos de
`data/` para `data_demo/`.

Na primeira inicialização, a aplicação cria:
- `data_demo/fretes.db`, `users.db` e `settings.db`;
- uma planta demonstrativa;
- transportadoras e histórico sintéticos;
- três fretes demonstrativos;
- um usuário administrador definido no `.env`.

Inicie localmente:

```powershell
$env:APP_ENV="demo"
$env:PRODUCAO=""
python app.py
```

Acesse `http://127.0.0.1:5000` e entre com `DEMO_ADMIN_EMAIL` e `DEMO_ADMIN_PASSWORD`.

## 4. Preparar acesso externo

Instale o Cloudflare Tunnel (`cloudflared`) no computador. Feche o servidor iniciado no passo anterior e execute:

```powershell
$env:APP_ENV="demo"
$env:PRODUCAO="1"
python -m waitress --listen=127.0.0.1:8080 app:app
```

Em outro terminal:

```powershell
cloudflared tunnel --url http://localhost:8080
```

O Cloudflare exibirá um endereço HTTPS temporário. Compartilhe esse endereço somente com pessoas autorizadas. O computador precisa permanecer ligado e conectado à internet.

Para encerrar, feche o túnel e o Waitress. Não use `app.run(debug=True)` nem exponha diretamente a porta 5000.

## 5. Conferência de isolamento

Com `APP_ENV=demo`, todos os bancos e arquivos de histórico devem estar sob `data_demo/`. Não copie os arquivos de `data/` para essa pasta.

Para voltar ao desenvolvimento, altere `APP_ENV=development` no `.env` ou remova a variável do terminal. Os arquivos de desenvolvimento permanecem em `data/`.
