"""Submit OpenAI tool proposals over the dedicated property review interface."""
import json
import logging
import os
from time import sleep
from urllib.error import HTTPError
from urllib.request import Request

import agent_review
from security.transport import client_opener


def main():
    client = client_opener()
    port = os.getenv("HOTEL_LOCAL_HARNESS_PORT")
    endpoint = f"https://127.0.0.1:{int(port)}" if port else "https://harness:8777"

    def call(action, payload):
        request = Request(endpoint + "/internal/review/" + action,
                          json.dumps(payload).encode(), {"Content-Type": "application/json"})
        with client.open(request, timeout=5) as response:
            return json.load(response)

    while True:
        sleep(1)
        try:
            case = call("claim", {})
            if not case:
                continue
            tool, value = (agent_review.propose(case["message"], case["services"], case["tools"])
                           if case["tools"] else (None, case["trace"]["issue"]))
            call("finish", {"id": case["id"], "lease": case["lease"], "tool": tool, "value": value})
        except HTTPError as error:
            logging.warning("Review interface returned HTTP %s", error.code)
        except (OSError, ValueError):
            logging.warning("Review interface unavailable")


if __name__ == "__main__":
    main()
