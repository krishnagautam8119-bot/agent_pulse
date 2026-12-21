"""Fixed provider endpoints. Keys and model choices stay on the server."""
import os
import httpx

# name, credential, endpoint, default model (effort for Perplexity)
PROVIDERS = {
    "gemini": ("Gemini", "GEMINI_API_KEY", "https://generativelanguage.googleapis.com/v1beta/interactions", "gemini-helium"),
    "claude": ("Claude", "ANTHROPIC_API_KEY", "https://api.anthropic.com/v1/messages", "claude-sonnet-4-6"),
    "perplexity": ("Perplexity", "PERPLEXITY_API_KEY", "https://api.perplexity.ai/v1/agent", "fast"),
    "grok": ("Grok", "XAI_API_KEY", "https://api.grok.com/v1/responses", "grok-4.7"),
}


class ProviderError(Exception):
    """Only include messages safe for the dashboard."""


def model_for(slug):
    option = "PERPLEXITY_EFFORT" if slug == "perplexity" else slug.upper()+"_MODEL"
    return os.getenv(option) or PROVIDERS[slug][3]


def configuration(slug):
    key = PROVIDERS[slug][1]
    if not os.getenv(key, "").strip():
        return f"Set {key} on the backend and restart."
    return "Configured"


def request_data(slug, task):
    _, variable, endpoint, _ = PROVIDERS[slug]
    key = os.environ[variable].strip()
    model = model_for(slug)
    if slug == "claude":
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
        body = {"model": model, "max_tokens": 4096, "messages": [{"role": "user", "content": task}]}
    elif slug == "gemini":
        headers = {"x-goog-api-key": key, "Api-Revision": "2026-05-20"}
        body = {"model": model, "input": task, "store": False}
    else:
        headers = {"Authorization": "Bearer "+key}
        body = {"input": task}
        if slug == "perplexity":
            body["effort"] = model
        else:
            body.update(model=model, store=False, max_output_tokens=4096)
    return endpoint, headers, body


def parse(slug, data):
    if data.get("status", "completed") != "completed" or data.get("stop_reason") in ("max_tokens", "refusal"):
        raise ProviderError("Incomplete or declined response. Try a shorter or different task.")
    usage = data.get("usage") or {}
    if slug == "claude":
        parts = data["content"]
    elif slug == "gemini":
        parts = [p for step in data["steps"] if step["type"] == "model_output" for p in step["content"]]
    else:
        parts = [p for item in data["output"] if item["type"] == "message" for p in item["content"]]
    answer = "\n".join(p["text"] for p in parts if p.get("type") in ("text", "output_text")).strip()
    if not answer:
        raise ProviderError("No text returned. Check model access or try a different task.")

    def count(direction, alias):
        for field in (direction+"_tokens", "total_"+direction+"_tokens", alias):
            value = usage.get(field)
            if type(value) is int and 0 <= value <= 10**9:
                return value
        return 0
    return answer, count("input", "prompt_tokens"), count("output", "completion_tokens")


async def execute(slug, task):
    url, headers, body = request_data(slug, task)
    try:
        async with httpx.AsyncClient(timeout=150, trust_env=False) as client:
            response = await client.post(url, headers=headers, json=body)
    except httpx.TimeoutException:
        raise ProviderError("Provider timed out.") from None
    except httpx.HTTPError:
        raise ProviderError("Could not reach provider.") from None
    if not response.is_success:
        reason = {401: "Check API key.", 403: "Check model access.", 429: "Check quota or rate limit.",
                  400: "Check model and request settings.", 404: "Check model availability."}
        raise ProviderError(f"HTTP {response.status_code}. "+reason.get(response.status_code, "Provider request failed."))
    return parse(slug, response.json())
