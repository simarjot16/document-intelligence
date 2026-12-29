"""The fields each document type is searched for."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Field:
    key: str
    label: str
    hint: str = ""


DOC_TYPES: dict[str, list[Field]] = {
    "Quotation": [
        Field("supplier", "Supplier", "company issuing the quotation"),
        Field("quote_number", "Quote number"),
        Field("quote_date", "Quote date"),
        Field("valid_until", "Valid until", "expiry date or validity period"),
        Field("subtotal", "Subtotal", "amount before tax, including delivery, with currency"),
        Field("tax", "Tax", "tax amount with currency, not the percentage"),
        Field("total", "Total", "final amount payable, with currency"),
        Field("delivery_time", "Delivery time"),
        Field("payment_terms", "Payment terms"),
        Field("warranty", "Warranty"),
    ],
    "Contract": [
        Field("client", "Client", "party receiving the services"),
        Field("provider", "Provider", "party supplying the services"),
        Field("start_date", "Start date"),
        Field("term", "Term", "how long the agreement lasts"),
        Field("renewal", "Renewal", "what happens when the term ends"),
        Field("notice", "Termination notice"),
        Field("payment_terms", "Payment terms"),
        Field("liability_cap", "Liability cap"),
        Field("confidentiality", "Confidentiality period"),
        Field("governing_law", "Governing law"),
    ],
    "Research paper": [
        Field("design", "Study design"),
        Field("sample_size", "Sample size", "number of participants analysed"),
        Field("population", "Population"),
        Field("follow_up", "Follow-up or attrition"),
        Field("sensitivity", "Sensitivity"),
        Field("specificity", "Specificity"),
        Field("ppv", "Positive predictive value"),
        Field("npv", "Negative predictive value"),
        Field("confidence_intervals", "Confidence intervals"),
        Field("limitations", "Limitations", "only limitations the authors state"),
    ],
}

MAX_CUSTOM_FIELDS = 20


def custom_fields(text: str) -> list[Field]:
    """Turn a list typed by the user, one field per line, into Fields."""
    fields: list[Field] = []
    used: set[str] = set()
    for line in text.splitlines():
        label = line.strip()[:80]
        if not label:
            continue
        key = re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_") or "field"
        base, n = key, 2
        while key in used:
            key, n = f"{base}_{n}", n + 1
        used.add(key)
        fields.append(Field(key, label))
    return fields[:MAX_CUSTOM_FIELDS]
