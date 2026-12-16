# GitHub and host bootstrap

## Inputs to confirm

1. Private GitHub organization, installation owner and permission to create five private repositories and one private Projects board.
2. Pilot Linux host or VM and floor subnet. Use Docker Engine and Compose on an isolated node with space for the images and persistent volumes, approved outbound registry access, backups, time synchronization and loopback access. Start with 2 vCPU, 4 GiB RAM and 10 GiB free as pilot planning inputs, then size from instrumented workload.
3. Home Assistant deployment owner, Bifrost integration owner, native app owner and check-in or PMS authority. Confirm the real rooms, accepted entity bindings, access method and device telemetry cadence before pairing equipment.
4. Housekeeping shift/coverage mapping, service deadline and escalation recipients. Both sample floor queues use reviewer dispatch and a default 15-minute deadline. The isolated shift rehearsal uses a 45-second deadline.

The scheduled local scaffold uses only the supplied fixtures. The steps below are for after a GitHub organization and host have been authorized.

## Repository map

| GitHub name | Local source | Content |
| --- | --- | --- |
| `limi-hotel` | Scaffold root | Runtime, versioned contracts, Compose, CI, rollout scripts, and coordination policy |
| `limi-hotel-room-template` | `room-template/` | Private starting template and room validation |
| `limi-hotel-room-201` | `rooms/201/` | Room 201 manifest, issue form and room workflow |
| `limi-hotel-room-202` | `rooms/202/` | Room 202 manifest, issue form and room workflow |
| `limi-hotel-room-301` | `rooms/301/` | Floor 03 room manifest, issue form and room workflow |

```text
limi-hotel/
  .github/workflows/     validation and protected pilot promotion
  config/                property, tool, workspace and GitHub board contracts
  home-assistant/        three rooms of simulated HA entities
  room-template/         source for room repositories
  rooms/{201,202,301}/   generated room repositories' source
  scripts/               local bootstrap, demo, repo generation and rollout
  wiki/                  versioned hotel and room knowledge
```

## Authorized repository bootstrap

The [property handoff workflow](github-property-workflow.md) prepares the room repositories and board contract in GitHub Actions. Use the commands below for a manual bootstrap when the approved organization cannot use that workflow.

From the committed pilot root, after selecting the approved private organization:

```sh
gh auth status
read -r HOTEL_GITHUB_ORG
test -n "$HOTEL_GITHUB_ORG"
python3 scripts/render-rooms.py --check
python3 scripts/materialize-repos.py

gh repo create "$HOTEL_GITHUB_ORG/limi-hotel" --private
git remote add hotel-private "https://github.com/$HOTEL_GITHUB_ORG/limi-hotel.git"
git push hotel-private HEAD:main
for name in limi-hotel-room-template limi-hotel-room-201 limi-hotel-room-202 limi-hotel-room-301; do
  gh repo create "$HOTEL_GITHUB_ORG/$name" --private --source ".pilot/repositories/$name" --remote origin --push || break
done
gh api --method PATCH "repos/$HOTEL_GITHUB_ORG/limi-hotel-room-template" -F is_template=true
```

On retry, confirm any created repo's ownership and local remote association before resuming at the first missing step. The room files can also be reviewed locally without access to GitHub. Enable protected `main`, required validation, restricted push access and protected release tags. Give runtime integrations only the repository and project permissions they need. Use an organization-managed installation and keep its private key outside repository state.

Create the private, organization-owned project with `gh project create --owner "$HOTEL_GITHUB_ORG" --title "LIMI Hotel Pilot" --format json` and verify its visibility before attaching any information. Use the field definitions in `config/project.json`. Add the room, floor and Housekeeping views from the manifest. Associate the room repos with the project and add one synthetic issue to verify permissions. The issue template is in each room repo.

### Project bridge contract

The private board is a projection of the operational journal. It joins case and work items by opaque Case ID. Persist the last processed event sequence and an opaque case/work ID to GitHub issue/item mapping in the bridge's durable store. A projection retry finds an existing item by its opaque reference and applies the newer version. Feed the private repo's issue and Projects item with room, kind, state, case ID, event sequence, due date, and sanitized summary. Keep guest identity, audio, access codes, credentials and sensor history out of the payload. App status stays current during a GitHub outage. The pilot records the events and defines the mapping. The GitHub writer is pending the approved installation and IDs.

## Deployment catalog

The [pilot deployment manifest](../config/deployment.json) defines the Compose profile and supported local installer. Run `bash scripts/start-pilot.sh` from the pinned checkout. It reuses the same named installation and persists state on repeat runs. An authorized private catalog can distribute a release-bound bootstrap that fetches and verifies the release before invoking this entrypoint. The private hosting URL and runner architecture are site inputs. The local pilot creates no Linux VMs. Host provisioning and the single curl installation path are pending those inputs.

## CI and rollout

- **Validation** uses a GitHub-hosted Linux runner for each PR or push. It checks generated room manifests and Compose and runs the local pilot flow. Room repo CI validates room contract shape.
- **Release and promotion** use a GitHub-hosted build and a separate environment-approved deploy on the dedicated `limi-hotel-pilot` Linux runner. The runner verifies the private build attestation, pins the image and deploys the secure service desk. Follow the [verified release and secure desk runbook](verified-release.md) for repository controls, runner inputs and private certificate provisioning.
- **Rollback** submits the previously approved source commit and digest to the same protected workflow. The verifier and readiness checks run again and the data volumes persist. Check schema compatibility before a downgrade. For a schema-incompatible downgrade use a separately approved data restore procedure.
- A future room rollout can promote one room worker on the approved version, inspect verified action and stale sensor metrics, then roll floor-by-floor. Provisioning replaces a worker against the shared event journal and stable room ID. Cross-host recovery requires backup/replication, device routing and fencing on the new node.

[GitHub Projects CLI](https://cli.github.com/manual/gh_project_create) · [GitHub self-hosted runner setup](https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/add-runners)
