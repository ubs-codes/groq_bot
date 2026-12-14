import os
import re
from pathlib import Path
from docx import Document


DEFAULT_TEMPLATE = Path(__file__).parent / "mustaqil_ish.docx"
DEFAULT_OUTPUT_DIR = Path(__file__).parent / "output"


def _replace_in_paragraph(paragraph, replacements: dict[str, str]) -> None:
    """Replace placeholders in a paragraph while preserving run formatting."""
    full_text = paragraph.text
    if not any(key in full_text for key in replacements):
        return

    # Try replacing within individual runs first to preserve mixed formatting
    for run in paragraph.runs:
        for key, value in replacements.items():
            if key in run.text:
                run.text = run.text.replace(key, value)

    # If a placeholder was split across multiple runs, replace at paragraph level
    remaining_text = paragraph.text
    if any(key in remaining_text for key in replacements):
        new_text = remaining_text
        for key, value in replacements.items():
            new_text = new_text.replace(key, value)
        if paragraph.runs:
            paragraph.runs[0].text = new_text
            for run in paragraph.runs[1:]:
                run.text = ""


def create_mustaqil_ish(
    yunalish_nomi: str,
    guruhi: str,
    talaba_ismi: str,
    fan_nomi: str,
    uqituvchi: str,
    mavzu_nomi: str,
    matn: str,
    template_path: str | Path = DEFAULT_TEMPLATE,
    output_path: str | Path | None = None,
) -> str:
    """Fill mustaqil_ish.docx template with provided data and save to output_path."""
    doc = Document(str(template_path))

    replacements = {
        "{yunalish_nomi}": yunalish_nomi,
        "{guruhi}": guruhi,
        "{talaba_ismi}": talaba_ismi,
        "{fan_nomi}": fan_nomi,
        "{uqituvchi}": uqituvchi,
        "{mavzu_nomi}": mavzu_nomi,
        "{matn}": matn,
    }

    for paragraph in doc.paragraphs:
        _replace_in_paragraph(paragraph, replacements)

    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    _replace_in_paragraph(paragraph, replacements)

    if output_path is None:
        DEFAULT_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        safe_name = re.sub(r"[^\w\s-]", "", mavzu_nomi).strip().replace(" ", "_")
        safe_name = safe_name[:50] or "mustaqil_ish"
        output_path = DEFAULT_OUTPUT_DIR / f"{safe_name}.docx"
    else:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

    doc.save(str(output_path))
    return str(output_path)
