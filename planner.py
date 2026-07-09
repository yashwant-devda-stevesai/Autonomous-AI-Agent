from llm import generate_plan
from utils import extract_json_from_text, normalize_string_list, setup_logger
from models import AgentPlan

logger = setup_logger("planner")

def plan_request(request: str) -> AgentPlan:
    plan_text = generate_plan(request)
    plan_dict = extract_json_from_text(plan_text)

    # The LLM is prompted to return tasks/assumptions as lists of strings, but
    # it doesn't always comply - it sometimes returns objects instead, e.g.
    # {"task_id": "1.0", "description": "..."}. Normalize both fields before
    # validating against AgentPlan (which expects List[str]) so a slightly
    # different LLM response shape doesn't crash the whole request.
    plan_dict["tasks"] = normalize_string_list(plan_dict.get("tasks", []))
    plan_dict["assumptions"] = normalize_string_list(plan_dict.get("assumptions", []))

    logger.info("Generated Plan")
    return AgentPlan(**plan_dict)