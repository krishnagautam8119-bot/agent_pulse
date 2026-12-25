from .cloud import authorize, standalone
import asyncio
import time
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from . import codex, providers
from .store import Event, now
from pydantic import BaseModel, Field


class Task(BaseModel):
    task: str = Field(min_length=1, max_length=12000)


def routes(telemetry, slug):
    is_codex = slug == "codex"
    name = "Codex" if is_codex else providers.PROVIDERS[slug][0]
    agent = "openai-codex" if is_codex else slug
    def configuration():
        return codex.configuration() if is_codex else providers.configuration(slug)


    router = APIRouter(prefix="/api/"+slug)
    lock = asyncio.Lock() if is_codex else providers.LOCKS[slug]

    @router.get("/health")
    async def health():
        authorize(slug, False)
        return {"status": configuration(), "busy": lock.locked(), "model": "CLI default" if is_codex else providers.model_for(slug)}

    @router.post("/launch")
    async def launch(body: Task):
        if not body.task.strip():
            raise HTTPException(422, "Enter a task.")
        authorize(slug, False)
        if configuration() != "Configured":
            raise HTTPException(503, configuration())
        if lock.locked():
            raise HTTPException(409, name+" is already running.")
        authorize(slug)
        async with lock:
            trace = slug+"-" + uuid4().hex

            async def record(kind, status, **fields):
                metadata = {"label": name+" task", "agent_name": name}
                if kind == "finish" and not error and not standalone():
                    metadata["output"] = answer
                await telemetry(Event(event_id=uuid4().hex, trace_id=trace, workflow_id=trace,
                                      span_id=trace if kind != "workflow" else trace+"-end",
                                      agent_id=agent, event_type=kind, status=status,
                                      timestamp=now(), metadata=metadata,
                                      **fields))

            start = time.monotonic()
            await record("start", "running")
            answer, inputs, outputs, error = "", 0, 0, name+" interrupted."
            try:
                task = body.task.strip()
                run = codex.execute(task) if is_codex else providers.execute(slug, task)
                answer, inputs, outputs = await asyncio.wait_for(run, 185)
                error = None
            except providers.ProviderError as exc:
                error = name+" · "+str(exc)
            except asyncio.TimeoutError:
                error = name+" timed out."
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                error = name+" failed. Check configuration and provider response."
            finally:
                duration = round((time.monotonic() - start) * 1000)
                status = "failed" if error else "success"
                await record("finish", status, duration_ms=duration, input_tokens=inputs,
                             output_tokens=outputs, error_message=error)
                await record("workflow", status)
            if error:
                raise HTTPException(502, error + " Trace " + trace)
            return dict(trace=trace, answer=answer, inputs=inputs, outputs=outputs, ms=duration)

    return router
