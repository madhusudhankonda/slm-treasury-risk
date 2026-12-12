"""Shared fake entities, PII generators and formatting helpers.

All names, codes and identifiers are invented. Emails use the reserved
example.com/.org/.net domains and phone numbers use Ofcom's drama ranges,
so nothing here can point at a real person or account.
"""
from __future__ import annotations

import datetime as dt
import random
import string

from . import config as C

# ------------------------------------------------------------------ entities
COUNTERPARTIES = [
    # name, BIC (fictional), ISO country, rating grade
    ("Aurora Commercial Bank", "AURBPLPW", "PL", "3"),
    ("Vistula Cooperative Bank", "VSTCPLPK", "PL", "4"),
    ("Anatolia Capital Bank", "ANCBTRIS", "TR", "4"),
    ("Bosphorus Trade Bank", "BSTRTRIS", "TR", "5"),
    ("Dnipro Merchant Bank", "DNMBUAUK", "UA", "6"),
    ("Steppe Finance JSC", "STFNKZKA", "KZ", "5"),
    ("Nile Delta Bank", "NLDBEGCX", "EG", "5"),
    ("Kartli Harbour Bank", "KRHBGE22", "GE", "5"),
    ("Carpathia Savings Bank", "CRPSROBU", "RO", "4"),
    ("Danube Trust Bank", "DNTBHUHB", "HU", "3"),
    ("Moravia Credit Bank", "MRVCCZPP", "CZ", "3"),
    ("Atlas Maghreb Bank", "ATMGMAMC", "MA", "4"),
    ("Silk Road Finance Bank", "SLRFUZ22", "UZ", "6"),
    ("Ararat Development Bank", "ARDBAM22", "AM", "6"),
    ("Caspian Merchant Bank", "CSPMAZ22", "AZ", "5"),
    ("Codru Commercial Bank", "CDRCMD2X", "MD", "6"),
    ("Sava Regional Bank", "SVRBRSBG", "RS", "5"),
    ("Carthage Investment Bank", "CRTITNTT", "TN", "5"),
    ("Khangai Trade Bank", "KHTBMNUB", "MN", "7"),
    ("Petra Arab Commerce Bank", "PTACJOAM", "JO", "4"),
    ("Westmere Global Bank", "WSTGGB2L", "GB", "1"),
    ("Hudson Meridian Bank", "HDMBUS33", "US", "1"),
    ("Rhein Clearing Bank", "RHCLDEFF", "DE", "2"),
    ("Alpenland Bank", "ALPLCHZZ", "CH", "2"),
]
CPTY_BY_NAME = {c[0]: c for c in COUNTERPARTIES}

CORPORATES = [
    "Baltic Wind Energy Sp. z o.o.", "Anatolian Agro Holdings A.S.", "Kyiv Grain Logistics LLC",
    "Almaty Solar Park LLP", "Cairo Water Utilities SAE", "Batumi Port Services LLC",
    "Transylvania Rail Freight SRL", "Pannonia Medical Kft.", "Bohemia Glassworks a.s.",
    "Casablanca Green Mobility SA", "Tashkent Textile Group JSC", "Yerevan Smart Grid CJSC",
    "Sumgait Polymers LLC", "Chisinau Agri Coop", "Novi Sad Food Processing d.o.o.",
    "Sfax Olive Exporters SA", "Gobi Copper Logistics LLC", "Aqaba Renewables PSC",
]

FIRST_NAMES = [
    "Anna", "Mehmet", "Olena", "Aigerim", "Nour", "Giorgi", "Ioana", "Bence", "Tereza", "Youssef",
    "Dilnoza", "Armen", "Leyla", "Ion", "Milica", "Sami", "Bat-Erdene", "Rania", "James", "Priya",
    "Tomasz", "Elif", "Dmytro", "Nurlan", "Omar", "Nino", "Andrei", "Zsofia", "Petr", "Fatima",
]
LAST_NAMES = [
    "Kowalska", "Yilmaz", "Shevchenko", "Nurlanova", "Hassan", "Beridze", "Popescu", "Nagy",
    "Novakova", "El Amrani", "Karimova", "Petrosyan", "Aliyeva", "Rusu", "Jovanovic", "Ben Salah",
    "Ganbold", "Haddad", "Whitmore", "Raman", "Wisniewski", "Demir", "Bondarenko", "Abenov",
    "Farouk", "Kapanadze", "Ionescu", "Szabo", "Dvorak", "Mansour",
]
EMAIL_DOMAINS = ["example.com", "example.org", "example.net"]

DESKS = ["FX desk", "Money markets desk", "Treasury ALM", "Payments ops", "Trade ops", "Middle office"]


def person(rng: random.Random) -> str:
    return f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"


def email_for(rng: random.Random, name: str) -> str:
    first, *rest = name.lower().replace("-", "").split(" ")
    last = "".join(rest).replace(" ", "")
    return f"{first}.{last}@{rng.choice(EMAIL_DOMAINS)}"


def phone(rng: random.Random) -> str:
    # Ofcom reserved drama numbers: 07700 900000 to 900999.
    n = rng.randint(0, 999)
    return rng.choice([f"+44 7700 900{n:03d}", f"07700 900{n:03d}", f"+447700900{n:03d}"])


