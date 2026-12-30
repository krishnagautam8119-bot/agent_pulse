"""Opt-in tracing for ordinary Python functions and coroutines."""
import asyncio
import inspect
import logging
import time
from contextvars import ContextVar
from functools import wraps
from uuid import uuid4

from .client import Client


class Monitor:
    def __init__(self, client: Client):
        self.client = client
        self._scope = ContextVar("tracevilo_scope", default=None)

    def _emit(self, fields, kind, status, **extra):
        try:
            event = self.client.event(**fields, event_type=kind, status=status, **extra)
            if not self.client.send(event):
                logging.getLogger(__name__).warning("Telemetry not accepted")
        except Exception:
            logging.getLogger(__name__).warning("Telemetry unavailable")

    def _begin(self, name):
        parent = self._scope.get()
        run = parent[0] if parent else uuid4().hex
        span = uuid4().hex
        fields = dict(trace_id=run, workflow_id=run, span_id=span, agent_id=name,
                      parent_span_id=parent[1] if parent else None)
        return fields, self._scope.set((run, span))

    def _end(self, fields, start, failure):
        elapsed = min(86400000, int((time.monotonic() - start) * 1000))
        status = "failed" if failure else "success"
        extra = {}
        if failure:
            extra = dict(error_message="Step did not complete",
                         metadata={"category": failure})
        self._emit(fields, "finish", status, duration_ms=elapsed, **extra)
        if fields["parent_span_id"] is None:
            self._emit(fields, "workflow", status)

    def __call__(self, func):
        if inspect.isgeneratorfunction(func) or inspect.isasyncgenfunction(func):
            raise TypeError("Wrap the consumer of a stream, not its generator")
        name = func.__name__[:128]

        @wraps(func)
        def sync(*args, **kwargs):
            fields, token = self._begin(name)
            try:
                self._emit(fields, "start", "running")
                start, failure = time.monotonic(), "execution"
                try:
                    result = func(*args, **kwargs)
                    failure = None
                    return result
                except TimeoutError:
                    failure = "timeout"
                    raise
                finally:
                    self._end(fields, start, failure)
            finally:
                self._scope.reset(token)

        @wraps(func)
        async def asynchronous(*args, **kwargs):
            fields, token = self._begin(name)
            try:
                await asyncio.to_thread(self._emit, fields, "start", "running")
                start, failure = time.monotonic(), "execution"
                try:
                    result = await func(*args, **kwargs)
                    failure = None
                    return result
                except TimeoutError:
                    failure = "timeout"
                    raise
                finally:
                    await asyncio.to_thread(self._end, fields, start, failure)
            finally:
                self._scope.reset(token)

        return asynchronous if inspect.iscoroutinefunction(func) else sync
