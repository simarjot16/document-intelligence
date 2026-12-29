# Document Intelligence

Extract key details from PDFs, check each one against the page it came from, and compare documents side by side.

![The source of an extracted total, highlighted on the page](docs/highlight.png)

LLMs can return a figure that looks right but was never in the document. This app asks the model for a supporting quote with every value, then checks both against the PDF using ordinary code. Anything that fails is marked **Needs review**.

## What it does

- Extracts fields from quotations, contracts and research papers, or fields you type in
- Shows the page and highlighted passage behind each value
- Marks missing information as **Not reported** instead of guessing
- Warns when a quotation's subtotal and tax do not add up to its total
- Compares up to five documents and exports to CSV

## Try it

Use Python 3.12.

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

**Try the samples** needs no API key. Two samples contain deliberate problems for the app to catch:

- `quote_cedar.pdf` states the wrong total
- `screening_study.pdf` comes with an invented confidence interval

The sample documents are fictional, and their extractions were prepared by hand. The checks on them run live.

**Use my own PDFs** needs an OpenAI API key, which you enter in the sidebar. It stays in your session and is not saved. The text of your PDFs is sent to OpenAI.

## How it works

1. `docintel/pdf.py` reads the text of each page.
2. `docintel/extract.py` asks the model for a value, a word-for-word quote and a page number. A strict JSON schema fixes the format.
3. `docintel/verify.py` checks that the quote is in the PDF and that the value's numbers and words are in the quote. No LLM is used here.
4. `docintel/report.py` builds the tables and CSV files.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The tests use a stand-in for OpenAI, so they cost nothing to run.

## Limitations

- **Source found** means the text exists and contains the value. It does not prove the model understood it, so a person should review important results.
- **Not reported** means the model found nothing. It can miss things.
- Scanned PDFs are not supported, because there is no OCR.
- Text in complex tables or multi-column pages can be read in the wrong order, which may cause extra **Needs review** results.
- PDFs are limited to 40 pages and 10 MB.
