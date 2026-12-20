from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from typing import Any


class AsyncInvestigationDispatcher:
    """
    Bounded in-process thread-pool dispatcher for off-path / batch investigations.

    Provides genuine asynchronous execution for local/single-node deployments
    without introducing external broker dependencies. For distributed deployments,
    swap this behind the same interface for SQS/PubSub/Kafka workers.
    """

    def __init__(self, max_workers: int = 4) -> None:
        if max_workers < 1:
            raise ValueError("max_workers must be >= 1")
        self._max_workers = max_workers
        self._executor = ThreadPoolExecutor(max_workers=max_workers)

    def submit(
        self,
        runner: Callable[..., dict[str, Any]],
        /,
        *args: Any,
        **kwargs: Any,
    ) -> Future[dict[str, Any]]:
        return self._executor.submit(runner, *args, **kwargs)

    def shutdown(self, wait: bool = True) -> None:
        self._executor.shutdown(wait=wait)

    def __enter__(self) -> "AsyncInvestigationDispatcher":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.shutdown(wait=True)
