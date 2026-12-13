"""Task 2: field extraction from payment instructions and FX deal confirmations."""
from __future__ import annotations

import random

from .. import common as K
from .. import config as C

TASK = "extraction"
EXPERT = "treasury"

SYSTEM_PROMPT = (
    "You are the Treasury operations extraction model of Northbridge Development Bank. "
    "Read the message and return ONLY a JSON object matching the extraction schema.\n"
    "Rules:\n"
    "- message_type is \"payment\" for a payment instruction and \"fx_deal\" for an FX deal.\n"
    "- Dates as YYYY-MM-DD; amounts as numbers with up to 2 decimals (\"5 mio\" = 5000000, "
    "\"1.234,50\" = 1234.5); IBANs without spaces; currencies as ISO 4217 codes.\n"
    "- Use null for any field that is not present, and for placeholders such as \"-\" or \"NONREF\".\n"
    "- charges: OUR, SHA or BEN (ISO 20022 codes DEBT = OUR, SHAR = SHA, CRED = BEN).\n"
    "- For FX deals, buy/sell are from Northbridge Development Bank's point of view; deal_type is spot or "
    "forward (outright forwards are forward)."
)


def _swift_amt(x: float) -> str:
    return f"{x:.2f}".replace(".", ",")


# ------------------------------------------------------------------ payments
def _payment_fields(rng: random.Random) -> dict:
    ccy = rng.choice(["EUR"] * 4 + ["USD"] * 3 + ["GBP", "CHF"] + C.REGIONAL[:8])
    lo, hi = (5_000, 5_000_000) if ccy in ("EUR", "USD", "GBP", "CHF") else (50_000, 200_000_000)
    amount = K.round_amount(rng, lo, hi)
    value_date = K.rand_date(rng)
    benef_is_person = rng.random() < 0.25
    benef_name = K.person(rng) if benef_is_person else rng.choice(K.CORPORATES)
    cpty = rng.choice(K.COUNTERPARTIES)
    return {
        "amount": amount,
        "currency": ccy,
        "value_date": value_date,
        "ordering_customer": rng.choice(K.CORPORATES + [C.BANK_NAME]),
        "beneficiary_name": benef_name,
        "beneficiary_iban": K.iban(rng),
        "beneficiary_bic": cpty[1] if rng.random() < 0.85 else None,
        "reference": (rng.choice(["INV", "PO", "LN", "DRAW", "FEE", "CTR"]) + "-" + K.ref(rng)[:6])
        if rng.random() < 0.85 else None,
        "charges": rng.choice(["OUR", "SHA", "SHA", "BEN"]) if rng.random() < 0.8 else None,
        "_bank_name": cpty[0],
        "_sender": K.person(rng),
    }


def _pay_mt103(rng, f):
    lines = [
        "{1:F01NDBKGB2LAXXX0000000000}{2:I103" + (f["beneficiary_bic"] or "XXXXXXXX") + "XXXXN}{4:",
        f":20:{K.ref(rng, 'NDB')}",
        ":23B:CRED",
        f":32A:{f['value_date'].strftime('%y%m%d')}{f['currency']}{_swift_amt(f['amount'])}",
        f":50K:/{K.account_number(rng)}\n{f['ordering_customer'].upper()}",
    ]
    if f["beneficiary_bic"]:
        lines.append(f":57A:{f['beneficiary_bic']}")
    lines.append(f":59:/{f['beneficiary_iban']}\n{f['beneficiary_name'].upper()}")
    if f["reference"]:
        lines.append(f":70:/RFB/{f['reference']}")
    if f["charges"]:
        lines.append(f":71A:{f['charges']}")
    lines.append("-}")
    return "\n".join(lines)


def _pay_email(rng, f):
    amt = K.fmt_amount(rng, f["amount"])
    d = K.fmt_date(rng, f["value_date"], rng.choice(["iso", "dmy_slash", "long", "mon_d", "dmy_dot"]))
    iban = K.iban_pretty(f["beneficiary_iban"]) if rng.random() < 0.6 else f["beneficiary_iban"]
    parts = [
        rng.choice(["Hi team,", "Dear Payments Operations,", "Hello,", "Good morning,"]),
        "",
        rng.choice([
            f"Please execute a payment of {f['currency']} {amt} on behalf of {f['ordering_customer']}, value date {d}.",
            f"On behalf of {f['ordering_customer']}, kindly pay {amt} {f['currency']} value {d}.",
            f"We instruct you to transfer {f['currency']} {amt} for value {d}. Ordering party: {f['ordering_customer']}.",
        ]),
        "",
        f"Beneficiary: {f['beneficiary_name']}",
        f"IBAN: {iban}",
    ]
    if f["beneficiary_bic"]:
        parts.append(f"{rng.choice(['BIC', 'SWIFT', 'Bank BIC'])}: {f['beneficiary_bic']} ({f['_bank_name']})")
    if f["reference"]:
        parts.append(f"{rng.choice(['Reference', 'Payment ref', 'Ref'])}: {f['reference']}")
    if f["charges"]:
        parts.append(f"Charges: {f['charges']}")
    parts += ["", rng.choice(["Thanks,", "Kind regards,", "Best,"]), f["_sender"]]
    return "\n".join(parts)


