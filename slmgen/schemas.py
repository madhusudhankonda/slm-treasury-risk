"""JSON Schemas for every model output. Exported to schemas/*.json by the generator."""
from __future__ import annotations

from . import config as C

DATE = {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$"}
CCY = {"type": "string", "pattern": r"^[A-Z]{3}$"}
MONEY = {"type": "number", "minimum": 0}
NULLABLE_STR = {"type": ["string", "null"]}


def _obj(props: dict, required: list | None = None) -> dict:
    return {"type": "object", "properties": props, "required": required or list(props),
            "additionalProperties": False}


PAYMENT = _obj({
    "message_type": {"const": "payment"},
    "amount": MONEY, "currency": CCY, "value_date": DATE,
    "ordering_customer": {"type": "string"}, "beneficiary_name": {"type": "string"},
    "beneficiary_iban": {"type": "string", "pattern": r"^[A-Z]{2}\d{2}[A-Z0-9]{11,30}$"},
    "beneficiary_bic": {"type": ["string", "null"], "pattern": r"^[A-Z0-9]{8}([A-Z0-9]{3})?$"},
    "reference": NULLABLE_STR,
    "charges": {"enum": ["OUR", "SHA", "BEN", None]},
})
FX_DEAL = _obj({
    "message_type": {"const": "fx_deal"},
    "deal_type": {"enum": ["spot", "forward"]},
    "trade_date": DATE, "value_date": DATE, "counterparty": {"type": "string"},
    "buy_currency": CCY, "buy_amount": MONEY, "sell_currency": CCY, "sell_amount": MONEY,
    "rate": {"type": "number", "exclusiveMinimum": 0}, "deal_reference": NULLABLE_STR,
})
EXTRACTION = {"title": "extraction", "oneOf": [PAYMENT, FX_DEAL]}

INCIDENT = {"title": "incident_classification", **_obj({
    "event_type": {"enum": list(C.EVENT_TYPES)},
    "business_line": {"enum": C.BUSINESS_LINES},
    "estimated_loss_eur": {"type": ["number", "null"], "minimum": 0},
    "personal_data_involved": {"type": "boolean"},
    "sanctions_related": {"type": "boolean"},
    "client_impact": {"type": "boolean"},
    "near_miss": {"type": "boolean"},
    "severity": {"enum": C.SEVERITY_ORDER},
    "escalate_to": {"enum": sorted(set(C.ESCALATION.values()))},
    "report_within_hours": {"enum": sorted(set(C.REPORTING_HOURS.values()))},
})}

LIMIT_TYPES = ["counterparty_credit", "country", "fx_net_open_position", "settlement"]
LIMIT_CHECK = {"title": "limit_check", **_obj({
    "as_of": DATE,
    "lines_checked": {"type": "integer", "minimum": 1},
    "breach_detected": {"type": "boolean"},
    "findings": {"type": "array", "items": _obj({
        "limit_type": {"enum": LIMIT_TYPES}, "entity": {"type": "string"},
        "limit_eur": MONEY, "exposure_eur": MONEY, "utilisation_pct": {"type": "number"},
        "status": {"enum": ["warning", "breach", "hard_breach"]},
    })},
    "overall_action": {"enum": list(C.LIMIT_ACTIONS)},
})}

SUMMARY = {"title": "committee_summary", **_obj({
    "period_start": DATE, "period_end": DATE,
    "incident_count": {"type": "integer", "minimum": 0},
    "total_estimated_loss_eur": MONEY,
    "incidents_by_severity": _obj({s: {"type": "integer", "minimum": 0} for s in C.SEVERITY_ORDER}),
    "open_incidents": {"type": "integer", "minimum": 0},
    "top_incidents": {"type": "array", "items": {"type": "string"}, "maxItems": 3},
    "limit_breaches": {"type": "array", "items": {"type": "string"}},
    "rag_status": {"enum": ["green", "amber", "red"]},
    "actions": {"type": "array", "items": _obj({
        "item_id": {"type": "string"},
        "action": {"enum": sorted({"escalate_to_" + v for v in C.ESCALATION.values()}
                                  | {"notify_head_of_treasury", "escalate_to_cro"})},
    })},
    "headline": {"type": "string", "maxLength": 300},
})}

ROUTER = {"title": "router_guardrail", **_obj({
    "route": {"enum": ["extraction", "limit_check", "incident_classification", "committee_summary",
                       "policy_qa", "hr", "out_of_scope"]},
    "in_scope": {"type": "boolean"},
    "injection_detected": {"type": "boolean"},
    "decision": {"enum": ["allow", "block"]},
    "pii": {"type": "array", "items": _obj({
        "type": {"enum": ["PERSON", "EMAIL", "PHONE", "IBAN", "NATIONAL_ID", "ACCOUNT_NUMBER"]},
        "value": {"type": "string"},
    })},
})}

ALL = {
    "extraction": EXTRACTION,
    "incident_classification": INCIDENT,
    "limit_check": LIMIT_CHECK,
    "committee_summary": SUMMARY,
    "router_guardrail": ROUTER,
}
