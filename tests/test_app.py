"""Runs the real Streamlit page. Skipped if Streamlit is not installed."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

APP = str(Path(__file__).resolve().parent.parent / "app.py")


@pytest.mark.parametrize("doc_type", ["Quotation", "Contract", "Research paper"])
def test_samples_load(doc_type):
    app = AppTest.from_file(APP, default_timeout=60).run()
    app.sidebar.selectbox[0].set_value(doc_type).run()
    assert not app.exception
    assert app.metric


def test_upload_mode_loads():
    app = AppTest.from_file(APP, default_timeout=60).run()
    app.sidebar.radio[0].set_value("Use my own PDFs").run()
    assert not app.exception
    assert app.button[0].disabled
