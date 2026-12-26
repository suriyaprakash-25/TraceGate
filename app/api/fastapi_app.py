"""Optional FastAPI HTTP transport wrapping `InvestigationAPIService`.

Install production extras via `pip install -r requirements-prod.txt` and run:
    uvicorn app.api.fastapi_app:create_app --factory --host 0.0.0.0 --port 8000

Not required for local CLI or Streamlit Community Cloud execution.
"""

from __future__ import annotations

from typing import Any

from app.api.service import InvestigationAPIService
from app.core.storage import Principal, Role


def create_app(service: InvestigationAPIService | None = None) -> Any:
    """Create a FastAPI app exposing health, async investigation, and RBAC approval endpoints."""
    try:
        from fastapi import FastAPI, Header, HTTPException
        from pydantic import BaseModel
    except ImportError as exc:  # pragma: no cover - optional prod extra
        raise RuntimeError(
            "FastAPI is not installed. Run `pip install -r requirements-prod.txt` to enable the HTTP worker API."
        ) from exc

    svc = service or InvestigationAPIService()
    api = FastAPI(title="TraceGate Worker API", version="2.0.0")

    class SubmitRequest(BaseModel):
        bundle_path: str | None = None
        raw_incident: dict[str, Any] | None = None
        deterministic_mode: bool = True

    class DecisionRequest(BaseModel):
        decision: str
        notes: str = ""

    def _principal(x_user: str | None, x_role: str | None) -> Principal:
        # In production behind an OIDC/SSO gateway, verify signed JWT claims instead of raw headers.
        role_val: Role = x_role if x_role in {"viewer", "investigator", "approver", "admin"} else "viewer"  # type: ignore[assignment]
        return Principal(subject=x_user or "anonymous", role=role_val)

    @api.get("/healthz")
    def healthz() -> dict[str, Any]:
        return svc.healthz()

    @api.get("/readyz")
    def readyz() -> dict[str, Any]:
        return svc.readyz()

    @api.post("/v1/investigations", status_code=202)
    def submit(
        payload: SubmitRequest,
        x_user: str | None = Header(default=None),
        x_role: str | None = Header(default=None),
    ) -> dict[str, Any]:
        try:
            return svc.submit_investigation(
                principal=_principal(x_user, x_role),
                bundle_path=payload.bundle_path,
                raw_incident=payload.raw_incident,
                deterministic_mode=payload.deterministic_mode,
            )
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    @api.get("/v1/investigations/{job_id}")
    def fetch(
        job_id: str,
        x_user: str | None = Header(default=None),
        x_role: str | None = Header(default=None),
    ) -> dict[str, Any]:
        try:
            record = svc.get_investigation(job_id, principal=_principal(x_user, x_role))
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        if record is None:
            raise HTTPException(status_code=404, detail="Investigation not found")
        return record

    @api.post("/v1/approvals/{job_id}/decision")
    def decide(
        job_id: str,
        payload: DecisionRequest,
        x_user: str | None = Header(default=None),
        x_role: str | None = Header(default=None),
    ) -> dict[str, Any]:
        try:
            return svc.record_decision(
                job_id,
                principal=_principal(x_user, x_role),
                decision=payload.decision,  # type: ignore[arg-type]
                notes=payload.notes,
            )
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return api
