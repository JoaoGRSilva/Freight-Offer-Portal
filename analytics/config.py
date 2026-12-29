"""Recommendation engine parameters. Tune them here, without touching the logic."""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables before any module reads the data paths.
load_dotenv()

# ============================================================
# ENVIRONMENT AND PATHS
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent

APP_ENV = (os.getenv("APP_ENV") or "development").strip().lower()
if APP_ENV not in {"development", "demo"}:
    raise RuntimeError(
        f"APP_ENV inválido: {APP_ENV}. Use 'development' ou 'demo'."
    )

IS_DEMO = APP_ENV == "demo"
DATA_DIR = BASE_DIR / ("data_demo" if IS_DEMO else "data")

DB_PATH = DATA_DIR
PARQUET_PATH = DATA_DIR / "processed" / "baseEA.parquet"

DATABASES = {
    "fretes": DB_PATH / "fretes.db",
    "users": DB_PATH / "users.db",
    "settings": DB_PATH / "settings.db",
}


# ============================================================
# HISTORY: SAMPLE AND PERIOD
# ============================================================

HISTORY_MONTHS = 12

# Minimum trips required for a carrier to be eligible
MIN_CARRIER_TRIPS = 3

# Minimum trips required in a geographic scope
# Reserved for scope-level validation
MIN_LEVEL_TRIPS = 3

# Geographic search: ZIP5 -> ZIP4 -> ZIP3 -> State
ZIP_LEVELS = (5, 4, 3)

# Enable state-level fallback
ENABLE_STATE_FALLBACK = True

# In-memory history cache: 15 minutes
HISTORY_TTL_SEC = 15 * 60


# ============================================================
# CONFIDENCE
# ============================================================

SLA_HIGH = 0.80
TRIPS_HIGH = 10

SLA_MEDIUM = 0.65

# Ranking weights (reserved for future cost-based ranking)
SLA_WEIGHT = 0.60
COST_WEIGHT = 0.40


# ============================================================
# SLA RANKING
# ============================================================

SLA_SMOOTHING = 10
HALF_LIFE_DAYS = 180
MISSING_WEIGHT_FACTOR = 0.5
TIE_THRESHOLD = 0.02

# ============================================================
# RANKING BEHAVIOR
# ============================================================

# Ranking currently prioritizes adjusted SLA and trip count
RANKING_METHOD = "sla"

# Cost is informational and does not affect carrier ranking
USE_COST_IN_RANKING = False

# Historical economic reference is available only for ZIP5
ECONOMIC_REFERENCE_ZIP_LEVEL = 5

# Maximum number of similar routes displayed
MAX_SIMILAR_ROUTES = 4


# ============================================================
# ECONOMIC REFERENCE
# ============================================================

WEIGHT_BAND_MIN = 0.6
WEIGHT_BAND_MAX = 1.6
MIN_REFERENCE_TRIPS = 3

# Trips with BRL/100 kg below this are treated as invalid values
# (e.g. a BRL 0.01 placeholder) and ignored in the reference.
MIN_BRL_PER_100KG = 10


# ============================================================
# ALERTS
# ============================================================

# Historical estimate / ANTT outside this band raises a warning.
RATIO_ALERT_MAX = 2.5
RATIO_ALERT_MIN = 0.4

# Freight weight / typical route weight outside this band raises a warning.
WEIGHT_RATIO_ALERT_MAX = 1.25
WEIGHT_RATIO_ALERT_MIN = 0.8

# A carrier with this share of the route's trips raises a warning.
CONCENTRATION_ALERT = 0.9


# ============================================================
# OUTPUT AND DATA COLUMNS
# ============================================================

MAX_ALTERNATIVES = 5
CARRIER_ALIASES = {}   # {"raw name": "canonical name"}

CARRIER_COL = "service_agent_description"
DEST_STATE_COL = "uf_destino"

# Manual choice: corporate carriers only
# CORP = Domestic Vendor - corporate (included) | INDV = individual (ignored)
GROUP_COL = "service_agent_group"
CORPORATE_GROUP = "CORP"

# ============================================================
# MANUAL CARRIER SELECTION
# ============================================================

# Show corporate carriers regardless of historical period
MANUAL_SELECTION_ALL_HISTORY = True

# Do not require a minimum number of trips for manual selection
MANUAL_SELECTION_MIN_TRIPS = 0

# Ignore individual carriers (INDV)
MANUAL_SELECTION_CORPORATE_ONLY = True


# ============================================================
# CATEGORIES
# ============================================================

DEFAULT_CATEGORY = "medio"
DEFAULT_PAVEMENT = "r"


# ============================================================
# PLANTS
# code -> (name, zip code, city, state)
# ============================================================

PLANTS = {
    "9001": ("Unidade Demonstrativa", "00000-000", "Cidade Exemplo", "SP"),
}
