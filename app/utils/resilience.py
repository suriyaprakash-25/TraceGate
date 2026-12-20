import threading
import time
from collections.abc import Callable
from typing import Any

from app.utils.constants import (
    DEFAULT_CIRCUIT_FAILURE_THRESHOLD,
    DEFAULT_CIRCUIT_RECOVERY_SECONDS,
)


class CircuitBreaker:
    """
    Thread-safe circuit breaker (`closed` -> `open` -> `half_open`).

    Prevents repeated blocking calls to a failing external LLM provider,
    forcing fast deterministic fallback until recovery time elapses.
    """

    def __init__(
        self,
        failure_threshold: int = DEFAULT_CIRCUIT_FAILURE_THRESHOLD,
        recovery_seconds: float = DEFAULT_CIRCUIT_RECOVERY_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.failure_threshold = max(1, failure_threshold)
        self.recovery_seconds = max(0.0, recovery_seconds)
        self._clock = clock
        self._lock = threading.Lock()
        self._state = "closed"
        self._failure_count = 0
        self._opened_at: float | None = None

    @property
    def state(self) -> str:
        with self._lock:
            if (
                self._state == "open"
                and self._opened_at is not None
                and self._clock() - self._opened_at >= self.recovery_seconds
            ):
                self._state = "half_open"
            return self._state

    def allow_request(self) -> bool:
        return self.state != "open"

    def record_success(self) -> None:
        with self._lock:
            self._state = "closed"
            self._failure_count = 0
            self._opened_at = None

    def record_failure(self) -> None:
        with self._lock:
            self._failure_count += 1
            if self._failure_count >= self.failure_threshold:
                self._state = "open"
                self._opened_at = self._clock()

    def reset(self) -> None:
        with self._lock:
            self._state = "closed"
            self._failure_count = 0
            self._opened_at = None

    def snapshot(self) -> dict[str, Any]:
        current = self.state
        with self._lock:
            return {
                "state": current,
                "failure_count": self._failure_count,
                "failure_threshold": self.failure_threshold,
                "recovery_seconds": self.recovery_seconds,
            }


class InvestigationEventBus:
    """
    Lightweight Observer-pattern event bus for non-blocking stage notifications.

    Observer errors are isolated so telemetry sinks can never break investigations.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subscribers: list[Callable[[dict[str, Any]], None]] = []
        self.observer_errors: int = 0

    def subscribe(self, callback: Callable[[dict[str, Any]], None]) -> None:
        with self._lock:
            if callback not in self._subscribers:
                self._subscribers.append(callback)

    def unsubscribe(self, callback: Callable[[dict[str, Any]], None]) -> None:
        with self._lock:
            if callback in self._subscribers:
                self._subscribers.remove(callback)

    def emit(self, event: dict[str, Any]) -> None:
        with self._lock:
            callbacks = list(self._subscribers)
        for callback in callbacks:
            try:
                callback(dict(event))
            except Exception:  # noqa: BLE001 - isolate failing telemetry observers
                with self._lock:
                    self.observer_errors += 1
