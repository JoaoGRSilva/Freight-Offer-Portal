"""Cadastro mestre de transportadoras + apelidos (aliases) do histórico.

Uma transportadora (empresa) pode ter VÁRIOS códigos SAP (service_agent): filiais
ou cadastros duplicados. Por isso o código SAP aponta para a transportadora
(carrier_sap_codes) e a busca tenta primeiro o código, depois o nome (alias).

Ideia central: o histórico (parquet) e o cadastro falam nomes diferentes
("BRASPRESS TRANSPORTES URGENTES LTDA" x "Braspress"). Cada nome conhecido
vira um ALIAS normalizado apontando para UMA transportadora (carrier_id).
O motor de recomendação e o portal passam a usar sempre o carrier_id.

Tabelas ficam em users.db para que a FK users.carrier_id -> carriers.id funcione
(SQLite não cria FK entre arquivos .db diferentes).
"""
import re
import sqlite3
import unicodedata

from services.db import connect

# Sufixos jurídicos que não identificam a empresa. NÃO remova palavras como
# "TRANSPORTES"/"LOGISTICA": isso juntaria empresas diferentes.
_LEGAL_SUFFIX = re.compile(
    r"\b(LTDA|LTD|S\s?A|SA|ME|EPP|EIRELI|CIA|COMPANHIA|S\s?/\s?A)\b"
)


def normalize_name(name):
    """'Braspress Transp. Ltda.' -> 'BRASPRESS TRANSP'. Chave de comparação."""
    s = unicodedata.normalize("NFKD", str(name or ""))
    s = "".join(c for c in s if not unicodedata.combining(c)).upper()
    s = s.replace("&", " E ")
    s = re.sub(r"[^A-Z0-9/ ]+", " ", s)
    s = _LEGAL_SUFFIX.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()


def initialize_carriers():
    with connect("users") as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS carriers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                legal_name TEXT,
                cnpj TEXT UNIQUE,
                notification_email TEXT,
                active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS carrier_aliases (
                alias_norm TEXT PRIMARY KEY,
                alias_original TEXT NOT NULL,
                carrier_id INTEGER NOT NULL
                    REFERENCES carriers(id) ON DELETE CASCADE
            )""")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS carrier_sap_codes (
                sap_code TEXT PRIMARY KEY,
                carrier_id INTEGER NOT NULL
                    REFERENCES carriers(id) ON DELETE CASCADE
            )""")
        # initialize_users() precisa ter rodado antes (cria a tabela users).
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(users)")}
        if cols and "carrier_id" not in cols:
            conn.execute(
                "ALTER TABLE users ADD COLUMN carrier_id INTEGER REFERENCES carriers(id)")


def _add_alias(conn, carrier_id, alias):
    norm = normalize_name(alias)
    if not norm:
        raise ValueError("Apelido vazio.")
    row = conn.execute(
        "SELECT carrier_id FROM carrier_aliases WHERE alias_norm=?", (norm,)
    ).fetchone()
    if row and row["carrier_id"] != carrier_id:
        raise ValueError(f"'{alias}' já pertence a outra transportadora.")
    conn.execute(
        "INSERT OR IGNORE INTO carrier_aliases (alias_norm, alias_original, carrier_id) "
        "VALUES (?,?,?)", (norm, alias.strip(), carrier_id))


def _add_sap_code(conn, carrier_id, code):
    code = str(code or "").strip()
    if not code:
        return
    row = conn.execute(
        "SELECT carrier_id FROM carrier_sap_codes WHERE sap_code=?", (code,)
    ).fetchone()
    if row and row["carrier_id"] != carrier_id:
        raise ValueError(f"O código SAP {code} já pertence a outra transportadora.")
    conn.execute("INSERT OR IGNORE INTO carrier_sap_codes (sap_code, carrier_id) "
                 "VALUES (?,?)", (code, carrier_id))