def _iban_check(country: str, bban: str) -> str:
    rearranged = bban + country + "00"
    digits = "".join(str(int(ch, 36)) for ch in rearranged)
    return f"{98 - int(digits) % 97:02d}"


def iban(rng: random.Random, country: str | None = None) -> str:
    """Structurally valid IBAN with random (fake) bank and account digits."""
    country = country or rng.choice(["GB", "DE", "PL", "RO", "TR", "GE", "HU", "CZ"])
    lengths = {"GB": 18, "DE": 18, "PL": 24, "RO": 20, "TR": 22, "GE": 18, "HU": 24, "CZ": 20}
    n = lengths.get(country, 20)
    if country in ("GB", "RO", "GE"):
        bban = "".join(rng.choice(string.ascii_uppercase) for _ in range(4)) + "".join(
            rng.choice(string.digits) for _ in range(n - 4))
    else:
        bban = "".join(rng.choice(string.digits) for _ in range(n))
    return f"{country}{_iban_check(country, bban)}{bban}"


def iban_pretty(code: str) -> str:
    return " ".join(code[i:i + 4] for i in range(0, len(code), 4))


def national_id(rng: random.Random) -> str:
    # Clearly synthetic: prefixed with "ID-".
    return "ID-" + "".join(rng.choice(string.digits) for _ in range(9))


def account_number(rng: random.Random) -> str:
    return "".join(rng.choice(string.digits) for _ in range(8))


def ref(rng: random.Random, prefix: str = "") -> str:
    body = "".join(rng.choice(string.ascii_uppercase + string.digits) for _ in range(8))
    return f"{prefix}{body}"


# ------------------------------------------------------------------ dates
BASE_DATE = dt.date(2026, 1, 5)


def rand_date(rng: random.Random, start: dt.date = BASE_DATE, days: int = 330) -> dt.date:
    d = start + dt.timedelta(days=rng.randint(0, days))
    while d.weekday() >= 5:
        d += dt.timedelta(days=1)
    return d


def add_business_days(d: dt.date, n: int) -> dt.date:
    while n > 0:
        d += dt.timedelta(days=1)
        if d.weekday() < 5:
            n -= 1
    return d


def fmt_date(rng: random.Random, d: dt.date, style: str | None = None) -> str:
    style = style or rng.choice(["iso", "dmy_slash", "dmy_dot", "dmonyy", "long", "mon_d", "yymmdd"])
    return {
        "iso": d.isoformat(),
        "dmy_slash": d.strftime("%d/%m/%Y"),
        "dmy_dot": d.strftime("%d.%m.%Y"),
        "dmonyy": d.strftime("%d%b%y").upper(),
        "long": f"{d.day} {d.strftime('%B %Y')}",
        "mon_d": f"{d.strftime('%b')} {d.day}, {d.year}",
        "yymmdd": d.strftime("%y%m%d"),
    }[style]


# ------------------------------------------------------------------ amounts
def round_amount(rng: random.Random, lo: float, hi: float) -> float:
    """Amounts that look like real tickets: mostly round, sometimes odd."""
    x = rng.uniform(lo, hi)
    mode = rng.random()
    if mode < 0.5:
        step = 10 ** max(0, len(str(int(x))) - 2)
        return float(round(x / step) * step)
    if mode < 0.8:
        return float(round(x, -3))
    return round(x, 2)


def fmt_amount(rng: random.Random, x: float, style: str | None = None) -> str:
    style = style or rng.choice(["comma", "comma", "plain", "euro", "space", "mio", "short"])
    if style == "mio" and x >= 1_000_000 and (x / 1_000_000) * 100 == int((x / 1_000_000) * 100):
        v = x / 1_000_000
        s = f"{v:g}"
        return rng.choice([f"{s} mio", f"{s} million", f"{s}m", f"{s} mln"])
    if style == "short" and x >= 1000 and x % 1000 == 0 and x < 1_000_000:
        return f"{x / 1000:g}k"
    if style in ("mio", "short"):
        style = "comma"
    if style == "comma":
        return f"{x:,.2f}"
    if style == "plain":
        return f"{x:.2f}"
    if style == "euro":  # 1.234.567,89
        return f"{x:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    if style == "space":
        return f"{x:,.2f}".replace(",", " ")
    return f"{x:,.2f}"


def eur(x: float) -> str:
    return f"EUR {x:,.0f}"


def to_eur(amount: float, ccy: str) -> float:
    return amount / C.FX_MID[ccy]


# ------------------------------------------------------------------ noise
def typo(rng: random.Random, text: str, p: float = 0.0) -> str:
    """Occasionally swap two adjacent letters in a word (not in codes/numbers)."""
    if p <= 0 or rng.random() > p:
        return text
    words = text.split(" ")
    idxs = [i for i, w in enumerate(words) if w.isalpha() and w.islower() and len(w) > 4]
    if not idxs:
        return text
    i = rng.choice(idxs)
    w = words[i]
    j = rng.randint(1, len(w) - 3)
    words[i] = w[:j] + w[j + 1] + w[j] + w[j + 2:]
    return " ".join(words)
