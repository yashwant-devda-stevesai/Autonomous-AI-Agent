from pydantic import BaseModel, Field
from typing import List, Optional

class AgentRequest(BaseModel):
    request: str = Field(..., description="User's natural language request")

class AgentPlan(BaseModel):
    document_type: str = Field(..., description="The type of document to generate")
    goal: str = Field(..., description="The overall goal of the request")
    assumptions: List[str] = Field(default_factory=list, description="Assumptions made if information is missing")
    tasks: List[str] = Field(default_factory=list, description="Ordered execution plan tasks")

class AgentResponse(BaseModel):
    request: str
    plan: List[str]
    assumptions: List[str]
    status: str
    document: str
    document_url: str = Field(..., description="Relative URL to download the generated .docx via GET")