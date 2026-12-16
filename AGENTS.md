# LIMI Hotel coding agent handoff

## Set up the shared staff workspace

For one named person working at multiple hotels, use the [shared staff walkthrough](docs/shared-staff.md). Check `docker compose ls` first. If the matching workspace exists, run `python3 scripts/staff-workspace.py check` and use the existing desks when healthy. The dashboard build needs Node 24 and npm on the host. For a new workspace set `HOTEL_OPENAI_KEY_FILE` to the protected file path and run `python3 scripts/staff-workspace.py up`. This starts the two properties, their reviewers and one shared dashboard. Keep other rehearsals off unless specifically needed. Use `python3 scripts/staff-workspace.py stop` to park the workspace without removing volumes.

## Alternate London walkthrough with separate stations

Read the [README](README.md) and the [London walkthrough](docs/london-demo.md) first. Start from the repository root. Check that Docker is running and that Compose, Python 3, `jq`, and `curl` are available. The operator supplies an OpenAI API project key with access to `gpt-4.1-mini` in a protected file outside the checkout. Use its absolute path in `HOTEL_OPENAI_KEY_FILE`. Keep key contents out of the conversation, commands, logs and Git.

```sh
export HOTEL_OPENAI_KEY_FILE="/absolute/path/to/openai-key-file"
HOTEL_SECURE_STATION=a bash scripts/secure-desk.sh up
HOTEL_SECURE_STATION=b bash scripts/secure-desk.sh up
```

Start the shared kitchen with `bash scripts/london-kitchen.sh up`. Open each printed dashboard URL on the Docker host. Use a synthetic stay to request a fruit plate in Hotel A or still water in Hotel B. Follow the model's offered tools, selection, dispatch and staff completion in **Live workflows**. Confirm the guest sees completion. For the separate room lamp simulator, run `bash scripts/london-demo.sh a` and read back the simulated state. Report separately what started, what ran and what remains unverified. Stop the service desk with `HOTEL_SECURE_STATION=a bash scripts/secure-desk.sh stop` or select station `b`.

If the operator has no OpenAI key yet, use the scripted rehearsal with `bash scripts/shifts.sh up` and `bash scripts/shifts.sh demo` to verify shift coverage and room-worker recovery. Stop it with `bash scripts/shifts.sh stop`. The scripted rehearsal exercises manual review and the deterministic workflows.

## Find the architecture and runtime behavior

| Need | Canonical source |
| --- | --- |
| Architecture diagrams, stack and scale rules | [Documentation index](docs/index.md), [technical architecture](docs/technical-architecture.html), [property scale design](docs/property-scale-design.md) |
| Roles, workspace context and capabilities | [Role architecture](docs/role-architecture.md), [role registry](config/roles.json), [workspace policy](config/workspaces.json), [tool contracts](config/tools.json) |
| Model inputs and tool descriptions | [Reviewer code](agent_review.py), [request service catalogue](config/request-routing.json), [tool instrumentation](docs/tool-training.md) |
| Workflow, device state, and persistence | [Harness](pilot.py), [room worker](worker.py), [PostgreSQL access](database.py), [container topology](compose.yaml) |
| Security, commissioning and release | [First-property checklist](docs/first-property.md), [commissioning guide](docs/commissioning.md), [release and promotion](docs/verified-release.md), [verification record](docs/verification.md) |

The Reviewer Agent is the pilot's model-backed role. Its choices are defined by the current case context, service catalogue and JSON-schema tools in `agent_review.py`. The harness validates the result, owns dispatch and commits durable state. The other roles are deterministic workflows, adapters or human operators as listed in the registry. Keep those boundaries, property and room scopes, and checkout revocation intact. Model inputs derive from typed context and tool contracts.

The local walkthrough uses synthetic stays, simulator grants and devices, PostgreSQL and the stock Node-RED/FlowFuse interface. Real Bifrost, PMS, staff identity and Home Assistant equipment require site commissioning. Run setup with the loopback bindings and synthetic fixtures. Leave shared infrastructure, external rollout, live credentials and hardware pairing for separately authorized work.

## Copy this prompt into a coding agent

> Read `AGENTS.md`, the README, shared staff walkthrough and role architecture. Use the shared Docker workspace with my local OpenAI key file. Verify both property desks, then show how one cook can claim both orders, lose access to one hotel and complete the other order. Keep the separate room-light simulator available if already running. Give me the dashboard URLs, the exact commands used, and any missing prerequisites. For site planning, use the first-property checklist and call out which integrations are still simulated. Keep setup local and use synthetic stays.
