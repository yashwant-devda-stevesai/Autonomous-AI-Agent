import logging
import json
import re
from typing import Any, List

def setup_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        handler = logging.StreamHandler()
        formatter = logging.Formatter('%(message)s') # Keep simple for the specific required outputs
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    return logger

def extract_json_from_text(text: str) -> dict:
    """Extract JSON from markdown-formatted text."""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
        
    match = re.search(r'```(?:json)?\s*(.*?)\s*```', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass
            
    match = re.search(r'(\{.*\})', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass
            
    raise ValueError(f"Could not parse JSON from text")


def normalize_string_list(items: List[Any]) -> List[str]:
    """Coerce a list of LLM-generated items into a clean list of strings.

    The LLM is prompted to return `tasks`/`assumptions` as lists of strings,
    but it sometimes returns richer objects instead, e.g.:
        {"task_id": "1.0", "description": "Draft the outline..."}
    or occasionally a nested list. This normalizes all of these shapes into
    plain strings so downstream Pydantic models (which expect List[str])
    don't blow up on validation.
    """
    normalized: List[str] = []

    for item in items:
        if isinstance(item, str):
            text = item.strip()
            if text:
                normalized.append(text)
        elif isinstance(item, dict):
            # Prefer an explicit description/text/title field if present.
            for key in ("description", "text", "task", "title", "name"):
                value = item.get(key)
                if isinstance(value, str) and value.strip():
                    normalized.append(value.strip())
                    break
            else:
                # No recognizable text field - fall back to a readable join
                # of the dict's values instead of dropping the task silently.
                fallback = ", ".join(
                    str(v) for v in item.values() if isinstance(v, (str, int, float))
                )
                if fallback:
                    normalized.append(fallback)
        elif isinstance(item, (list, tuple)):
            normalized.extend(normalize_string_list(list(item)))
        elif item is not None:
            normalized.append(str(item))

    return normalized