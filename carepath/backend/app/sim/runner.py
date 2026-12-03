"""Background loop: while the clock is playing, advance it once a real second."""

from __future__ import annotations

import asyncio
import logging

log = logging.getLogger("rsim.runner")


class SimRunner:
    def __init__(self, engine, interval_seconds: float = 1.0):
        self.engine = engine
        self.interval = interval_seconds
        self._task: asyncio.Task | None = None

    async def _loop(self) -> None:
        while True:
            await asyncio.sleep(self.interval)
            try:
                await asyncio.to_thread(self.engine.tick)
            except Exception:  # keep the clock alive, but record the failure
                log.exception("Simulation tick failed")

    def start(self) -> None:
        if self._task is None:
            self._task = asyncio.get_running_loop().create_task(self._loop())

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
