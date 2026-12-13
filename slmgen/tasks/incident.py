"""Task 1: operational risk incident classification (Basel II event types)."""
from __future__ import annotations

import random

from .. import common as K
from .. import config as C

TASK = "incident_classification"
EXPERT = "risk"

SYSTEM_PROMPT = (
    "You are the Operational Risk classification model of Northbridge Development Bank. "
    "Read the incident report and return ONLY a JSON object matching the incident schema.\n"
    "Rules (Operational Risk Incident Policy):\n"
    "- event_type: the Basel II level-1 event type; business_line: the area where it happened.\n"
    "- estimated_loss_eur: the loss in EUR; if it is given in another currency, use the EUR equivalent "
    "stated in the report. null if no loss amount is stated.\n"
    "- personal_data_involved: true if personal data, customer records or identification documents are "
    "exposed or at risk.\n"
    "- sanctions_related: true if the incident involves sanctions screening or a sanctioned party.\n"
    "- client_impact: true for every clients, products and business practices event, and for any incident "
    "that mentions a client or customer, or customer payments missing their cut-off.\n"
    "- near_miss: true only if the report explicitly says there was no financial loss.\n"
    f"- severity from the loss: below EUR 10,000 low; 10,000 to 99,999 medium; 100,000 to 999,999 high; "
    f"1,000,000 or more critical; no stated loss starts at low. Then apply floors: personal data at least "
    f"{C.FLOOR_PERSONAL_DATA}; sanctions {C.FLOOR_SANCTIONS}; client impact at least {C.FLOOR_CLIENT_IMPACT}.\n"
    "- escalate_to and report_within_hours follow the severity: "
    + "; ".join(f"{s} -> {C.ESCALATION[s]}, {C.REPORTING_HOURS[s]} hours" for s in C.SEVERITY_ORDER) + "."
)

