"""Deterministic amount handling: the LLM's numbers are checked against the user's text."""
import re
from decimal import ROUND_HALF_UP, Decimal

from .schemas import ParsedEntry

DIGITS = str.maketrans("၀၁၂၃၄၅၆၇၈၉", "0123456789")
UNITS = {"ကုဋေ": 10_000_000, "သန်း": 1_000_000, "သိန်း": 100_000, "သောင်း": 10_000,
         "ထောင်": 1_000, "lakhs": 100_000, "lakh": 100_000, "million": 1_000_000, "k": 1_000}
_U = r"(?:ကုဋေ|သန်း|သိန်း|သောင်း|ထောင်|lakhs|lakh|million|k(?![a-z]))"
_N = r"\d+(?:,\d{3})*(?:\.\d+)?"
# "1.5 သိန်း", "150k", or Burmese unit-first "သိန်း ၅၀"
_TOKEN = re.compile(rf"(?P<n>{_N})\s*(?P<u>{_U})?|(?P<u2>ကုဋေ|သန်း|သိန်း|သောင်း|ထောင်)\s*(?P<n2>{_N})", re.I)
_CURRENCY = re.compile(r"\s*(ks\b|kyats?\b|mmk\b|ကျပ်)", re.I)


def normalize(text: str) -> str:
    return text.translate(DIGITS).replace("၊", ",")


def amounts_in(text: str) -> set[int]:
    """Money values literally present in the text (bare numbers under 100 are ignored)."""
    text = normalize(text)
    found: set[int] = set()
    run_total, run_end = 0, None          # "1 သိန်း 5 သောင်း" = 150,000
    for m in _TOKEN.finditer(text):
        unit = (m["u"] or m["u2"] or "").lower()
        value = Decimal((m["n"] or m["n2"]).replace(",", "")) * UNITS.get(unit, 1)
        v = int(value)
        if unit and run_end is not None and not text[run_end:m.start()].strip():
            found.discard(run_total)
            run_total += v
        else:
            run_total = v
        run_end = m.end() if unit else None
        if unit or v >= 100 or _CURRENCY.match(text, m.end()):
            found.add(run_total)
    return found


def resolve(entry: ParsedEntry, raw_text: str) -> tuple[int | None, bool]:
    """Return (amount, grounded). Multiplication happens here, never in the LLM."""
    present = amounts_in(raw_text)
    if entry.quantity is not None and entry.unit_price_mmk is not None:
        amount = int((Decimal(str(entry.quantity)) * entry.unit_price_mmk)
                     .quantize(Decimal(1), ROUND_HALF_UP))
        nums = {float(x.replace(",", "")) for x in re.findall(_N, normalize(raw_text))}
        return amount, entry.unit_price_mmk in present and entry.quantity in nums
    if entry.amount_mmk is None:
        return None, False
    return entry.amount_mmk, entry.amount_mmk in present
