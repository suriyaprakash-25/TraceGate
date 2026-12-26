"""Framework-agnostic production API service & optional FastAPI wrapper for TraceGate."""

from app.api.service import InvestigationAPIService

__all__ = ["InvestigationAPIService"]
