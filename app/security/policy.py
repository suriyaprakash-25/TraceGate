import re
from collections.abc import Callable
from typing import Any

READ_ONLY_MODE_LABEL = "Read-only — recommendations only"

ALLOWED_READ_ONLY_TOOLS: frozenset[str] = frozenset(
    {
        "load_incident_bundle",
        "read_logs",
        "read_metrics",
        "read_execution_history",
        "read_configuration",
        "read_change_history",
        "read_dependencies",
        "read_code",
        "read_past_incidents",
    }
)

_FORBIDDEN_ACTION_RE = re.compile(
    r"(?i)(?:^|_)(?:write|delete|drop|remove|modify|edit|patch|commit|push|"
    r"deploy|redeploy|restart|reboot|kill|exec|execute|shell|bash|subprocess|"
    r"chmod|chown|apply|remediate|mutate|alter|grant|revoke)(?:_|$)"
)


class PolicyViolationError(PermissionError):
    """Raised when a caller attempts to register, expose, or invoke a disallowed tool."""


def is_tool_allowed(tool_name: str) -> bool:
    """Return True only if `tool_name` is explicitly on the read-only allowlist."""
    if not isinstance(tool_name, str) or not tool_name:
        return False
    if tool_name != tool_name.strip():
        return False
    if _FORBIDDEN_ACTION_RE.search(tool_name):
        return False
    return tool_name in ALLOWED_READ_ONLY_TOOLS


def assert_tool_allowed(tool_name: str) -> str:
    """Raise PolicyViolationError if `tool_name` is not an allowlisted read-only tool."""
    if not is_tool_allowed(tool_name):
        raise PolicyViolationError(
            f"Tool '{tool_name}' is blocked by policy ({READ_ONLY_MODE_LABEL})"
        )
    return tool_name


class ToolPolicy:
    """
    Explicit allowlist guard enforcing read-only investigation boundaries.

    No write, deploy, restart, shell execution, file modification, or
    infrastructure mutation tool may be registered or exposed to an LLM.
    """

    mode: str = "read_only"
    remediation_execution_enabled: bool = False

    def __init__(self) -> None:
        self.allowed_tools: frozenset[str] = ALLOWED_READ_ONLY_TOOLS
        self.blocked_attempts: list[dict[str, str]] = []

    def authorize_tool(self, tool_name: str, source: str = "unknown") -> str:
        """Authorize a tool call or record and reject disallowed attempts."""
        if not is_tool_allowed(tool_name):
            safe_name = str(tool_name)[:80] if tool_name is not None else "None"
            safe_source = str(source)[:64]
            self.blocked_attempts.append(
                {
                    "tool_name": safe_name,
                    "source": safe_source,
                    "reason": "not_in_read_only_allowlist",
                }
            )
            raise PolicyViolationError(
                f"Tool '{safe_name}' is blocked by policy ({READ_ONLY_MODE_LABEL})"
            )
        return tool_name

    def filter_exposed_tools(
        self,
        tool_registry: dict[str, Callable[..., Any]],
    ) -> dict[str, Callable[..., Any]]:
        """Return only explicitly allowlisted read-only tools safe to expose."""
        exposed: dict[str, Callable[..., Any]] = {}
        for name, func in tool_registry.items():
            if is_tool_allowed(name):
                exposed[name] = func
            else:
                self.blocked_attempts.append(
                    {
                        "tool_name": str(name)[:80],
                        "source": "tool_exposure_filter",
                        "reason": "excluded_from_llm_tools",
                    }
                )
        return exposed

    def status(self) -> dict[str, Any]:
        """Return a structured summary of the enforced read-only policy."""
        return {
            "mode": self.mode,
            "label": READ_ONLY_MODE_LABEL,
            "remediation_execution_enabled": self.remediation_execution_enabled,
            "allowed_tools": sorted(self.allowed_tools),
            "blocked_attempt_count": len(self.blocked_attempts),
        }