def save_carrier(name, legal_name=None, cnpj=None, notification_email=None,
                 active=True, aliases=(), sap_codes=(), carrier_id=None):
    name = (name or "").strip()
    if not name:
        raise ValueError("Informe o nome da transportadora.")
    cnpj = re.sub(r"\D", "", cnpj or "") or None
    if cnpj and len(cnpj) != 14:
        raise ValueError("CNPJ deve ter 14 dígitos.")
    email = (notification_email or "").strip().lower() or None
    try:
        with connect("users") as conn:
            if carrier_id is None:
                carrier_id = conn.execute(
                    "INSERT INTO carriers (name, legal_name, cnpj, notification_email, active) "
                    "VALUES (?,?,?,?,?)",
                    (name, legal_name, cnpj, email, int(active))).lastrowid
            else:
                if not conn.execute("UPDATE carriers SET name=?, legal_name=?, cnpj=?, "
                                    "notification_email=?, active=? WHERE id=?",
                                    (name, legal_name, cnpj, email, int(active),
                                     carrier_id)).rowcount:
                    raise ValueError("Transportadora não encontrada.")
            # o próprio nome (e o nome jurídico) sempre valem como apelido
            for a in (name, legal_name, *aliases):
                if a and a.strip():
                    _add_alias(conn, carrier_id, a)
            for code in sap_codes:
                _add_sap_code(conn, carrier_id, code)
            return carrier_id
    except sqlite3.IntegrityError:
        raise ValueError("Já existe uma transportadora com este CNPJ.") from None


def add_alias(carrier_id, alias):
    with connect("users") as conn:
        _add_alias(conn, carrier_id, alias)


def add_sap_code(carrier_id, code):
    with connect("users") as conn:
        _add_sap_code(conn, carrier_id, code)


_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def set_notification_email(carrier_id, email):
    email = (email or "").strip().lower()
    if email and not _EMAIL_RE.match(email):
        raise ValueError(f"E-mail inválido: {email}")
    with connect("users") as conn:
        if not conn.execute("UPDATE carriers SET notification_email=? WHERE id=?",
                            (email or None, carrier_id)).rowcount:
            raise ValueError("Transportadora não encontrada.")


def list_carriers():
    with connect("users") as conn:
        rows = conn.execute("SELECT * FROM carriers ORDER BY name").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["aliases"] = [a[0] for a in conn.execute(
                "SELECT alias_original FROM carrier_aliases WHERE carrier_id=? "
                "ORDER BY alias_original", (r["id"],))]
            d["sap_codes"] = [a[0] for a in conn.execute(
                "SELECT sap_code FROM carrier_sap_codes WHERE carrier_id=? "
                "ORDER BY sap_code", (r["id"],))]
            out.append(d)
        return out


def get_carrier(carrier_id):
    return next((c for c in list_carriers() if c["id"] == carrier_id), None)


def resolve_carrier_id(name=None, sap_code=None):
    """Histórico/planilha -> carrier_id (ou None). Tenta código SAP, depois nome."""
    with connect("users") as conn:
        code = str(sap_code or "").strip()
        if code and code.lower() not in ("nan", "none", "<na>"):
            row = conn.execute("SELECT carrier_id FROM carrier_sap_codes "
                               "WHERE sap_code=?", (code,)).fetchone()
            if row:
                return row["carrier_id"]
        norm = normalize_name(name)
        if not norm:
            return None
        row = conn.execute("SELECT carrier_id FROM carrier_aliases "
                           "WHERE alias_norm=?", (norm,)).fetchone()
        return row["carrier_id"] if row else None


def unmatched(pairs):
    """pairs: iterável de (sap_code, nome) do histórico. Devolve os que ainda não
    têm transportadora: [(sap_code, nome)], para o admin vincular com um clique."""
    seen, out = set(), []
    for code, name in pairs:
        key = (str(code or "").strip(), normalize_name(name))
        if key == ("", "") or key in seen:
            continue
        seen.add(key)
        if resolve_carrier_id(name, code) is None:
            out.append((key[0], str(name or "").strip()))
    return sorted(out, key=lambda x: x[1])


def link_history_pair(carrier_id, sap_code, name):
    """Vincula um par (código, nome) do histórico a uma transportadora existente."""
    with connect("users") as conn:
        _add_sap_code(conn, carrier_id, sap_code)
        if normalize_name(name):
            _add_alias(conn, carrier_id, name)


def backfill_users_from_carrier_name():
    """Migração única: cria transportadoras a partir de users.carrier_name."""
    with connect("users") as conn:
        rows = conn.execute(
            "SELECT DISTINCT carrier_name FROM users "
            "WHERE role='carrier' AND carrier_id IS NULL AND carrier_name IS NOT NULL"
        ).fetchall()
    for r in rows:
        cid = resolve_carrier_id(r["carrier_name"]) or save_carrier(r["carrier_name"])
        with connect("users") as conn:
            conn.execute("UPDATE users SET carrier_id=? WHERE role='carrier' "
                         "AND carrier_id IS NULL AND carrier_name=?",
                         (cid, r["carrier_name"]))