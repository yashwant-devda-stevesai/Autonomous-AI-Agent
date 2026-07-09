import os
import google.generativeai as genai
from dotenv import load_dotenv
from typing import Dict, Any

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if api_key and api_key != "your_api_key_here":
    genai.configure(api_key=api_key)

MODEL_NAME = "gemini-2.5-flash"

def get_model():
    if not os.getenv("GEMINI_API_KEY") or os.getenv("GEMINI_API_KEY") == "your_api_key_here":
        raise ValueError("GEMINI_API_KEY is missing or not configured correctly.")
    return genai.GenerativeModel(MODEL_NAME)

def generate_plan(request_text: str) -> str:
    prompt = f"""You are an autonomous AI agent.
Understand the request.
Generate a JSON object containing exactly these keys:
* document_type: a string
* goal: a string
* assumptions: a JSON array of plain strings (NOT objects), e.g. ["Assumption one", "Assumption two"]
* tasks: a JSON array of plain strings (NOT objects) describing an ordered execution plan, e.g. ["Draft the outline", "Write the introduction"]

Do not wrap tasks or assumptions in objects such as {{"task_id": ..., "description": ...}} - each entry must be a single string only.

Return ONLY valid JSON, with no markdown code fences or commentary.
Request: {request_text}"""
    model = get_model()
    response = model.generate_content(prompt)
    return response.text

def generate_document_content(plan_details: Dict[str, Any]) -> str:
    prompt = f"""Generate a comprehensive, professional {plan_details.get('document_type')} in clean markdown.

Goal: {plan_details.get('goal')}
Assumptions: {', '.join(plan_details.get('assumptions', [])) or 'None'}

Formatting rules (follow exactly):
- Start with exactly ONE line using a single "# " for the document title (a concise, specific title for this document - not the word "Title").
- Each major section header must use "## " (e.g. "## Executive Summary"). Do not use "# " anywhere except the title.
- Use "### " only for sub-sections within a major section, if needed.
- Write each section as 2-5 full sentences of professional prose - do not just restate the heading name.
- For any section that is naturally a list (e.g. Timeline milestones, Budget line items, Risks, Deliverables), format each item as its own line starting with "- ".
- Do not use bold markers (**) for section headers - only the "#"/"##"/"###" prefixes indicate headings.
- Do not wrap the output in code fences (no ``` anywhere) and do not add any commentary before or after the document.

Include these sections, in this order, each as its own "## " heading:
## Executive Summary
## Objectives
## Scope
## Timeline
## Budget
## Risks
## Conclusion

Return ONLY the markdown document - nothing else."""
    model = get_model()
    response = model.generate_content(prompt)
    return response.text

def reflect_and_improve(document_content: str) -> str:
    prompt = f"""Review the following document as a professional editor.
Check for:
* grammar and clarity
* completeness (are any expected sections missing or too thin?)
* professionalism of tone

Formatting rules to preserve/enforce (do not break these):
- Exactly one title line using "# " at the top.
- Each major section uses "## " (no other lines should use "# ").
- List-style content (timeline, budget, risks, deliverables) stays formatted as "- " bullet lines.
- No bold markers (**) on headings, no code fences (```), no commentary before or after the document.

If improvements are needed, rewrite the document while keeping this formatting intact.
Return ONLY the improved markdown document - nothing else.

Document:
{document_content}"""
    model = get_model()
    response = model.generate_content(prompt)
    return response.text