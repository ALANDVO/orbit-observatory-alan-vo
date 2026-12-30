# Changelog

## 1.10.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.9.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.8.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## [1.7.1] - 2026-12-14

### Added
- **Workflow execution and monitoring** feature
  - Define workflows as DAGs of agent steps via `POST /api/v1/workflows`
  - Execute workflows with status tracking via `POST /api/v1/workflows/{id}/execute`
  - View execution history and logs via `GET /api/v1/workflows/{id}/steps`
  - Add steps to workflows via `POST /api/v1/workflows/{id}/steps`
  - Update step status/output via `PATCH /api/v1/workflows/{id}/steps/{step_id}`
- SQLAlchemy models: `Workflow`, `WorkflowStep` (`backend/app/models/workflow.py`)
- Pydantic schemas: workflow CRUD and step management (`backend/app/schemas/workflow.py`)
- API routes registered under `/api/v1/workflows` tag

### Changed
- Updated `backend/app/main.py` to include workflows router

### Fixed
- N/A for this round

---

Alan Vo · [alanvo.net](https://alanvo.net) · [X: @alanvoasi](https://x.com/alanvoasi)
