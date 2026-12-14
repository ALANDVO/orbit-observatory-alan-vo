"""Workflow API tests."""

import pytest
from sqlalchemy import inspect
from app.db.session import Base
from app.models.agent import Agent
from app.models.workflow import Workflow, WorkflowStep
from app.models.audit_log import AuditLog


@pytest.mark.asyncio
async def test_create_workflow():
    """Test creating a new workflow."""
    from app.main import app

    # Define steps config as DAG
    steps_config = {
        "step-1": {
            "name": "fetch-data",
            "agent_id": None,
            "depends_on": [],
            "position": 1,
        },
        "step-2": {
            "name": "process-data",
            "agent_id": None,
            "depends_on": ["step-1"],
            "position": 2,
        },
        "step-3": {
            "name": "store-results",
            "agent_id": None,
            "depends_on": ["step-2"],
            "position": 3,
        },
    }

    workflow_data = {
        "name": "data-pipeline",
        "description": "A test data pipeline workflow",
        "steps_config": steps_config,
        "is_active": True,
    }

    from httpx import ASGITransport, AsyncClient
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/api/v1/workflows", json=workflow_data)
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "data-pipeline"
        assert data["description"] == "A test data pipeline workflow"
        assert data["is_active"] is True
        assert "id" in data
        assert "created_at" in data
        assert "updated_at" in data
        assert data["steps_config"] is not None
        # Verify steps were created
        assert len(data["steps_config"]) == 3


@pytest.mark.asyncio
async def test_create_workflow_duplicate_name():
    """Test creating workflow with duplicate name returns 409."""
    from app.main import app

    steps_config = {
        "step-1": {
            "name": "step-1",
            "agent_id": None,
            "depends_on": [],
            "position": 1,
        },
    }

    workflow_data = {
        "name": "duplicate-workflow",
        "steps_config": steps_config,
    }

    from httpx import ASGITransport, AsyncClient
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # First creation should succeed
        response = await client.post("/api/v1/workflows", json=workflow_data)
        assert response.status_code == 201

        # Second creation with same name should fail
        response = await client.post("/api/v1/workflows", json=workflow_data)
        assert response.status_code == 409
        assert "already exists" in response.json()["detail"]


@pytest.mark.asyncio
async def test_list_workflows():
    """Test listing workflows."""
    from app.main import app

    from httpx import ASGITransport, AsyncClient
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Create a workflow first
        steps_config = {"step-1": {"name": "step-1", "agent_id": None, "depends_on": [], "position": 1}}
        workflow_data = {"name": "list-test-wf", "steps_config": steps_config}
        await client.post("/api/v1/workflows", json=workflow_data)

        # List workflows
        response = await client.get("/api/v1/workflows?page=1&page_size=10")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] >= 1
        assert len(data["items"]) >= 1
        assert data["items"][0]["name"] == "list-test-wf"


@pytest.mark.asyncio
async def test_get_workflow():
    """Test getting a workflow by ID."""
    from app.main import app

    steps_config = {"step-1": {"name": "step-1", "agent_id": None, "depends_on": [], "position": 1}}
    workflow_data = {"name": "get-test-wf", "steps_config": steps_config}

    from httpx import ASGITransport, AsyncClient
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Create workflow
        create_resp = await client.post("/api/v1/workflows", json=workflow_data)
        workflow_id = create_resp.json()["id"]

        # Get workflow by ID
        response = await client.get(f"/api/v1/workflows/{workflow_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == workflow_id
        assert data["name"] == "get-test-wf"


@pytest.mark.asyncio
async def test_execute_workflow():
    """Test executing a workflow."""
    from app.main import app

    steps_config = {
        "step-1": {
            "name": "step-one",
            "agent_id": None,
            "depends_on": [],
            "position": 1,
        },
        "step-2": {
            "name": "step-two",
            "agent_id": None,
            "depends_on": ["step-1"],
            "position": 2,
        },
    }
    workflow_data = {"name": "execute-test-wf", "steps_config": steps_config}

    from httpx import ASGITransport, AsyncClient
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Create workflow
        create_resp = await client.post("/api/v1/workflows", json=workflow_data)
        workflow_id = create_resp.json()["id"]

        # Execute workflow
        response = await client.post(f"/api/v1/workflows/{workflow_id}/execute")
        assert response.status_code == 200
        data = response.json()
        assert data["workflow_name"] == "execute-test-wf"
        assert data["total_steps"] == 2
        assert len(data["executed_steps"]) == 2
        # Both steps should be completed
        for step in data["executed_steps"]:
            assert step["status"] == "completed"


@pytest.mark.asyncio
async def test_list_workflow_steps():
    """Test listing workflow steps."""
    from app.main import app

    steps_config = {
        "step-1": {
            "name": "first-step",
            "agent_id": None,
            "depends_on": [],
            "position": 1,
        },
        "step-2": {
            "name": "second-step",
            "agent_id": None,
            "depends_on": ["step-1"],
            "position": 2,
        },
    }
    workflow_data = {"name": "steps-test-wf", "steps_config": steps_config}

    from httpx import ASGITransport, AsyncClient
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Create workflow
        await client.post("/api/v1/workflows", json=workflow_data)

        # List steps
        response = await client.get("/api/v1/workflows/1/steps")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
        assert data[0]["name"] == "first-step"
        assert data[1]["name"] == "second-step"


@pytest.mark.asyncio
async def test_add_workflow_step():
    """Test adding a step to an existing workflow."""
    from app.main import app

    from httpx import ASGITransport, AsyncClient
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Create workflow first
        steps_config = {"step-1": {"name": "step-1", "agent_id": None, "depends_on": [], "position": 1}}
        workflow_data = {"name": "add-step-wf", "steps_config": steps_config}
        create_resp = await client.post("/api/v1/workflows", json=workflow_data)
        workflow_id = create_resp.json()["id"]

        # Add a new step
        new_step = {
            "name": "third-step",
            "agent_id": None,
            "depends_on": ["step-1"],
            "position": 3,
        }
        response = await client.post(f"/api/v1/workflows/{workflow_id}/steps", json=new_step)
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "third-step"
        assert data["workflow_id"] == workflow_id
        assert data["status"] == "pending"


@pytest.mark.asyncio
async def test_update_workflow_step():
    """Test updating a workflow step status."""
    from app.main import app

    steps_config = {
        "step-1": {
            "name": "step-one",
            "agent_id": None,
            "depends_on": [],
            "position": 1,
        },
    }
    workflow_data = {"name": "update-step-wf", "steps_config": steps_config}

    from httpx import ASGITransport, AsyncClient
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Create workflow
        await client.post("/api/v1/workflows", json=workflow_data)

        # Update step status to running
        response = await client.patch(
            "/api/v1/workflows/1/steps/1",
            json={"status": "running"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "running"

        # Update step status to completed with output
        response = await client.patch(
            "/api/v1/workflows/1/steps/1",
            json={"status": "completed", "output": "Step completed successfully"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "completed"
        assert data["output"] == "Step completed successfully"


@pytest.mark.asyncio
async def test_update_workflow_step_not_found():
    """Test updating a non-existent step returns 404."""
    from app.main import app

    from httpx import ASGITransport, AsyncClient
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.patch(
            "/api/v1/workflows/1/steps/999",
            json={"status": "completed"},
        )
        assert response.status_code == 404
