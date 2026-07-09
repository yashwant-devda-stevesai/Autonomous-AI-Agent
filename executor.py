from utils import setup_logger
from models import AgentPlan
import time

logger = setup_logger("executor")

def execute_plan(plan: AgentPlan):
    for i, task in enumerate(plan.tasks, 1):
        logger.info(f"Executing Task {i}...")
        # Simulate some processing time for realism
        time.sleep(0.5)