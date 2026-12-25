"""Operator-approved model plans for the six-stage managed runner.

Persist model IDs, never credentials. A plan is immutable across selective retries.
The existing local_runs.model column stores a canonical plan; legacy local tags
remain valid and require no database migration.
"""
import json
import os

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal

from . import cloud, providers
from .store import AGENTS

CLOUD_PROVIDERS = ("gemini", "claude", "grok")
PREFIX = "workflow-plan:v1:"


class ModelChoice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider: Literal["ollama", "gemini", "claude", "grok"]
    model: str = Field(min_length=1, max_length=128)


def enabled():
    # Existing single-task provider permissions do not grant authorization for
    # six billable requests. Operators must opt into managed cloud execution.
    return os.getenv("AGENTPULSE_MANAGED_CLOUD") == "1"


def models(provider, local_model):
    if provider == "ollama":
        return [local_model]
    if provider not in CLOUD_PROVIDERS or not enabled():
        return []
    if providers.configuration(provider) != "Configured":
        return []
    default = providers.model_for(provider)
    configured = os.getenv(provider.upper() + "_WORKFLOW_MODELS", "")
    return list(dict.fromkeys([default] + [
        model.strip() for model in configured.split(",") if model.strip()
    ]))


def catalog(local_model, local_ready):
    choices = []
    for provider in ("ollama", *CLOUD_PROVIDERS):
        try:
            cloud.authorize(provider, False)
        except HTTPException:
            continue
        if provider == "ollama" and not local_ready:
            continue
        for model in models(provider, local_model):
            choices.append({"provider": provider, "model": model})
    return choices


def default_plan(local_model):
    return {role: {"provider": "ollama", "model": local_model} for role in AGENTS}


def validate_plan(plan, local_model, *, cloud_acknowledged=False):
    if set(plan) != set(AGENTS):
        raise HTTPException(422, "Select a provider and model for all six agents.")
    checked = {}
    for role in AGENTS:
        choice = ModelChoice.model_validate(plan[role]).model_dump()
        provider = choice["provider"]
        cloud.authorize(provider, False)
        if choice["model"] not in models(provider, local_model):
            raise HTTPException(422, "Selected model is not enabled for managed workflows.")
        checked[role] = choice
    if any(c["provider"] != "ollama" for c in checked.values()) and not cloud_acknowledged:
        raise HTTPException(422, "Confirm that cloud model calls may incur provider charges.")
    return checked


def encode(plan):
    if all(choice == next(iter(plan.values())) for choice in plan.values()):
        first = next(iter(plan.values()))
        if first["provider"] == "ollama":
            return first["model"]
    return PREFIX + json.dumps(plan, sort_keys=True, separators=(",", ":"))


def decode(stored):
    if stored.startswith(PREFIX):
        return json.loads(stored[len(PREFIX):])
    return default_plan(stored)


def provider_for(plan):
    return next((c["provider"] for c in plan.values() if c["provider"] != "ollama"), "ollama")
