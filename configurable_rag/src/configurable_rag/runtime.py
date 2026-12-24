"""Opt-in fixed worker pool: each worker owns and reuses its clients."""

from __future__ import annotations

import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable

from .config import Config
from .errors import Busy
from .pipeline import Rag
from .tracking import TrackingStore


class Runtime:
    def __init__(self, config: Config, base: Path, tracking: TrackingStore | None = None) -> None:
        self.config, self.base, self.tracking = config, base, tracking
        size = config.api.concurrency.max_requests
        self.slots = threading.BoundedSemaphore(size)
        self.executor = ThreadPoolExecutor(max_workers=size, thread_name_prefix="rag")
        self.local = threading.local()
        self.clients: list[Rag] = []
        self.lock = threading.Lock()
        self.closed = False

    async def run(self, operation: Callable[[Rag], Any]) -> Any:
        with self.lock:
            if self.closed or not self.slots.acquire(blocking=False):
                raise Busy("Request capacity reached; retry later")

            def work() -> Any:
                try:
                    if not hasattr(self.local, "rag"):
                        self.local.rag = Rag(self.config, self.base, tracking=self.tracking)
                        with self.lock:
                            self.clients.append(self.local.rag)
                    return operation(self.local.rag)
                finally:
                    self.slots.release()

            try:
                future = self.executor.submit(work)
            except BaseException:
                self.slots.release()
                raise
        # Cancellation of the HTTP waiter must not free capacity while work still runs.
        return await asyncio.shield(asyncio.wrap_future(future))

    def close(self) -> None:
        with self.lock:
            self.closed = True
        self.executor.shutdown(wait=True)
        for rag in self.clients:
            rag.close()
