"""Model boundary for the local guest workspace. No credentials cross this boundary."""

import json
import os
from urllib.error import URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


URL = os.getenv("PILOT_AGENT_URL")
MODEL = os.getenv("PILOT_AGENT_MODEL")
TIMEOUT = 12
FUNCTION = "submit_towel_request"


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def propose(message, quantity_schema):
    body = {
        "model": MODEL,
        "messages": [{"role": "user", "content": message}],
        "tools": [{
            "type": "function",
            "function": {
                "name": FUNCTION,
                "description": (
                    "File an explicit towel delivery request for the requesting guest's own current stay. "
                    "Use only for a request to deliver towels now. Supply the requested count, or one "
                    "for an unquantified request. For other rooms, other services, questions, cancellations, "
                    "or mixed requests, do not call this function."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {"quantity": quantity_schema},
                    "required": ["quantity"],
                    "additionalProperties": False,
                },
            },
        }],
        "temperature": 0,
        "tool_choice": "auto",
        "max_tokens": 160,
        "stream": False,
    }
    try:
        request = Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
        with build_opener(ProxyHandler({}), NoRedirects()).open(request, timeout=TIMEOUT) as response:
            result = json.loads(response.read(65536))
    except (URLError, OSError):
        return "model_unavailable", None
    except ValueError:
        return "invalid_model_reply", None

    try:
        calls = result["choices"][0]["message"].get("tool_calls") or []
        if not calls:
            return "no_supported_tool", None
        if len(calls) != 1 or calls[0]["function"]["name"] != FUNCTION:
            return "tool_not_allowed", None
        args = json.loads(calls[0]["function"]["arguments"])
    except (AttributeError, IndexError, KeyError, TypeError, ValueError):
        return "invalid_model_reply", None
    if not isinstance(args, dict) or set(args) != {"quantity"} or type(args["quantity"]) is not int:
        return "invalid_arguments", None
    quantity = args["quantity"]
    if not quantity_schema["minimum"] <= quantity <= quantity_schema["maximum"]:
        return "invalid_arguments", None
    return "tool_selected", quantity
