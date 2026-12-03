import sqlite3
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import current_user
from routes.auth import validate_csrf
from services.user_repository import list_users, save_user
from services import plant_repository as plants_repo
from services.cost_settings import (
    get_cost_parameters,
    update_cost_parameters,
)

import os, re
import pandas as pd
from analytics import config as C
from services import carrier_repository as carriers_repo

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

@admin_bp.before_request
def protect():
    if not current_user.is_authenticated or not current_user.is_admin:
        abort(403)

@admin_bp.route("/")
def index():
    return render_template("admin/index.html")

@admin_bp.route('/users', methods=['GET','POST'])
def users():
    if request.method == 'POST':
        validate_csrf()
        try:
            uid = int(request.form['user_id']) if request.form.get('user_id') else None
            if uid == current_user.id and (request.form.get('profile') != 'admin' or not request.form.get('active')):
                raise ValueError('Você não pode remover seu próprio acesso administrativo.')
            save_user(request.form.get('name',''), request.form.get('email',''), request.form.get('password',''), request.form.get('profile',''), request.form.get('carrier',''), request.form.getlist('plants'), bool(request.form.get('active')), uid)
            flash('Usuário salvo.')
        except (ValueError, sqlite3.IntegrityError) as exc:
            flash('Não foi possível salvar: ' + ('E-mail já cadastrado.' if isinstance(exc, sqlite3.IntegrityError) else str(exc)))
        return redirect(url_for('admin.users'))
    users = list_users()
    selected = next((u for u in users if str(u.id)==request.args.get('edit')), None)
    return render_template('admin/users.html', users=users, selected=selected, plants=plants_repo.list_plants())


# ==========================================
# PLANTAS
# ==========================================
def _plants_page(**extra):
    plants = plants_repo.list_plants()
    summary = {
        'total': len(plants),
        'validated': sum(1 for p in plants if p['validation_status'] == plants_repo.STATUS_VALIDATED),
        'pending': sum(1 for p in plants if p['validation_status'] != plants_repo.STATUS_VALIDATED),
        'inactive': sum(1 for p in plants if not p['active']),
    }
    return render_template('admin/plants.html', plants=plants, summary=summary,
                           ufs=plants_repo.UFS, statuses=plants_repo.VALID_STATUSES, **extra)


@admin_bp.route('/plants', methods=['GET', 'POST'])
def plants():
    if request.method == 'POST':
        validate_csrf()
        editing = request.form.get('editing') == '1'
        form = request.form
        try:
            plants_repo.save_plant(
                form.get('code', ''), form.get('name', ''), form.get('zip_code', ''),
                form.get('city', ''), form.get('state', ''),
                active=bool(form.get('active')),
                validation_status=form.get('validation_status', ''),
                notes=form.get('notes', ''),
                allow_update=editing,
            )
        except ValueError as exc:
            # Reabre o formulário com o que foi digitado, em vez de perder os dados.
            return _plants_page(selected=dict(form), editing=editing, error=str(exc)), 400
        flash('Planta salva.')
        return redirect(url_for('admin.plants'))

    selected, editing = None, False
    if request.args.get('edit'):
        selected = plants_repo.get_plant(request.args['edit'])
        editing = selected is not None
        if not editing:
            abort(404)
    elif request.args.get('new') == '1':
        selected = {'active': 1, 'validation_status': plants_repo.STATUS_PENDING}
    return _plants_page(selected=selected, editing=editing, error=None)


@admin_bp.route('/plants/<code>/toggle', methods=['POST'])
def toggle_plant(code):
    validate_csrf()
    active = request.form.get('active') == '1'
    if plants_repo.toggle_plant(code, active):
        flash('Planta ativada.' if active else 'Planta inativada.')
    else:
        flash('Planta não encontrada.')
    return redirect(url_for('admin.plants'))



# ==========================================
# PLANTAS
# ==========================================

def _costs_context(params, form=None):
    """Organiza os parâmetros para exibição na tela."""

    antt_rows = [
        {
            "eixos": eixos,
            "ccd": form.get(f"antt_{eixos}_ccd", dados["ccd"]) if form else dados["ccd"],
            "cc": form.get(f"antt_{eixos}_cc", dados["cc"]) if form else dados["cc"],
        }
        for eixos, dados in sorted(params["antt"].items())
    ]

    fuel_rows = [
        {
            "uf": uf,
            "price": form.get(f"fuel_{uf}", price) if form else price,
        }
        for uf, price in sorted(params["fuel_prices"].items())
    ]

    consumption_rows = [
        {
            "index": index,
            "categoria": categoria,
            "eixos": eixos,
            "pavimento": pavimento,
            "consumption": (
                form.get(f"consumption_{index}", value)
                if form else value
            ),
        }
        for index, ((categoria, eixos, pavimento), value)
        in enumerate(sorted(params["consumption"].items()))
    ]

    diesel_share_percent = (
        form.get(
            "diesel_share_percent",
            params["market_diesel_share"] * 100,
        )
        if form else params["market_diesel_share"] * 100
    )

    return {
        "antt_rows": antt_rows,
        "fuel_rows": fuel_rows,
        "consumption_rows": consumption_rows,
        "diesel_share_percent": diesel_share_percent
    }