def _pay_chat(rng, f):
    amt = K.fmt_amount(rng, f["amount"], rng.choice(["mio", "comma", "short", "plain"]))
    d = K.fmt_date(rng, f["value_date"], rng.choice(["dmonyy", "iso", "dmy_slash"]))
    bits = [f"pls pay {amt} {f['currency']} val {d}",
            f"from {f['ordering_customer']}",
            f"to {f['beneficiary_name']} iban {f['beneficiary_iban']}"]
    if f["beneficiary_bic"]:
        bits.append(f"bic {f['beneficiary_bic']}")
    if f["reference"]:
        bits.append(f"ref {f['reference']}")
    if f["charges"]:
        bits.append(f"chgs {f['charges']}")
    sep = rng.choice([" / ", ", ", " | "])
    return K.typo(rng, sep.join(bits), 0.3)


def _pay_form(rng, f):
    """Held-out style: key-value form as exported from a payments portal."""
    amt = K.fmt_amount(rng, f["amount"], rng.choice(["euro", "space", "comma"]))
    rows = [
        ("Instruction type", "Outgoing customer transfer"),
        ("Debtor", f["ordering_customer"]),
        ("Instructed amount", f"{amt}"),
        ("Instructed currency", f["currency"]),
        ("Requested execution date", K.fmt_date(rng, f["value_date"], "dmy_dot")),
        ("Creditor", f["beneficiary_name"]),
        ("Creditor account", K.iban_pretty(f["beneficiary_iban"])),
        ("Creditor agent", f["beneficiary_bic"] or "-"),
        ("Remittance information", f["reference"] or "-"),
        ("Charge bearer", {"OUR": "DEBT", "SHA": "SHAR", "BEN": "CRED", None: "-"}[f["charges"]]),
    ]
    return "\n".join(f"{k}: {v}" for k, v in rows)


PAYMENT_STYLES = [("mt103", _pay_mt103, False), ("email", _pay_email, False),
                  ("chat", _pay_chat, False), ("portal_form", _pay_form, True)]


# ------------------------------------------------------------------ FX deals
def _fx_fields(rng: random.Random) -> dict:
    pair_kind = rng.random()
    if pair_kind < 0.6:
        base, quote = "EUR", rng.choice(C.REGIONAL + ["USD", "GBP", "CHF"])
    elif pair_kind < 0.85:
        base, quote = "USD", rng.choice(C.REGIONAL[:10] + ["JPY", "CHF"])
    else:
        base, quote = rng.choice([("GBP", "USD"), ("EUR", "USD"), ("EUR", "GBP")])
    mid = C.FX_MID[quote] / C.FX_MID[base]
    rate = round(mid * rng.uniform(0.985, 1.015), 4 if mid < 50 else 2)
    base_amt = float(rng.choice([1, 2, 3, 5, 7.5, 10, 15, 20, 25, 50]) * 1_000_000)
    quote_amt = round(base_amt * rate, 2)
    trade = K.rand_date(rng)
    deal_type = rng.choice(["spot"] * 3 + ["forward"] * 2)
    value = K.add_business_days(trade, 2) if deal_type == "spot" else K.add_business_days(
        trade, rng.choice([5, 10, 22, 44, 66, 130]))
    ndb_buys_base = rng.random() < 0.5
    cpty = rng.choice(K.COUNTERPARTIES)
    return {
        "deal_type": deal_type, "trade_date": trade, "value_date": value,
        "counterparty": cpty[0], "_bic": cpty[1],
        "base": base, "quote": quote, "rate": rate, "base_amt": base_amt, "quote_amt": quote_amt,
        "ndb_buys_base": ndb_buys_base,
        "buy_currency": base if ndb_buys_base else quote,
        "buy_amount": base_amt if ndb_buys_base else quote_amt,
        "sell_currency": quote if ndb_buys_base else base,
        "sell_amount": quote_amt if ndb_buys_base else base_amt,
        "deal_reference": ("FX" + K.ref(rng)[:7]) if rng.random() < 0.8 else None,
        "_trader": K.person(rng),
    }


def _fx_mt300(rng, f):
    a_buys = f["ndb_buys_base"]
    lines = [
        "{1:F01NDBKGB2LAXXX0000000000}{2:O300" + f["_bic"] + "XXXXN}{4:",
        f":15A:", f":20:{f['deal_reference'] or 'NONREF'}", ":22A:NEWT",
        f":82A:{C.BANK_BIC}", f":87A:{f['_bic']}",
        ":15B:", f":30T:{f['trade_date'].strftime('%Y%m%d')}", f":30V:{f['value_date'].strftime('%Y%m%d')}",
        f":36:{str(f['rate']).replace('.', ',')}",
        f":32B:{f['buy_currency']}{_swift_amt(f['buy_amount'])}",
        f":33B:{f['sell_currency']}{_swift_amt(f['sell_amount'])}",
        f":17T:{'B' if a_buys else 'S'}", "-}",
    ]
    return "\n".join(lines)


