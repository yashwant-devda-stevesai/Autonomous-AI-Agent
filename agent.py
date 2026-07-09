from models import AgentRequest, AgentResponse
from planner import plan_request
from executor import execute_plan
from document_generator import generate_and_save_document
from utils import setup_logger
import os

logger = setup_logger("agent")

def run_agent(request: AgentRequest) -> AgentResponse:
    logger.info("Received Request")
    
    plan = plan_request(request.request)
    
    execute_plan(plan)
    
    doc_path = generate_and_save_document(plan)
    filename = os.path.basename(doc_path)
    
    logger.info("Request Completed")
    
    return AgentResponse(
        request=request.request,
        plan=plan.tasks,
        assumptions=plan.assumptions,
        status="completed",
        document=doc_path,
        document_url=f"/agent/download/{filename}"
    )