import logging

log = logging.getLogger(__name__)

@admin_bp.route("/costs", methods=["GET", "POST"])
def costs():
    params = get_cost_parameters()
    error = None

    if request.method == "POST":
        validate_csrf()

        try:
            antt_data = {
                eixos: {
                    "ccd": request.form.get(f"antt_{eixos}_ccd"),
                    "cc": request.form.get(f"antt_{eixos}_cc"),
                }
                for eixos in params["antt"]
            }

            fuel_prices = {
                uf: request.form.get(f"fuel_{uf}")
                for uf in params["fuel_prices"]
            }

            consumption_data = {
                key: request.form.get(f"consumption_{index}")
                for index, key in enumerate(sorted(params["consumption"]))
            }

            diesel_share_percent = request.form.get(
                "diesel_share_percent"
            )

            update_cost_parameters(
                antt_data=antt_data,
                fuel_prices=fuel_prices,
                consumption_data=consumption_data,
                diesel_share_percent=diesel_share_percent,
            )

            flash("Parâmetros de custos atualizados com sucesso.")
            return redirect(url_for("admin.costs"))

        except ValueError as exc:
            error = str(exc)

        except Exception:
            log.exception("Erro ao atualizar parâmetros de custos.")
            error = "Não foi possível salvar os parâmetros de custos."

    return render_template(
        "admin/costs.html",
        **_costs_context(params, request.form if request.method == "POST" else None),
        error=error,
    )




_pairs_cache = {"mtime": None, "pairs": []}


def _history_pairs():
    """Pares únicos (código SAP, nome) do histórico. Cacheia pelo mtime do parquet."""
    path = str(C.PARQUET_PATH)
    if not os.path.exists(path):
        return []
    mtime = os.path.getmtime(path)
    if _pairs_cache["mtime"] != mtime:
        df = pd.read_parquet(path, columns=["service_agent", "service_agent_description"])
        df = df.dropna(subset=["service_agent_description"]).drop_duplicates()
        _pairs_cache["pairs"] = [
            (str(c).strip() if pd.notna(c) else "", str(n).strip())
            for c, n in zip(df["service_agent"], df["service_agent_description"])
        ]
        _pairs_cache["mtime"] = mtime
    return _pairs_cache["pairs"]


def _split_lines(text):
    return [p.strip() for p in re.split(r"[\n,;]+", text or "") if p.strip()]


@admin_bp.route('/carriers', methods=['GET', 'POST'])
def carriers():
    if request.method == 'POST':
        validate_csrf()
        try:
            cid = request.form.get('carrier_id')
            carriers_repo.save_carrier(
                request.form.get('name'),
                request.form.get('legal_name'),
                request.form.get('cnpj'),
                request.form.get('notification_email'),
                active=bool(request.form.get('active')),
                aliases=_split_lines(request.form.get('aliases')),
                sap_codes=_split_lines(request.form.get('sap_codes')),
                carrier_id=int(cid) if cid else None,
            )
            flash('Transportadora salva.')
        except ValueError as exc:
            flash('Não foi possível salvar: ' + str(exc))
        return redirect(url_for('admin.carriers'))

    all_carriers = carriers_repo.list_carriers()
    selected = None
    if request.args.get('edit', '').isdigit():
        selected = next((c for c in all_carriers if c['id'] == int(request.args['edit'])), None)
        if selected is None:
            abort(404)
    return render_template(
        'admin/carriers.html',
        carriers=all_carriers,
        selected=selected,
        unmatched=carriers_repo.unmatched(_history_pairs()),
    )


@admin_bp.route('/carriers/link', methods=['POST'])
def carrier_link():
    validate_csrf()
    try:
        carriers_repo.link_history_pair(
            int(request.form['carrier_id']),
            request.form.get('sap_code', ''),
            request.form.get('name', ''),
        )
        flash('Vinculado.')
    except (ValueError, KeyError) as exc:
        flash('Não foi possível vincular: ' + str(exc))
    return redirect(url_for('admin.carriers'))