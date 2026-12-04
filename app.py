import os

from dotenv import load_dotenv

# O .env precisa ser carregado antes dos imports que leem analytics.config.
load_dotenv()

from analytics.config import IS_DEMO
from flask import Flask, request, redirect, url_for, jsonify, abort
from flask_login import LoginManager, current_user
from werkzeug.middleware.proxy_fix import ProxyFix

from routes.freight_offers import home_bp
from routes.dashboard import dashboard_bp
from routes.freight_board import fretes_bp
from routes.new_shipment import nova_carga_bp
from routes.my_freights import carrier_bp
from routes.auth import auth_bp, csrf_token, csrf_is_valid
from routes.admin import admin_bp

from services.freight_repository import inicializar_banco
from services.user_repository import initialize_users, get_user
from services.plant_repository import seed_plants_from_config
from services.access_control import require_freight_access
from services.cost_settings import initialize_cost_settings
from services.carrier_repository import initialize_carriers


# ============================================================
# STARTUP / DATABASES
# ============================================================

if IS_DEMO:
    from services.demo_setup import prepare_demo_directory
    prepare_demo_directory()

inicializar_banco()
initialize_users()
initialize_carriers()
initialize_cost_settings()

if IS_DEMO:
    from services.demo_setup import initialize_demo_environment
    initialize_demo_environment()
else:
    seed_plants_from_config()


# ============================================================
# FLASK
# ============================================================

app = Flask(__name__)

if IS_DEMO:
    secret_key = (os.getenv("DEMO_FLASK_SECRET_KEY") or "").strip()
    if len(secret_key) < 32:
        raise RuntimeError(
            "Configure DEMO_FLASK_SECRET_KEY com uma chave exclusiva "
            "de pelo menos 32 caracteres no .env."
        )
else:
    secret_key = (os.getenv("FLASK_SECRET_KEY") or "").strip()
    if not secret_key:
        raise RuntimeError("FLASK_SECRET_KEY não encontrada ou vazia no .env.")

app.secret_key = secret_key

app.config.update(
    MAX_CONTENT_LENGTH=200 * 1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_NAME=(
        "digital_freight_demo_session" if IS_DEMO
        else "digital_freight_session"
    ),
    SESSION_COOKIE_SECURE=os.getenv("PRODUCAO") == "1",
)

# O túnel HTTPS termina em localhost. ProxyFix interpreta os cabeçalhos
# encaminhados pelo único proxy local (Cloudflare Tunnel/ngrok).
if IS_DEMO or os.getenv("PRODUCAO") == "1":
    app.wsgi_app = ProxyFix(
        app.wsgi_app,
        x_for=1,
        x_proto=1,
        x_host=1,
    )

login_manager = LoginManager(app)
login_manager.login_view = "auth.login"


@login_manager.user_loader
def load_user(user_id):
    return get_user(user_id)


for bp in (
    auth_bp,
    home_bp,
    dashboard_bp,
    fretes_bp,
    nova_carga_bp,
    admin_bp,
    carrier_bp,
):
    app.register_blueprint(bp)


@app.context_processor
def inject_auth_context():
    return {"auth_csrf_token": csrf_token}


@app.before_request
def protect_routes():
    endpoint = request.endpoint

    if endpoint in ("static", "auth.login", None):
        return

    if not current_user.is_authenticated:
        if request.path.startswith("/api/") or request.method not in ("GET", "HEAD"):
            return jsonify(
                sucesso=False,
                mensagem="Autenticação necessária.",
            ), 401
        return redirect(url_for("auth.login"))

    # CSRF: toda requisição que altera dados precisa do token da sessão.
    if request.method not in ("GET", "HEAD", "OPTIONS") and not csrf_is_valid():
        msg = (
            "Sessão expirada ou requisição inválida. "
            "Recarregue a página e tente novamente."
        )
        if (
            request.path.startswith("/api/")
            or request.is_json
            or request.headers.get("X-Requested-With") == "XMLHttpRequest"
            or request.accept_mimetypes.best == "application/json"
        ):
            return jsonify(
                sucesso=False,
                ok=False,
                mensagem=msg,
                erro=msg,
            ), 400
        abort(400, description=msg)

    if endpoint == "auth.logout":
        return

    if current_user.role == "carrier":
        if endpoint == "home.home" and request.method in ("GET", "HEAD"):
            return
        if endpoint == "home.enviar_proposta" and request.method == "POST":
            return
        if request.blueprint == "carrier":
            return
        abort(403)

    if current_user.role != "internal" or request.blueprint == "carrier":
        abort(403)

    if request.blueprint in ("dashboard", "admin") and not current_user.is_admin:
        abort(403)

    if endpoint == "home.enviar_proposta":
        abort(403)

    if endpoint == "nova-carga.limpar" and not current_user.is_admin:
        abort(403)

    if "frete_id" in (request.view_args or {}):
        require_freight_access(request.view_args["frete_id"])


if __name__ == "__main__":
    # Apenas servidor local para desenvolvimento. Para demonstração externa,
    # executar com Waitress e publicar via túnel HTTPS.
    app.run(host="127.0.0.1", port=5000, debug=False)
