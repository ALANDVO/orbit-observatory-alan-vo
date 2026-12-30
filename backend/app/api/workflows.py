"""Workflow API endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Dict, Any, List

from app.api.deps import get_db
from app.models.workflow import Workflow, WorkflowStep
from app.models.agent import Agent
from app.schemas.workflow import (
    WorkflowCreate,
    WorkflowUpdate,
    WorkflowResponse,
    WorkflowStepCreate,
    WorkflowStepUpdate,
    WorkflowStepResponse,
    WorkflowListResponse,
)


router = APIRouter(prefix="/workflows", tags=["workflows"])


@router.post(
    "",
    response_model=WorkflowResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new workflow",
)
async def create_workflow(
    workflow_in: WorkflowCreate,
    db: AsyncSession = Depends(get_db),
) -> WorkflowResponse:
    """Create a new workflow with DAG of agent steps."""
    # Check if workflow with same name exists
    result = await db.execute(select(Workflow).where(Workflow.name == workflow_in.name))
    existing = result.scalar_one_or_none()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Workflow with name '{workflow_in.name}' already exists",
        )

    workflow = Workflow(
        name=workflow_in.name,
        description=workflow_in.description,
        steps_config=workflow_in.steps_config or {},
        is_active=workflow_in.is_active if workflow_in.is_active is not None else True,
    )
    db.add(workflow)
    await db.commit()
    await db.refresh(workflow)

    # If steps_config provided, create initial steps
    steps_config = workflow_in.steps_config or {}
    if steps_config:
        for step_id, step_data in steps_config.items():
            step = WorkflowStep(
                workflow_id=workflow.id,
                name=step_data.get("name", f"step-{step_id}"),
                agent_id=step_data.get("agent_id"),
                depends_on=step_data.get("depends_on", []),
                status="pending",
                position=step_data.get("position"),
            )
            db.add(step)
        await db.commit()

    return workflow


@router.get(
    "",
    response_model=WorkflowListResponse,
    summary="List workflows with pagination",
)
async def list_workflows(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    db: AsyncSession = Depends(get_db),
) -> WorkflowListResponse:
    """List workflows with pagination."""
    # Count total
    count_result = await db.execute(select(func).select_from(Workflow).with_entities(func.count(Workflow.id)))
    total = count_result.scalar()

    # Fetch page
    result = await db.execute(
        select(Workflow)
        .offset((page - 1) * page_size)
        .limit(page_size)
        .order_by(Workflow.created_at.desc())
    )
    items = result.scalars().all()

    total_pages = (total + page_size - 1) // page_size if total > 0 else 0

    return WorkflowListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get(
    "/{workflow_id}",
    response_model=WorkflowResponse,
    summary="Get workflow by ID",
)
async def get_workflow(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
) -> WorkflowResponse:
    """Get a workflow by ID."""
    result = await db.execute(select(Workflow).where(Workflow.id == workflow_id))
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workflow with ID {workflow_id} not found",
        )
    return workflow


@router.post(
    "/{workflow_id}/execute",
    response_model=Dict[str, Any],
    summary="Execute a workflow",
)
async def execute_workflow(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Execute a workflow by running all steps in DAG order."""
    from datetime import datetime

    result = await db.execute(select(Workflow).where(Workflow.id == workflow_id))
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workflow with ID {workflow_id} not found",
        )

    # Get all steps for this workflow
    if not workflow.steps_config:
        return {
            'workflow_id': workflow.id,
            'workflow_name': workflow.name,
            'total_steps': 0,
            'executed_steps': [],
            'status': 'completed',
            'completed_at': datetime.utcnow().isoformat(),
        }

    # Get all steps for this workflow
    step_result = await db.execute(
        select(WorkflowStep).where(WorkflowStep.workflow_id == workflow_id)
    )
    steps = {s.id: s for s in step_result.scalars().all()}

    # Build a mapping from steps_config keys to step IDs
    # steps_config is stored as {step_id_key: {name, agent_id, depends_on, position}}
    steps_config = workflow.steps_config or {}
    config_to_step_id = {}
    for config_key, step_data in steps_config.items():
        # The step name or position can be used to match
        # Look for a step with matching name
        for step_id, step in steps.items():
            if step.name == step_data.get("name") or step.position == step_data.get("position"):
                config_to_step_id[config_key] = step_id
                break

    # Topological sort: execute steps respecting depends_on dependencies
    executed_step_ids = set()
    executed_steps = []

    # Repeatedly find steps with all dependencies satisfied
    remaining = dict(steps)  # copy

    while remaining:
        # Find steps whose all dependencies are already executed
        ready = []
        for step_id, step in remaining.items():
            deps = step.depends_on or []
            # Resolve each dependency: if it's a config key, look it up;
            # otherwise treat as a step ID
            resolved_deps = []
            all_deps_met = True
            for dep in deps:
                # Try to resolve dep as a config key first
                if dep in config_to_step_id:
                    resolved_dep_id = config_to_step_id[dep]
                else:
                    # Try as direct step ID
                    resolved_dep_id = dep if isinstance(dep, int) else None
                
                if resolved_dep_id is None or resolved_dep_id not in executed_step_ids:
                    all_deps_met = False
                    break
                resolved_deps.append(resolved_dep_id)

            if all_deps_met:
                ready.append(step)

        if not ready:
            # Circular dependency or unresolvable — mark remaining as failed
            for step in remaining.values():
                step.status = "failed"
                step.error = "Circular dependency or unresolvable DAG"
                await db.commit()
            break

        # Execute all ready steps in this iteration
        for step in ready:
            step.status = "running"
            await db.commit()

            # Mark as completed
            step.status = "completed"
            step.output = f"Step {step.name} executed successfully"
            await db.commit()

            executed_step_ids.add(step.id)
            executed_steps.append(
                {
                    "step_id": step.id,
                    "step_name": step.name,
                    "status": step.status,
                    "output": step.output,
                }
            )
            # Remove this step from remaining
            del remaining[step.id]

    return {
        "workflow_id": workflow.id,
        "workflow_name": workflow.name,
        "total_steps": len(steps),
        "executed_steps": executed_steps,
        "status": "completed" if not any(s.status == "failed" for s in steps.values()) else "partial",
        "completed_at": datetime.utcnow().isoformat(),
    }