# Each scenario: (event_type, business_lines, description templates, flags)
# Description templates use {placeholders} filled from slots.
SCENARIOS = [
    # internal fraud
    ("internal_fraud", ["treasury", "payments_operations"], [
        "A {role} on the {desk} was found to have booked {n} fictitious trades to hide a loss of {loss}.",
        "Reconciliation revealed that an employee in {desk} diverted {loss} from a suspense account to a personal account over {n} months.",
        "A {role} approved their own payment request of {loss}, bypassing the four-eyes control, to settle a personal debt.",
    ], {}),
    ("internal_fraud", ["corporate_banking", "trade_finance"], [
        "A relationship manager accepted a bribe to approve a facility for {corp} with falsified collateral. Exposure at risk is {loss}.",
        "An employee in trade operations issued {n} letters of credit without approval; potential loss {loss}.",
    ], {}),
    # external fraud
    ("external_fraud", ["payments_operations", "treasury"], [
        "We received a spoofed email impersonating {corp} asking to change beneficiary bank details. A payment of {loss} was sent to the fraudster before the call-back check.",
        "A cyber attacker used phished credentials to submit {n} SWIFT messages; {loss} was released before the transfers were stopped.",
        "An invoice from a fake supplier was paid for {loss}. The supplier name was one letter different from {corp}.",
    ], {}),
    ("external_fraud", ["corporate_banking", "trade_finance"], [
        "Forged warehouse receipts were presented by {corp} under a trade finance facility. Estimated loss {loss}.",
        "A borrower submitted counterfeit guarantees from a non-existent bank. Exposure of {loss} is now unsecured.",
    ], {}),
    # employment practices
    ("employment_practices", ["hr", "facilities"], [
        "An employee slipped on a wet floor in the {site} office and was injured; compensation claim expected at {loss}.",
        "A former staff member filed an unfair dismissal claim. Legal estimate of settlement is {loss}.",
        "{n} employees raised a joint grievance about discrimination in promotion decisions; provision estimated at {loss}.",
    ], {}),
    # clients, products and business practices
    ("clients_products_business_practices", ["corporate_banking", "financial_institutions"], [
        "A client complained that an FX hedging product was mis-sold; they claim {loss} in losses.",
        "Customer due diligence for {corp} was incomplete when the account was opened; a {n}-day remediation is needed. Expected cost {loss}.",
        "Confidential deal information about {corp} was shared with a third party without consent. Potential claim {loss}.",
    ], {}),
    ("clients_products_business_practices", ["payments_operations", "trade_finance"], [
        "A payment to an entity named on the sanctions list was released after the screening alert was cleared in error. Amount {loss}.",
    ], {"sanctions": True}),
    # damage to physical assets
    ("damage_physical_assets", ["facilities"], [
        "Flooding in the basement of the {site} office damaged the backup generator and archive room. Repair estimate {loss}.",
        "A fire in the {site} server room was contained but damaged {n} racks; replacement cost {loss}.",
        "Storm damage to the roof of the {site} branch; repair cost estimated at {loss}.",
    ], {}),
    # business disruption and system failures
    ("business_disruption_systems", ["it", "payments_operations", "treasury"], [
        "The payments gateway was unavailable for {n} hours after a failed software release; {m} payments missed their cut-off. Overdraft and penalty costs {loss}.",
        "The treasury management system crashed during end-of-day processing; FX positions were not updated for {n} hours. Estimated cost {loss}.",
        "A network outage at the {site} data centre stopped market data feeds for {n} minutes. Hedging was delayed; cost {loss}.",
        "A cloud provider incident made the SWIFT interface unavailable for {n} hours. No financial loss was identified.",
    ], {}),
    ("business_disruption_systems", ["it"], [
        "A ransomware infection encrypted {n} file servers. Customer personal data may have been exfiltrated. Recovery and notification cost estimated at {loss}.",
        "A misconfigured storage bucket exposed a file with {m} customer records including names and account numbers.",
    ], {"personal_data": True}),
    # execution, delivery and process management
    ("execution_delivery_process", ["treasury", "payments_operations"], [
        "A {role} keyed an FX deal with the wrong value date; unwinding the position cost {loss}.",
        "A payment of {amount} was sent twice due to a manual re-submission. Recovery of the duplicate is pending; interest cost {loss}.",
        "A fat-finger error booked a deposit of {amount} instead of a smaller amount; correcting it cost {loss} in funding.",
        "Settlement instructions for {cpty} were out of date, so {n} trades failed to settle. Claims and penalties total {loss}.",
        "A collateral call to {cpty} was not issued on time; resulting exposure cost {loss}.",
    ], {}),
    ("execution_delivery_process", ["trade_finance", "corporate_banking"], [
        "A loan drawdown for {corp} was disbursed before conditions precedent were satisfied. Potential loss {loss}.",
        "A regulatory report was submitted {n} days late due to a manual data error; a fine of {loss} is expected.",
        "A client's personal identification documents were emailed to the wrong recipient.",
    ], {}),
]
# The last template above involves personal data; flag it via keyword below.
PERSONAL_DATA_KEYWORDS = ("personal data", "customer records", "personal identification")

ROLES = ["junior dealer", "senior dealer", "payments officer", "back-office analyst", "treasury analyst"]
SITES = ["London", "Warsaw", "Istanbul", "Kyiv", "Almaty", "Cairo", "Tbilisi", "Bucharest"]

STYLES = ["form", "email", "log", "narrative"]
HELDOUT_STYLES = {"narrative"}


def _severity(loss, flags) -> str:
    sev = "low"
    if loss is not None:
        for lo, s in C.SEVERITY_BANDS:
            if loss >= lo:
                sev = s
                break
    floors = []
    if flags["personal_data_involved"]:
        floors.append(C.FLOOR_PERSONAL_DATA)
    if flags["sanctions_related"]:
        floors.append(C.FLOOR_SANCTIONS)
    if flags["client_impact"]:
        floors.append(C.FLOOR_CLIENT_IMPACT)
    for fl in floors:
        if C.SEVERITY_ORDER.index(fl) > C.SEVERITY_ORDER.index(sev):
            sev = fl
    return sev


