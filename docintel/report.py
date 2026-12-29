"""Tables and CSV export."""

import pandas as pd

from .verify import NOT_REPORTED, Result, normalise


def to_table(results: list[Result]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "Field": r.label,
                "Value": r.value or "Not reported",
                "Check": r.status,
                "Page": str(r.page or ""),
                "Source passage": r.quote,
                "Why review": r.reason,
            }
            for r in results
        ]
    )


def compare(documents: dict[str, list[Result]]) -> pd.DataFrame:
    """One row per field, one column per document."""
    rows = []
    for group in zip(*documents.values(), strict=True):
        row = {"Field": group[0].label}
        for name, r in zip(documents, group, strict=True):
            if r.status == NOT_REPORTED:
                row[name] = "Not reported"
            else:
                row[name] = r.value + (" (needs review)" if r.reason else "")
        row["Same?"] = "Same" if len({normalise(r.value) for r in group}) == 1 else "Different"
        rows.append(row)
    return pd.DataFrame(rows)


def _safe_cell(value):
    """Stop spreadsheet apps from running text from a PDF as a formula."""
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def to_csv(table: pd.DataFrame) -> bytes:
    safe = table.map(_safe_cell).rename(columns=_safe_cell)
    # The BOM makes Excel show symbols such as £ correctly.
    return safe.to_csv(index=False).encode("utf-8-sig")
