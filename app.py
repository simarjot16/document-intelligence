"""Document Intelligence: extract fields from PDFs and show where each value came from."""

import hashlib

import streamlit as st

from docintel import samples
from docintel.extract import DEFAULT_MODEL, ExtractionError, extract
from docintel.fields import DOC_TYPES, custom_fields
from docintel.pdf import PdfError, highlight, read_pages
from docintel.report import compare, to_csv, to_table
from docintel.verify import NEEDS_REVIEW, NOT_REPORTED, SOURCE_FOUND, check_total, verify

MAX_FILES = 5
CUSTOM = "Custom fields"

st.set_page_config(page_title="Document Intelligence", page_icon="📄", layout="wide")
st.title("Document Intelligence")
st.write(
    "Pull key details out of PDFs, check each one against the page it came from, "
    "and compare documents side by side."
)


def run_samples(doc_type: str) -> dict:
    """Verify the saved sample extractions. The checks run live."""
    documents = {}
    for name, sample in samples.load().items():
        if sample["type"] == doc_type:
            data = samples.read(name)
            pages = read_pages(data)
            documents[name] = {
                "data": data,
                "results": verify(DOC_TYPES[doc_type], sample["fields"], pages),
            }
    return documents


def run_uploads(files, fields, api_key: str, model: str) -> dict:
    import openai

    client = openai.OpenAI(api_key=api_key, timeout=120)
    documents = {}
    for number, file in enumerate(files, start=1):
        data = file.getvalue()
        # Two uploads can share a name, so keep both.
        name = file.name if file.name not in documents else f"{number}. {file.name}"
        try:
            with st.spinner(f"Reading {file.name}"):
                pages = read_pages(data)
                raw = extract(client, pages, fields, model)
            documents[name] = {"data": data, "results": verify(fields, raw, pages)}
        except (PdfError, ExtractionError) as exc:
            st.error(f"{file.name}: {exc}")
        except openai.AuthenticationError:
            st.error("OpenAI rejected this API key. Check it and try again.")
            break
        except openai.RateLimitError:
            st.error("OpenAI's rate limit or your account's credit limit was reached.")
            break
        except openai.NotFoundError:
            st.error(f"The model '{model}' is not available to this API key.")
            break
        except openai.APIError as exc:
            st.error(f"{file.name}: OpenAI could not complete the request ({type(exc).__name__}).")
    return documents


def show_document(name: str, document: dict, key: str) -> None:
    results = document["results"]
    counts = {s: sum(r.status == s for r in results) for s in (SOURCE_FOUND, NEEDS_REVIEW, NOT_REPORTED)}
    for column, (status, count) in zip(st.columns(3), counts.items(), strict=True):
        column.metric(status, count)

    warning = check_total(results)
    if warning:
        st.warning(warning)
    for r in results:
        if r.status == NEEDS_REVIEW:
            st.warning(f"**{r.label}: {r.value}** needs review. {r.reason}")

    table = to_table(results)
    st.dataframe(table, hide_index=True)
    st.download_button("Download CSV", to_csv(table), f"{name}.csv", "text/csv", key=f"csv-{key}")

    located = {r.label: r for r in results if r.page}
    if located:
        choice = st.selectbox("Show the source for", list(located), key=f"source-{key}")
        source = located[choice]
        st.caption(f"Page {source.page}")
        st.image(highlight(document["data"], source.page, source.quote))


with st.sidebar:
    mode = st.radio("Documents", ["Try the samples", "Use my own PDFs"])
    if mode == "Try the samples":
        doc_type = st.selectbox("Document type", list(DOC_TYPES))
        st.caption("Fictional documents with example extractions prepared by hand. No API key is needed.")
    else:
        doc_type = st.selectbox("Document type", [*DOC_TYPES, CUSTOM])
        fields = DOC_TYPES.get(doc_type)
        if fields is None:
            fields = custom_fields(
                st.text_area("Fields to find, one per line", "Invoice number\nDue date\nAmount due")
            )
        api_key = st.text_input("OpenAI API key", type="password")
        model = st.text_input("Model", DEFAULT_MODEL)
        st.caption(
            "Your key stays in this session and is not saved. The text of your PDFs is sent to "
            "OpenAI, so do not upload anything you are not allowed to share."
        )

if mode == "Try the samples":
    documents = run_samples(doc_type)
else:
    files = st.file_uploader(f"Upload up to {MAX_FILES} PDFs", type="pdf", accept_multiple_files=True)
    if len(files) > MAX_FILES:
        st.warning(f"Only the first {MAX_FILES} files will be used.")
        files = files[:MAX_FILES]

    # Results belong to these exact files and settings. Any change clears them.
    settings = repr((fields, model, [hashlib.sha256(f.getvalue()).hexdigest() for f in files]))
    ready = bool(files and fields and api_key and model)
    if st.button("Extract", type="primary", disabled=not ready):
        st.session_state["run"] = (settings, run_uploads(files, fields, api_key, model))
    if not ready:
        st.info("Add at least one PDF and your OpenAI API key to begin.")
    saved_settings, saved = st.session_state.get("run", (None, {}))
    documents = saved if saved_settings == settings else {}

if documents:
    if len(documents) > 1:
        st.header("Comparison")
        comparison = compare({name: d["results"] for name, d in documents.items()})
        st.dataframe(comparison, hide_index=True)
        st.download_button("Download comparison", to_csv(comparison), "comparison.csv", "text/csv")
    st.header("Documents")
    for index, (tab, (name, document)) in enumerate(
        zip(st.tabs(list(documents)), documents.items(), strict=True)
    ):
        with tab:
            show_document(name, document, str(index))

with st.expander("What the checks mean"):
    st.markdown(
        f"- **{SOURCE_FOUND}:** the quoted passage is in the PDF and contains the value.\n"
        f"- **{NEEDS_REVIEW}:** the passage is missing, or does not contain the value.\n"
        f"- **{NOT_REPORTED}:** the model found no value in the document.\n\n"
        "The checks confirm that the text exists. They cannot confirm that it was understood "
        "correctly, so have a person review anything important."
    )
