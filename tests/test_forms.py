"""Test form-related functionality. Separate file to keep overview."""

from io import BytesIO
from pathlib import Path

import pytest

from pypdf import PdfReader, PdfWriter
from tests import get_data_from_url

PROJECT_ROOT = Path(__file__).parent.parent
RESOURCE_ROOT = PROJECT_ROOT / "resources"


@pytest.mark.enable_socket
def test_form_button__v_value_should_be_name_object():
    url = "https://github.com/user-attachments/files/18736500/blank-form.pdf"
    name = "issue3115.pdf"
    reader = PdfReader(BytesIO(get_data_from_url(url, name=name)))
    writer = PdfWriter(clone_from=reader)
    writer.update_page_form_field_values(
        writer.pages[0],
        {"Other": "/On"},
        auto_regenerate=False,
    )
    stream = BytesIO()
    writer.write(stream)

    # Wrong: `/V (/On)`.
    assert b"\n/V /On\n" in stream.getvalue()


def test_form_fill_without_acroform_dr():
    """Test that form filling works when AcroForm lacks /DR (Default Resources).

    This tests the fix for AttributeError: 'dict' object has no attribute 'get_object'
    that occurred when the AcroForm dictionary didn't have a /DR entry and the code
    tried to call .get_object() on the default empty dict {}.
    """
    # Use an existing form PDF
    reader = PdfReader(RESOURCE_ROOT / "form.pdf")
    writer = PdfWriter(clone_from=reader)

    # Remove the /DR entry from AcroForm if it exists to simulate the bug condition
    if "/AcroForm" in writer._root_object:
        acro_form = writer._root_object["/AcroForm"]
        if "/DR" in acro_form:
            del acro_form["/DR"]

    # This should not raise AttributeError: 'dict' object has no attribute 'get_object'
    # The bug occurred when trying to fill a form field with a font not in CORE_FONT_METRICS
    # and the AcroForm lacked a /DR entry
    writer.update_page_form_field_values(
        writer.pages[0],
        {"foo": "test value"},
        auto_regenerate=False,
    )

    # Verify the output can be written successfully
    stream = BytesIO()
    writer.write(stream)

    # Verify the form was filled
    result_reader = PdfReader(stream)
    fields = result_reader.get_fields()
    assert "foo" in fields
    assert fields["foo"].get("/V") == "test value"
