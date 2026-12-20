"""Shared domain constants replacing duplicated magic values across SelfHeal AI."""

# Bundle & upload safety limits
MAX_MANIFEST_BYTES = 1024 * 1024           # 1 MB
MAX_SOURCE_BYTES = 5 * 1024 * 1024         # 5 MB
MAX_UPLOAD_BYTES = 10 * 1024 * 1024        # 10 MB
MAX_ZIP_MEMBERS = 20

# Source & extension allowlists
ALLOWED_SOURCE_TYPES: tuple[str, ...] = (
    "logs",
    "metrics",
    "execution_history",
    "configuration",
    "changes",
    "dependencies",
    "code",
    "past_incidents",
)
ALLOWED_BUNDLE_EXTENSIONS: frozenset[str] = frozenset({".json", ".jsonl", ".txt"})

# Structured event classification sets
FAILURE_LOG_LEVELS: frozenset[str] = frozenset({"ERROR", "CRITICAL", "FATAL"})
WARNING_LOG_LEVELS: frozenset[str] = frozenset({"WARN", "WARNING"})
FAILED_RUN_STATUSES: frozenset[str] = frozenset({"FAILED", "ERROR", "TIMEOUT", "ABORTED"})
HEALTHY_RUN_STATUSES: frozenset[str] = frozenset({"SUCCESS", "SUCCEEDED", "COMPLETED", "HEALTHY"})
UNHEALTHY_DEP_STATUSES: frozenset[str] = frozenset(
    {"DEGRADED", "DOWN", "UNHEALTHY", "FAILED", "TIMEOUT", "RATE_LIMITED"}
)
HEALTHY_DEP_STATUSES: frozenset[str] = frozenset({"HEALTHY", "OK", "UP", "NORMAL"})
FAILURE_METRIC_TOKENS: tuple[str, ...] = (
    "failure",
    "failed",
    "error",
    "fault",
    "exception",
    "timeout",
)

# Classification & LLM defaults
DEFAULT_MAX_SIGNAL_AGE_HOURS = 24.0
DEFAULT_LLM_TIMEOUT_SECONDS = 20.0
DEFAULT_LLM_MAX_RETRIES = 2
DEFAULT_CIRCUIT_FAILURE_THRESHOLD = 3
DEFAULT_CIRCUIT_RECOVERY_SECONDS = 30.0

# Confidence rubric weights & safety caps
CONF_WEIGHT_QUALITY_FULL = 0.25
CONF_WEIGHT_QUALITY_PARTIAL = 0.15
CONF_WEIGHT_CORROB_3PLUS = 0.25
CONF_WEIGHT_CORROB_2 = 0.18
CONF_WEIGHT_CORROB_1 = 0.08
CONF_WEIGHT_CAUSAL_STRONG = 0.25
CONF_WEIGHT_CAUSAL_CORRELATIONAL = 0.12
CONF_WEIGHT_TIMELINE_ORDERED = 0.15
CONF_WEIGHT_TIMELINE_PARTIAL = 0.05
CONF_PENALTY_CONTRADICTION_UNIT = 0.25
CONF_PENALTY_CONTRADICTION_MAX = 0.40
CONF_PENALTY_MISSING_UNIT = 0.05
CONF_PENALTY_MISSING_MAX = 0.20
CONF_CAP_CONFLICTING = 0.30
CONF_CAP_SYMPTOM_ONLY = 0.35
CONF_CAP_CORRELATIONAL = 0.65
CONF_THRESHOLD_MEDIUM = 0.40
CONF_THRESHOLD_HIGH = 0.70

# Cache & pagination defaults
DEFAULT_CACHE_MAX_ENTRIES = 128
DEFAULT_CACHE_TTL_SECONDS = 300.0
DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 500
