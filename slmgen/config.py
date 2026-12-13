"""Single source of truth for the fictional bank's policy parameters.

Everything here is invented. The policy documents in data/policies/ are rendered
from these values, and the data generators label examples with the same values,
so RAG context, training labels and evaluation always agree.
"""

# Version of the task specs (system prompts and rules). v0 = first baseline (git tag baseline-v0);
# v1 = rules made explicit in every prompt. Eval runs record it so results from different specs
# are never mixed up.
SPEC_VERSION = "v1"

BANK_NAME = "Northbridge Development Bank"
BANK_SHORT = "NDB"
BANK_BIC = "NDBKGB2L"
BASE_CCY = "EUR"

# Indicative EUR mid rates (units of currency per 1 EUR). Fictional, round-ish.
FX_MID = {
    "EUR": 1.0, "USD": 1.08, "GBP": 0.85, "CHF": 0.95, "JPY": 160.0,
    "PLN": 4.30, "TRY": 37.5, "UAH": 45.0, "KZT": 520.0, "EGP": 53.0,
    "GEL": 2.95, "RON": 4.97, "HUF": 395.0, "CZK": 25.2, "MAD": 10.8,
    "UZS": 13800.0, "AMD": 420.0, "AZN": 1.84, "MDL": 19.2, "RSD": 117.0,
    "TND": 3.38, "MNT": 3700.0, "JOD": 0.77,
}
MAJORS = ["USD", "GBP", "CHF", "JPY"]
REGIONAL = [c for c in FX_MID if c not in MAJORS + ["EUR"]]

# ---------------------------------------------------------------- Treasury limits
# Counterparty credit limits by internal rating grade (EUR).
CPTY_LIMITS_BY_RATING = {
    "1": 250_000_000, "2": 150_000_000, "3": 100_000_000, "4": 60_000_000,
    "5": 30_000_000, "6": 12_000_000, "7": 5_000_000,
}
# Country limits (EUR), fictional numbers keyed by ISO country code.
COUNTRY_LIMITS = {
    "PL": 900_000_000, "TR": 800_000_000, "UA": 400_000_000, "KZ": 350_000_000,
    "EG": 450_000_000, "GE": 150_000_000, "RO": 500_000_000, "HU": 300_000_000,
    "CZ": 250_000_000, "MA": 300_000_000, "UZ": 200_000_000, "AM": 100_000_000,
    "AZ": 120_000_000, "MD": 80_000_000, "RS": 220_000_000, "TN": 140_000_000,
    "MN": 90_000_000, "JO": 160_000_000,
}
# Net open FX position limit per currency (EUR equivalent).
FX_NOP_LIMITS = {**{c: 50_000_000 for c in MAJORS}, **{c: 15_000_000 for c in REGIONAL}}
# Daily settlement limit per counterparty (EUR), by rating grade.
SETTLEMENT_LIMITS_BY_RATING = {
    "1": 120_000_000, "2": 80_000_000, "3": 50_000_000, "4": 30_000_000,
    "5": 15_000_000, "6": 6_000_000, "7": 2_000_000,
}

# Utilisation thresholds (percent of limit) and the action each requires.
WARNING_PCT = 90.0
BREACH_PCT = 100.0
HARD_BREACH_PCT = 120.0
LIMIT_ACTIONS = {
    "none": "No action required.",
    "monitor": "Treasury Middle Office monitors daily and notes in the limit report.",
    "notify_head_of_treasury": "Notify the Head of Treasury the same business day; no new trades with the entity until approved.",
    "escalate_to_cro": "Escalate to the CRO within 2 hours; freeze new exposure and prepare a remediation plan.",
}
UTIL_TO_STATUS = [  # (min_pct, status, action)
    (HARD_BREACH_PCT, "hard_breach", "escalate_to_cro"),
    (BREACH_PCT, "breach", "notify_head_of_treasury"),
    (WARNING_PCT, "warning", "monitor"),
]

# ---------------------------------------------------------------- Operational risk
# Basel II level-1 event types.
EVENT_TYPES = {
    "internal_fraud": "Internal fraud",
    "external_fraud": "External fraud",
    "employment_practices": "Employment practices and workplace safety",
    "clients_products_business_practices": "Clients, products and business practices",
    "damage_physical_assets": "Damage to physical assets",
    "business_disruption_systems": "Business disruption and system failures",
    "execution_delivery_process": "Execution, delivery and process management",
}
BUSINESS_LINES = [
    "treasury", "corporate_banking", "financial_institutions", "trade_finance",
    "payments_operations", "equity", "it", "hr", "facilities",
]
# Severity by estimated gross loss (EUR): (min_loss, severity).
SEVERITY_BANDS = [(1_000_000, "critical"), (100_000, "high"), (10_000, "medium"), (0, "low")]
SEVERITY_ORDER = ["low", "medium", "high", "critical"]
# Escalation route for each severity.
ESCALATION = {
    "low": "line_manager",
    "medium": "head_of_operational_risk",
    "high": "cro",
    "critical": "executive_committee",
}
# Severity floors regardless of loss.
FLOOR_PERSONAL_DATA = "high"
FLOOR_SANCTIONS = "critical"
FLOOR_CLIENT_IMPACT = "medium"
REPORTING_HOURS = {"low": 120, "medium": 72, "high": 24, "critical": 4}
