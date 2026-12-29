import json
from types import SimpleNamespace

import pytest

from docintel import samples
from docintel.extract import ExtractionError, build_schema, extract
from docintel.fields import DOC_TYPES, Field, custom_fields
from docintel.pdf import PdfError, highlight, read_pages
from docintel.report import compare, to_csv, to_table
from docintel.verify import (
    NEEDS_REVIEW, NOT_REPORTED, SOURCE_FOUND, check_total, find_quote, parse_money, value_in_quote, verify,
)

FIELD = [Field("x", "X")]


def check(value, quote, text, page=1):
    return verify(FIELD, {"x": {"value": value, "quote": quote, "page": page}}, [text])[0]


def sample_results(name):
    sample = samples.load()[name]
    return verify(DOC_TYPES[sample["type"]], sample["fields"], read_pages(samples.read(name)))


def fake_client(content="{}", finish_reason="stop", refusal=None):
    calls = []

    def create(**kwargs):
        calls.append(kwargs)
        message = SimpleNamespace(content=content, refusal=refusal)
        return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason=finish_reason)])

    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)), calls=calls)


# --- Verification ---

def test_supported_value():
    assert check("GBP 500", "Total: GBP 500.00", "Total: GBP 500.00").status == SOURCE_FOUND


def test_invented_quote_is_flagged():
    assert check("95%", "accuracy of 95%", "accuracy was not measured").status == NEEDS_REVIEW


def test_real_quote_with_wrong_value_is_flagged():
    assert check("GBP 900", "Total: GBP 500", "Total: GBP 500").status == NEEDS_REVIEW


def test_missing_value():
    assert check(None, None, "anything").status == NOT_REPORTED


@pytest.mark.parametrize("value, quote", [
    ("USD 500", "Total: GBP 500"),
    ("10 weeks", "delivery in 10 days"),
    ("5%", "a fee of 5 pounds"),
    ("1.5", "a rate of 15"),
])
def test_wrong_unit_or_number(value, quote):
    assert not value_in_quote(value, quote)


def test_quote_must_match_whole_numbers():
    assert find_quote("12 days", ["notice of 112 days"]) is None
    assert find_quote("5% deposit", ["a 2.5% deposit"]) is None
    assert find_quote("limited to GBP 50", ["limited to GBP 50,000"]) is None


def test_quote_survives_line_breaks_and_dash_styles():
    assert find_quote("a 5-year warranty", ["carries a 5\u2013year\nwarranty."]) == 1


def test_wrong_page_number_is_corrected():
    assert find_quote("governing law", ["first page", "the governing law"], claimed=1) == 2
    assert find_quote("governing law", ["the governing law"], claimed=99) == 1


# --- Totals ---

@pytest.mark.parametrize("text, expected", [
    ("GBP 1,250.50", "1250.50"), ("£99", "99"), ("about 5 or 6", None), ("1.250,00 EUR", None),
])
def test_parse_money(text, expected):
    result = parse_money(text)
    assert (str(result[1]) if result else None) == expected


def test_total_check_finds_the_deliberate_error():
    assert check_total(sample_results("quote_alder.pdf")) is None
    assert "14,304.00" in check_total(sample_results("quote_cedar.pdf"))


# --- Samples ---

@pytest.mark.parametrize("name", list(samples.load()))
def test_samples(name):
    flagged = [r.key for r in sample_results(name) if r.status == NEEDS_REVIEW]
    # The study includes one invented confidence interval, to show it being caught.
    assert flagged == (["confidence_intervals"] if name == "screening_study.pdf" else [])


@pytest.mark.parametrize("name", list(samples.load()))
def test_every_located_source_can_be_highlighted(name):
    data = samples.read(name)
    plain = highlight(data, 1, "this text is not on the page").tobytes()
    for r in sample_results(name):
        if r.page == 1:
            assert highlight(data, 1, r.quote).tobytes() != plain, r.key


# --- Extraction ---

def test_extract_sends_strict_schema_and_page_markers():
    client = fake_client(json.dumps({"x": {"value": None, "quote": None, "page": None}}))
    assert extract(client, ["one", "two"], FIELD, "some-model")["x"]["value"] is None
    call = client.calls[0]
    assert call["model"] == "some-model"
    assert "[PAGE 2]\ntwo" in call["messages"][1]["content"]
    assert call["response_format"]["json_schema"]["strict"] is True


def test_schema_requires_every_field():
    schema = build_schema(DOC_TYPES["Contract"])
    assert schema["required"] == list(schema["properties"])


@pytest.mark.parametrize("client", [
    fake_client(refusal="no"), fake_client(finish_reason="length"), fake_client("not json"), fake_client(None),
])
def test_bad_model_answers_raise_clear_errors(client):
    with pytest.raises(ExtractionError):
        extract(client, ["text"], FIELD)


# --- Files, fields and export ---

def test_unreadable_pdf():
    with pytest.raises(PdfError):
        read_pages(b"not a pdf")


def test_scanned_pdf():
    import io

    from pypdf import PdfWriter
    writer, buffer = PdfWriter(), io.BytesIO()
    writer.add_blank_page(200, 200)
    writer.write(buffer)
    with pytest.raises(PdfError, match="scanned"):
        read_pages(buffer.getvalue())


def test_custom_fields_get_unique_keys():
    assert [f.key for f in custom_fields("Due date\n\nDue-date\n%")] == ["due_date", "due_date_2", "field"]


def test_comparison():
    table = compare({n: sample_results(n) for n in ("quote_alder.pdf", "quote_birch.pdf")})
    warranty = table[table["Field"] == "Warranty"].iloc[0]
    assert warranty["quote_birch.pdf"] == "Not reported"
    assert warranty["Same?"] == "Different"


def test_csv_blocks_formulas():
    result = check("=SUM(A1)", "=SUM(A1)", "=SUM(A1)")
    assert "'=SUM(A1)" in to_csv(to_table([result])).decode("utf-8-sig")
