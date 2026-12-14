"""Workflow model representing a DAG of agent steps."""

from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, Integer, Boolean, JSON, ForeignKey
from sqlalchemy.orm import relationship

from app.db.session import Base


class Workflow(Base):
    """Workflow model representing a DAG of agent execution steps."""

    __tablename__ = "workflows"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), unique=True, index=True, nullable=False)
    description = Column(Text, nullable=True)
    # DAG structure: steps defined as JSON dict {step_id: {name, agent_id, depends_on, status}}
    steps_config = Column(JSON, nullable=True, default=dict)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    # Back-populates to WorkflowStep.workflow
    steps_relation = relationship("WorkflowStep", order_by="WorkflowStep.id", back_populates="workflow")

    def __repr__(self) -> str:
        return f"<Workflow(id={self.id}, name='{self.name}')>"


class WorkflowStep(Base):
    """Individual step within a workflow DAG."""

    __tablename__ = "workflow_steps"

    id = Column(Integer, primary_key=True, index=True)
    workflow_id = Column(Integer, ForeignKey("workflows.id"), nullable=False)
    name = Column(String(255), nullable=False)
    # The agent assigned to this step (optional, can be a generic step)
    agent_id = Column(Integer, nullable=True)
    # Dependencies: JSON array of step IDs that must complete before this step
    depends_on = Column(JSON, nullable=True, default=list)
    # Step status: pending, running, completed, failed, skipped
    status = Column(String(50), default="pending", nullable=False)
    # Output/data from step execution
    output = Column(Text, nullable=True)
    error = Column(Text, nullable=True)
    # Execution order / position in DAG
    position = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    # Relationship back to workflow
    workflow = relationship("Workflow", back_populates="steps_relation")

    def __repr__(self) -> str:
        return f"<WorkflowStep(id={self.id}, name='{self.name}', status='{self.status}')>"