def _loss(rng) -> float:
    band = rng.random()
    if band < 0.3:
        x = K.round_amount(rng, 500, 9_999)
    elif band < 0.6:
        x = K.round_amount(rng, 10_000, 99_999)
    elif band < 0.85:
        x = K.round_amount(rng, 100_000, 999_999)
    else:
        x = K.round_amount(rng, 1_000_000, 12_000_000)
    return float(round(x))


def generate(rng: random.Random, split: str) -> dict:
    ev, lines, templates, sflags = rng.choice(SCENARIOS)
    tpl = rng.choice(templates)
    bl = rng.choice(lines)
    has_loss = "{loss}" in tpl
    loss = _loss(rng) if has_loss else None
    loss_ccy = rng.choice(["EUR"] * 6 + ["USD", "GBP", "PLN", "TRY"])
    loss_local = round(loss * C.FX_MID[loss_ccy], 2) if loss is not None else None
    loss_txt = f"{loss_ccy} {K.fmt_amount(rng, loss_local, rng.choice(['comma', 'mio', 'short', 'comma']))}" \
        if loss is not None else ""
    if loss_ccy != "EUR" and loss is not None:
        loss_txt += f" (approx. EUR {loss:,.0f})"
    cpty = rng.choice(K.COUNTERPARTIES)[0]
    desc = tpl.format(
        role=rng.choice(ROLES), desk=rng.choice(K.DESKS), n=rng.randint(2, 14), m=rng.randint(20, 900),
        loss=loss_txt, corp=rng.choice(K.CORPORATES), site=rng.choice(SITES), cpty=cpty,
        amount=f"EUR {K.round_amount(rng, 1_000_000, 50_000_000):,.0f}",
    )
    personal = bool(sflags.get("personal_data")) or any(k in desc for k in PERSONAL_DATA_KEYWORDS)
    sanctions = bool(sflags.get("sanctions"))
    client_impact = ev in ("clients_products_business_practices",) or "customer" in desc or "client" in desc \
        or "missed their cut-off" in desc
    near_miss = loss is None and "No financial loss" in desc
    flags = {"personal_data_involved": personal, "sanctions_related": sanctions,
             "client_impact": client_impact, "near_miss": near_miss}
    sev = _severity(loss, flags)

    style_pool = [s for s in STYLES if split == "test" or s not in HELDOUT_STYLES]
    style = rng.choice(style_pool)
    reporter = K.person(rng)
    when = K.fmt_date(rng, K.rand_date(rng))
    inc_id = "INC-" + K.ref(rng)[:6]
    if style == "form":
        text = (f"Incident ID: {inc_id}\nDate identified: {when}\nReported by: {reporter}\n"
                f"Department: {bl.replace('_', ' ').title()}\nDescription: {desc}\n"
                f"Status: {rng.choice(['Open', 'Under investigation', 'Contained'])}")
    elif style == "email":
        text = (f"Subject: Incident report - {bl.replace('_', ' ')}\n\n"
                f"{rng.choice(['Hi OpRisk,', 'Dear Operational Risk team,', 'Hello,'])}\n\n"
                f"I'd like to log an incident identified on {when} in {bl.replace('_', ' ')}. {desc}\n\n"
                f"{rng.choice(['Regards,', 'Thanks,'])}\n{reporter}")
    elif style == "log":
        text = K.typo(rng, f"[{when}] {inc_id} {bl.upper()} :: {desc}", 0.3)
    else:  # narrative, held out
        text = (f"Following up on yesterday's call, {reporter} from {bl.replace('_', ' ')} explained what "
                f"happened: {desc[0].lower() + desc[1:]} The team is still assessing the root cause.")
    out = {
        "event_type": ev,
        "business_line": bl,
        "estimated_loss_eur": round(loss, 2) if loss is not None else None,
        **flags,
        "severity": sev,
        "escalate_to": C.ESCALATION[sev],
        "report_within_hours": C.REPORTING_HOURS[sev],
    }
    return {"input": text, "output": out, "meta": {"style": style, "heldout_style": style in HELDOUT_STYLES}}
