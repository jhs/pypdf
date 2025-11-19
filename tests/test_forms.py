"""Test form-related functionality. Separate file to keep overview."""

from io import BytesIO
from pathlib import Path

import pytest

from pypdf import PdfReader, PdfWriter
from tests import get_data_from_url

TESTS_ROOT = Path(__file__).parent.resolve()
PROJECT_ROOT = TESTS_ROOT.parent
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


def test_update_form_field_without_acroform_dr():
    """
    Test that updating form fields works when AcroForm lacks /DR entry.

    This tests the fix for a bug where pypdf would crash with:
    AttributeError: 'dict' object has no attribute 'get_object'

    when filling form fields in PDFs where the AcroForm dictionary
    doesn't have a /DR (Default Resources) entry and the font used
    is not in the standard font metrics (e.g., /Helv instead of /Helvetica).
    """
    # Use a PDF with forms
    writer = PdfWriter(clone_from=RESOURCE_ROOT / "FormTestFromOo.pdf")

    # Delete /DR from AcroForm and /DA from a field to trigger the bug scenario
    # When /DA is missing, the default font is /Helv (not in CORE_FONT_METRICS)
    # This causes the code to fall back to checking AcroForm /DR, triggering the bug
    if "/DR" in writer.root_object["/AcroForm"]:
        del writer.root_object["/AcroForm"]["/DR"]

    # Delete /DA from the field to force the use of default /Helv font
    # Also delete /DR from annotation to force fallback to AcroForm /DR
    field_ref = writer.root_object["/AcroForm"]["/Fields"][0]
    field = field_ref.get_object()
    if "/DA" in field:
        del field["/DA"]
    if "/DR" in field:
        del field["/DR"]

    # Remove /DR from the annotation (which is also the field in this case)
    if "/Annots" in writer.pages[0]:
        for annot_ref in writer.pages[0]["/Annots"]:
            annot = annot_ref.get_object()
            if "/DR" in annot:
                del annot["/DR"]
            if "/DA" in annot:
                del annot["/DA"]

    # This should not raise AttributeError: 'dict' object has no attribute 'get_object'
    writer.update_page_form_field_values(
        writer.pages[0],
        {"Text1": "test value"},
        auto_regenerate=False,
    )

    # Verify the field was updated
    output = BytesIO()
    writer.write(output)
    reader = PdfReader(output)
    fields = reader.get_fields()
    assert fields["Text1"]["/V"] == "test value"