def _fx_chat(rng, f):
    amt = K.fmt_amount(rng, f["base_amt"], "mio")
    side = rng.choice(["we buy", "NDB buys", "u sell us"]) if f["ndb_buys_base"] else rng.choice(
        ["we sell", "NDB sells", "u buy from us"])
    td = K.fmt_date(rng, f["trade_date"], rng.choice(["dmonyy", "iso"]))
    vd = K.fmt_date(rng, f["value_date"], rng.choice(["dmonyy", "dmy_slash", "iso"]))
    tenor = "spot" if f["deal_type"] == "spot" else "fwd"
    s = (f"{f['_trader']} ({f['counterparty']}): {side} {amt} {f['base']}/{f['quote']} {tenor} "
         f"@ {f['rate']} trade {td} val {vd}")
    if f["deal_reference"]:
        s += f" ref {f['deal_reference']}"
    s += rng.choice([" - done, thx", " -- confirmed", ". agreed", ""])
    return K.typo(rng, s, 0.25)


def _fx_email(rng, f):
    ndb_side = "bought" if f["ndb_buys_base"] else "sold"
    vd = K.fmt_date(rng, f["value_date"], rng.choice(["long", "mon_d", "iso", "dmy_slash"]))
    td = K.fmt_date(rng, f["trade_date"], rng.choice(["long", "mon_d", "iso", "dmy_slash"]))
    lines = [
        f"Subject: Deal confirmation {f['deal_reference'] or ''}".rstrip(),
        "",
        f"We confirm the following {'spot' if f['deal_type'] == 'spot' else 'outright forward'} "
        f"FX transaction agreed on {td} between {C.BANK_NAME} and {f['counterparty']}:",
        "",
        f"{C.BANK_NAME} {ndb_side}: {f['base']} {K.fmt_amount(rng, f['base_amt'], 'comma')}",
        f"Against: {f['quote']} {K.fmt_amount(rng, f['quote_amt'], 'comma')}",
        f"Exchange rate: {f['rate']}",
        f"Value date: {vd}",
    ]
    if f["deal_reference"]:
        lines.append(f"Our reference: {f['deal_reference']}")
    lines += ["", "Please advise immediately of any discrepancy.", f"{f['counterparty']} Back Office"]
    return "\n".join(lines)


def _fx_blotter(rng, f):
    """Held-out style: one CSV row from a trade blotter with a header."""
    hdr = "TradeDate,ValueDate,Cpty,Product,Side,Ccy1,Amt1,Ccy2,Amt2,Rate,Ref"
    row = ",".join([
        f["trade_date"].strftime("%d-%b-%Y"), f["value_date"].strftime("%d-%b-%Y"),
        f'"{f["counterparty"]}"', "FXSPOT" if f["deal_type"] == "spot" else "FXFWD",
        "BUY" if f["ndb_buys_base"] else "SELL", f["base"], f"{f['base_amt']:.2f}",
        f["quote"], f"{f['quote_amt']:.2f}", f"{f['rate']}", f["deal_reference"] or "",
    ])
    return f"Blotter export (side is NDB's side of Ccy1)\n{hdr}\n{row}"


FX_STYLES = [("mt300", _fx_mt300, False), ("chat", _fx_chat, False),
             ("email", _fx_email, False), ("blotter_csv", _fx_blotter, True)]


def generate(rng: random.Random, split: str) -> dict:
    is_payment = rng.random() < 0.5
    styles = PAYMENT_STYLES if is_payment else FX_STYLES
    pool = [s for s in styles if split == "test" or not s[2]]
    if split == "test" and rng.random() < 0.7:  # test = mostly seen styles + some held-out
        pool = [s for s in styles if not s[2]]
    name, fn, holdout = rng.choice(pool)
    if is_payment:
        f = _payment_fields(rng)
        text = fn(rng, f)
        out = {
            "message_type": "payment",
            "amount": f["amount"], "currency": f["currency"],
            "value_date": f["value_date"].isoformat(),
            "ordering_customer": f["ordering_customer"],
            "beneficiary_name": f["beneficiary_name"],
            "beneficiary_iban": f["beneficiary_iban"],
            "beneficiary_bic": f["beneficiary_bic"],
            "reference": f["reference"], "charges": f["charges"],
        }
    else:
        f = _fx_fields(rng)
        text = fn(rng, f)
        out = {
            "message_type": "fx_deal", "deal_type": f["deal_type"],
            "trade_date": f["trade_date"].isoformat(), "value_date": f["value_date"].isoformat(),
            "counterparty": f["counterparty"],
            "buy_currency": f["buy_currency"], "buy_amount": f["buy_amount"],
            "sell_currency": f["sell_currency"], "sell_amount": f["sell_amount"],
            "rate": f["rate"], "deal_reference": f["deal_reference"],
        }
    return {"input": text, "output": out,
            "meta": {"style": f"{'payment' if is_payment else 'fx'}/{name}", "heldout_style": holdout}}
