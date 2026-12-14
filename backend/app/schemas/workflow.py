"""Workflow schemas."""

from datetime import datetime
from typing import Any, Optional, List, Dict
from pydantic import BaseModel, Field


class WorkflowBase(BaseModel):
    """Base schema for workflow."""

    name: str = Field(..., min_length=1, description="Workflow name")
    description: Optional[str] = Field(None, description="Workflow description")
    steps_config: Optional[Dict[str, Any]] = Field(
        None, 
        description="DAG steps configuration: {step_id: {name, agent_id, depends_on, status}}"
    )
    is_active: Optional[bool] = Field(None, description="Whether workflow is active")


class WorkflowCreate(WorkflowBase):
    """Schema for creating a workflow."""


class WorkflowUpdate(BaseModel):
    """Schema for updating a workflow."""

    name: Optional[str] = Field(None, min_length=1, description="Workflow name")
    description: Optional[Optional[str]] = Field(None, description="Workflow description")
    is_active: Optional[bool] = Field(None, description="Whether workflow is active")


class WorkflowResponse(BaseModel):
    """Schema for workflow response."""

    id: int
    name: str
    description: Optional[str] = None
    steps_config: Optional[Dict[str, Any]] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class WorkflowStepBase(BaseModel):
    """Base schema for workflow step."""

    name: str = Field(..., min_length=1, description="Step name")
    agent_id: Optional[int] = Field(None, description="Agent ID for this step")
    depends_on: Optional[List[int]] = Field(
        None, 
        description="Step IDs this step depends on (must complete first)"
    )
    position: Optional[int] = Field(None, ge=0, description="Execution position in DAG")


class WorkflowStepCreate(WorkflowStepBase):
    """Schema for creating a workflow step."""


class WorkflowStepUpdate(BaseModel):
    """Schema for updating a workflow step status."""

    status: Optional[str] = Field(
        None, 
        description="Step status: pending, running, completed, failed, skipped"
    )
    output: Optional[str] = Field(None, description="Step output data")
    error: Optional[str] = Field(None, description="Step error message")


class WorkflowStepResponse(BaseModel):
    """Schema for workflow step response."""

    id: int
    workflow_id: int
    name: str
    agent_id: Optional[int] = None
    depends_on: Optional[List[int]] = None
    status: str
    output: Optional[str] = None
    error: Optional[str] = None
    position: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class WorkflowListResponse(BaseModel):
    """Schema for paginated workflow list response."""

    items: list[WorkflowResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
