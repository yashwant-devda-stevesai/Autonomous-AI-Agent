import os
import re
import uuid
from datetime import datetime
from docx import Document
from llm import generate_document_content, reflect_and_improve
from utils import setup_logger
from models import AgentPlan

logger = setup_logger("document_generator")

OUTPUT_DIR = "output"


def _slugify(text: str) -> str:
    """Turn a document_type like 'Standard Operating Procedure' into 'standard_operating_procedure'."""
    text = text.strip().lower()
    text = re.sub(r"[^a-z0-9]+", "_", text)
    return text.strip("_") or "document"


def _strip_code_fences(text: str) -> str:
    """LLMs sometimes wrap their markdown in ```markdown ... ``` fences.
    Left alone, those fence lines get written into the .docx as literal
    paragraphs (e.g. a paragraph that just says '```'). Strip them."""
    text = text.strip()
    text = re.sub(r"^```[a-zA-Z]*\s*\n?", "", text)
    text = re.sub(r"\n?```\s*$", "", text)
    return text.strip()


def generate_and_save_document(plan: AgentPlan) -> str:
    content = generate_document_content(plan.model_dump())

    improved_content = reflect_and_improve(content)
    improved_content = _strip_code_fences(improved_content)
    logger.info("Reflection Completed")

    doc = Document()

    for line in improved_content.split('\n'):
        clean_line = line.strip()
        if clean_line.startswith('### '):
            doc.add_heading(clean_line.replace('### ', '', 1), level=3)
        elif clean_line.startswith('## '):
            doc.add_heading(clean_line.replace('## ', '', 1), level=2)
        elif clean_line.startswith('# '):
            doc.add_heading(clean_line.replace('# ', '', 1), level=0)  # level 0 = Word's built-in Title style
        elif clean_line.startswith('- ') or clean_line.startswith('* '):
            bullet_text = clean_line[2:].strip().replace('**', '')
            doc.add_paragraph(bullet_text, style='List Bullet')
        elif clean_line:
            clean_line = clean_line.replace('**', '')
            doc.add_paragraph(clean_line)

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Unique filename per request - avoids silently overwriting the previous
    # result, and avoids a Windows PermissionError if a prior output file is
    # still open in Word when a new request runs.
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    short_id = uuid.uuid4().hex[:6]
    filename = f"{_slugify(plan.document_type)}_{timestamp}_{short_id}.docx"
    file_path = os.path.join(OUTPUT_DIR, filename)

    try:
        doc.save(file_path)
    except PermissionError as e:
        # Most common real-world cause: the file is open in Word/locked by the OS.
        logger.info(f"Failed to save document (file may be open elsewhere): {e}")
        raise RuntimeError(
            f"Could not save '{file_path}'. Close the file if it's open in Word/Explorer and try again."
        ) from e

    logger.info("Word Document Saved")

    return file_path