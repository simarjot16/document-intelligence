"""Check extracted values against the document, without using an LLM.

A value counts as "Source found" only if:
  1. the quoted passage really appears in the PDF, and
  2. the value's numbers and words appear in that passage.
"""

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from .fields import Field

SOURCE_FOUND = "Source found"
NEEDS_REVIEW = "Needs review"
NOT_REPORTED = "Not reported"

MIN_WORD_MATCH = 0.7
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
CHARACTER_MAP = str.maketrans({
    "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
    "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-", "\u2212": "-",
    "\u00a0": " ", "\u00ad": None,
})
# Characters that PDFs and models often write differently.
VARIANTS = {"'": "['\u2018\u2019]", '"': '["\u201c\u201d]', "-": "[-\u2010-\u2014\u2212]"}


@dataclass
class Result:
    key: str
    label: str
    value: str
    status: str
    page: int | None = None
    quote: str = ""
    reason: str = ""


def normalise(text: str) -> str:
    return " ".join(text.translate(CHARACTER_MAP).split()).casefold()


def quote_pattern(quote: str) -> str:
    """Build a pattern that finds a quote despite line breaks and dash styles."""
    words = " ".join(quote.translate(CHARACTER_MAP).split()).split(" ")
    body = r"\s+".join(
        "".join(VARIANTS.get(ch, re.escape(ch)) for ch in word) for word in words
    )
    # Stop "12 days" from matching inside "112 days", or "5%" inside "2.5%".
    return rf"(?<!\w)(?<!\d[.,]){body}(?!\w)(?![.,]\d)"


def find_quote(quote: str, pages: list[str], claimed: int | None = None) -> int | None:
    """Return the page number containing the quote, trying the claimed page first."""
    if len(re.sub(r"\W", "", quote)) < 4:
        return None  # too short to be evidence
    pattern = re.compile(quote_pattern(quote), re.IGNORECASE)
    order = list(range(1, len(pages) + 1))
    if claimed in order:
        order.remove(claimed)
        order.insert(0, claimed)
    return next((n for n in order if pattern.search(pages[n - 1])), None)


def _number(text: str) -> str:
    try:
        return str(Decimal(text.replace(",", "")).normalize())
    except InvalidOperation:
        return text


def _tokens(text: str) -> tuple[set[str], set[str]]:
    text = normalise(text)
    numbers = {_number(n) for n in NUMBER.findall(text)}
    # Symbols such as % and £ matter, so they are treated as words.
    words = set(re.findall(r"[^\W\d_]+|[%$€£₹¥]", text))
    return numbers, words


def value_in_quote(value: str, quote: str) -> bool:
    numbers, words = _tokens(value)
    quote_numbers, quote_words = _tokens(quote)
    if not numbers and not words:
        return False
    if not numbers <= quote_numbers:
        return False
    # Short values must match exactly. Longer wording may differ a little.
    needed = 1.0 if numbers else MIN_WORD_MATCH
    return not words or len(words & quote_words) / len(words) >= needed


def verify(fields: list[Field], raw: dict, pages: list[str]) -> list[Result]:
    results = []
    for field in fields:
        item = raw.get(field.key) or {}
        value = (item.get("value") or "").strip()
        quote = (item.get("quote") or "").strip()
        if not value:
            results.append(Result(field.key, field.label, "", NOT_REPORTED))
            continue

        page = find_quote(quote, pages, item.get("page"))
        if not quote:
            status, reason = NEEDS_REVIEW, "No source passage was given."
        elif page is None:
            status, reason = NEEDS_REVIEW, "The quoted passage is not in the document."
        elif not value_in_quote(value, quote):
            status, reason = NEEDS_REVIEW, "The passage exists but does not contain this value."
        else:
            status, reason = SOURCE_FOUND, ""
        results.append(Result(field.key, field.label, value, status, page, quote, reason))
    return results


def parse_money(text: str) -> tuple[str, Decimal] | None:
    """Read amounts such as 'GBP 1,250.00' or '£1,250.00'. Returns None if unsure."""
    amounts = re.findall(r"\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?", text)
    if len(amounts) != 1:
        return None
    currency = re.sub(r"[\d.,\s]", "", text).upper()
    if not re.fullmatch(r"[A-Z]{3}|[$€£₹¥]", currency):
        return None
    return currency, Decimal(amounts[0].replace(",", ""))


def check_total(results: list[Result]) -> str | None:
    """Return a warning if subtotal plus tax does not equal the stated total."""
    money = {r.key: parse_money(r.value) for r in results if r.key in ("subtotal", "tax", "total")}
    if len(money) < 3 or None in money.values() or len({m[0] for m in money.values()}) != 1:
        return None
    currency = money["total"][0]
    expected = money["subtotal"][1] + money["tax"][1]
    stated = money["total"][1]
    if abs(expected - stated) <= Decimal("0.01"):
        return None
    return (
        f"The stated total is {currency} {stated:,.2f}, but subtotal plus tax is "
        f"{currency} {expected:,.2f} (difference: {abs(expected - stated):,.2f})."
    )
