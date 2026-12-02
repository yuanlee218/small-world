"""The only place that talks to the LLM. Always server-side, via OpenRouter."""

import json
import logging

import requests
from django.conf import settings

API_URL = "https://openrouter.ai/api/v1/chat/completions"
logger = logging.getLogger(__name__)


class LLMError(Exception):
    """The model could not be reached or returned something unusable."""


def is_configured():
    return bool(settings.OPENROUTER_API_KEY.strip())


def complete_json(system, user, schema_name, schema, max_tokens=1200, timeout=(5, 25)):
    """Ask for one JSON object matching `schema`. Raises LLMError on any failure."""
    if not is_configured():
        raise LLMError("OPENROUTER_API_KEY is not set.")
    payload = {
        "model": settings.OPENROUTER_MODEL,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0,
        "max_tokens": max_tokens,
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": schema_name, "strict": True, "schema": schema},
        },
        # zdr: use only endpoints that keep no copy of the request. Private
        # answers are sent for tagging too, so nothing should be retained.
        "provider": {"require_parameters": True, "zdr": True},
    }
    try:
        response = requests.post(
            API_URL,
            headers={
                "Authorization": f"Bearer {settings.OPENROUTER_API_KEY.strip()}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=timeout,
        )
        response.raise_for_status()
        data = response.json()
        choice = data["choices"][0]
        if choice.get("finish_reason") != "stop":
            raise LLMError("The model did not finish its answer.")
        result = json.loads(choice["message"]["content"])
    except LLMError:
        raise
    except requests.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else "unknown"
        logger.warning("OpenRouter HTTP %s for %s", status, schema_name)
        raise LLMError(f"OpenRouter HTTP {status}.") from None
    except requests.RequestException as exc:
        logger.warning("OpenRouter unreachable for %s: %s", schema_name, type(exc).__name__)
        raise LLMError("Could not reach OpenRouter.") from None
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        logger.warning("OpenRouter returned an unexpected response for %s", schema_name)
        raise LLMError("Unexpected response from OpenRouter.") from None
    if not isinstance(result, dict):
        raise LLMError("The model did not return a JSON object.")
    return result