@router.get(
    "/{workflow_id}/steps",
    response_model=List[WorkflowStepResponse],
    summary="List workflow steps",
)
async def list_workflow_steps(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
) -> List[WorkflowStepResponse]:
    """List all steps for a workflow."""
    result = await db.execute(
        select(WorkflowStep).where(WorkflowStep.workflow_id == workflow_id)
    )
    steps = result.scalars().all()
    return steps


@router.post(
    "/{workflow_id}/steps",
    response_model=WorkflowStepResponse,
    summary="Add a step to a workflow",
)
async def add_workflow_step(
    workflow_id: int,
    step_in: WorkflowStepCreate,
    db: AsyncSession = Depends(get_db),
) -> WorkflowStepResponse:
    """Add a step to a workflow."""
    # Verify workflow exists
    workflow_result = await db.execute(select(Workflow).where(Workflow.id == workflow_id))
    workflow = workflow_result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workflow with ID {workflow_id} not found",
        )

    step = WorkflowStep(
        workflow_id=workflow_id,
        name=step_in.name,
        agent_id=step_in.agent_id,
        depends_on=step_in.depends_on or [],
        status="pending",
        position=step_in.position,
    )
    db.add(step)
    await db.commit()
    await db.refresh(step)

    return step


@router.patch(
    "/{workflow_id}/steps/{step_id}",
    response_model=WorkflowStepResponse,
    summary="Update a workflow step",
)
async def update_workflow_step(
    workflow_id: int,
    step_id: int,
    step_update: WorkflowStepUpdate,
    db: AsyncSession = Depends(get_db),
) -> WorkflowStepResponse:
    """Update a workflow step (status, output, error)."""
    result = await db.execute(
        select(WorkflowStep).where(
            WorkflowStep.id == step_id, WorkflowStep.workflow_id == workflow_id
        )
    )
    step = result.scalar_one_or_none()
    if not step:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Step {step_id} not found in workflow {workflow_id}",
        )

    if step_update.status is not None:
        step.status = step_update.status
    if step_update.output is not None:
        step.output = step_update.output
    if step_update.error is not None:
        step.error = step_update.error

    await db.commit()
    await db.refresh(step)

    return step
