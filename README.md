# LIMI Hotel pilot

A greenfield hotel pilot with three rooms across two floors. It runs in Docker Compose with synthetic guests, simulated room devices and local Bifrost-style grants.

Start with the [founder handoff](docs/founder-review.md), [architecture and first-site coverage](dashboard/operations-architecture.md), and [role contract](docs/role-architecture.md). The [pilot index](docs/index.md) links the technical diagrams, commissioning guides and verification record. [AGENTS.md](AGENTS.md) has a copy-paste setup prompt and pointers to the model's inputs, tools and role policies.

## Try one cook across two hotels

Use Node 24 and npm on the Docker host for the local shadcn-vue build. Start the two-hotel Docker workspace with `python3 scripts/staff-workspace.py up` after configuring the reviewer key as described below. Open [Hotel A](http://localhost:18871/hotel/guest?property=london-demo-hotel-a) and [Hotel B](http://localhost:18871/hotel/guest?property=london-demo-hotel-b) in separate tabs. This single command launches both desks and the shared dashboard. Skip the older London and standalone identity launchers when using this workspace.

Choose **Walkthrough** in the upper right of the workspace. **Fill example** populates editable test fields. Use the [shared staff walkthrough](docs/shared-staff.md) to link a named staff passkey to independent properties, receive both room 201 orders, revoke one grant and confirm delivery at the other. This is the named alternative to the older shared kitchen rehearsal below.

## Run the London walkthrough

Clone the repository. Use macOS with Docker Desktop or Linux with Docker Engine and Compose v2.24.4 or later. Install Git, Python 3, `jq`, and `curl`. Start Docker and make sure it can pull the public images and npm packages. Use your own OpenAI API project key with billing and access to `gpt-4.1-mini`. Save the key in an owner-readable file outside the checkout. The launcher prepares a copy inside the owner-only, Git-ignored local state directory for its read-only container mount.

```sh
git clone https://github.com/starbvuks/limi-hotel.git
cd limi-hotel
export HOTEL_OPENAI_KEY_FILE="/absolute/path/to/your/openai-key-file"
HOTEL_SECURE_STATION=a bash scripts/secure-desk.sh up
HOTEL_SECURE_STATION=b bash scripts/secure-desk.sh up
bash scripts/london-kitchen.sh up
```

Open the guest views for [Hotel A](http://127.0.0.1:18821/hotel/guest) and [Hotel B](http://127.0.0.1:18822/hotel/guest). Check into Room 201 in each hotel and request one fruit plate in A and still water in B. Watch the automatic reviewer in **Live workflows**. Claim and complete both orders in the [shared kitchen](http://127.0.0.1:18823/hotel/kitchen), then return to each guest view to see its own completion. Each hotel has three rooms across two floors and its own PostgreSQL-backed queue. The [London demo guide](docs/london-demo.md) covers property isolation, topology and setup.

Run `bash scripts/london-kitchen.sh stop`, then run `HOTEL_SECURE_STATION=a bash scripts/secure-desk.sh stop` and repeat with `b` to stop both stations and keep the rehearsal history. The stock FlowFuse dashboard is local and uses synthetic stays and test staff identities. The device profile is separate.

## Named staff and guest registration

Run `bash scripts/identity-desk.sh up` on the Docker host. Open the [named desk](http://localhost:18861/hotel/guest), select **Set up desk**, and follow the [browser walkthrough](docs/named-identity.md) to register guests and staff with passkeys, watch automatic dispatch on the task board, complete a request and check out.

## Two-floor shift rehearsal

Start the isolated rehearsal with `bash scripts/shifts.sh up`. Open the [Guest dashboard](http://127.0.0.1:18780/hotel/guest) and follow the [self-test and founder walkthrough](docs/shift-rehearsal.md). Run `bash scripts/shifts.sh demo` for the full two-room API and outage replay when the browser rehearsal is idle. The rehearsal has its own Compose project, volumes, grants and loopback ports.

## Start and replay the pilot

Run from this directory with Python 3, Docker Engine and Compose.

```sh
bash scripts/start-pilot.sh
python3 scripts/demo.py
docker compose stop
```

The demo consumes a one-time stay invitation, submits and deduplicates a towel request, exercises the reviewer and staff roles, queues a room action with its worker stopped, replaces the worker, replays status, and checks out. It keeps the event history in the pilot volume. Each run uses a new synthetic stay. The scripts never print the guest or staff credentials.

The API binds only to loopback on the host. Set `PILOT_PORT` if 18777 is taken. The pilot bridge uses `10.247.201.0/28` by default. Override `PILOT_SUBNET` with a verified free CIDR before creating the bridge if it overlaps the target network. Use an isolated property host or VM for any actual deployment.

## Browser dashboard

The optional dashboard uses standard [FlowFuse Dashboard](https://dashboard.flowfuse.com/) widgets on [Node-RED](https://nodered.org/). Its saved flow calls the pilot API. The three views share one synthetic test stay, so use it as one tester on this Mac.

```sh
bash scripts/start-pilot.sh
docker compose --profile ui up -d --build --wait dashboard
```

1. Open [Guest](http://127.0.0.1:18778/hotel/guest), check in and request towels.
2. Open [Review](http://127.0.0.1:18778/hotel/review) and dispatch the request.
3. Open [Housekeeping](http://127.0.0.1:18778/hotel/housekeeping), claim the job and complete it.
4. Return to **Guest** to see **Completed**. Try the simulated lamp and check out when finished.

Stop the pilot with `docker compose --profile ui stop`. Compose preserves the event history when stopped.

## Optional Home Assistant container

Validate the config using Home Assistant Core. The supplied defaults use a pinned Home Assistant 2026.11.2 image and stock template integrations.

```sh
docker compose --profile ha run --rm --no-deps home-assistant python -m homeassistant --script check_config -c /config
docker compose --profile ha up -d home-assistant
```

Connect to the isolated container on port 18123 of the loopback interface. Complete its separate onboarding and check the nine entities in **Developer tools → States**. Create areas with the manifest IDs and assign each entity in the entity registry. Entity area assignment is an onboarding action. The YAML defines the entities as soon as Home Assistant starts.

For a real adapter run, put a token from the isolated Home Assistant instance in the existing private `.pilot/ha.token` file through the local secret store or editor. Set `DEVICE_BACKEND=home-assistant` for Compose, then recreate the workers. The adapter only calls its manifest-bound light and reads its two scoped sensors. Confirm the command by reading the light entity state. Use a separate instance or room-scoped gateway credentials for real equipment. The optional HA profile needs to be included when stopping it.

```sh
DEVICE_BACKEND=home-assistant docker compose --profile ha up -d --force-recreate room-201 room-202 room-301
docker compose --profile ha stop
```

A simulated Home Assistant helper can report the same state for a long time. The adapter surfaces stale or unavailable measurements conservatively. A real site needs a configured reporting cadence and a **device observation timestamp** to distinguish a live unchanged signal from a failed sensor.

## Handoff

- [Home Assistant commissioning kit and security standard](docs/commissioning.md)
- [Secure pilot setup and rehearsal](docs/security-commissioning.md)
- [Start the secure two-floor desk and verify the release path](docs/verified-release.md#start-the-local-desk)
- [Founder review and commissioning gates](docs/founder-review.md)

- [Architecture and boundaries](docs/architecture.md)
- [GitHub and pilot host setup](docs/bootstrap.md)
- [Prepare a property from GitHub Actions](docs/github-property-workflow.md)
- [Native app contract](docs/native-contract.md)
- [Tool contracts and model training](docs/tool-training.md)
- [Local verification](docs/verification.md)

The production GitHub organization, site deployment and real physical device identifiers are commissioning inputs. The local permission adapter, device fixture and deterministic routing make those choices independent of the first pilot run.
