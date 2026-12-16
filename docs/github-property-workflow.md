# GitHub property handoff and protected publication

**Prepare a validated property handoff** turns the checked-in property manifest and room template into reviewable repository trees and a Projects contract. Run the synthetic `pilot-hotel` export from the public demo repository's `main` branch. A real property's handoff and its protected publication job run in the approved private repository.

The workflow is at [`.github/workflows/prepare-property.yml`](../.github/workflows/prepare-property.yml). Its two offline-safe implementation entry points are [`scripts/prepare-property.py`](../scripts/prepare-property.py) and [`scripts/publish-property.py`](../scripts/publish-property.py).

## Produce the handoff artifact

Open **Actions → Prepare a validated property handoff → Run workflow** on `main`:

- **Property ID** must exactly match `config/property.json`; the checked-in value is `pilot-hotel`.
- **Rooms** is a comma-separated subset such as `201,202,301`. Blank selects every room in the manifest. Unknown and duplicate IDs fail before artifact creation.
- Leave **Request protected creation** disabled for the normal artifact-only run. No GitHub App credential is requested in this mode.

The workflow first runs the existing `python3 scripts/render-rooms.py --check`, then validates room identity, floor placement and entity bindings against `room-template/validate_room.py`. It copies only template files and the selected generated `room.json` files. The artifact contains:

```text
handoff.json                 property, source commit, repository map and file digests
project.json                 private Projects fields, links and saved-view definitions
SHA256SUMS                   complete artifact checksums
repositories/
  limi-hotel-room-template/  the unchanged room template, including its CI workflow
  limi-hotel-room-201/       template plus validated room.json
  ...                        one directory per selected room
```

The source commit and content digests make the handoff reviewable and reproducible. The artifact includes the room CI workflow and issue form and expires after seven days. The public demo export consists of the checked-in synthetic room manifests and template. Use repository access controls for a real property's artifact. Keep guest records, credentials, access codes, raw sensor history and audio in their protected stores.

Local inspection uses the same code and no credentials or network calls:

```bash
handoff="$(mktemp -d)/handoff"
python3 scripts/render-rooms.py --check
python3 scripts/prepare-property.py \
  --property-id pilot-hotel --rooms 201,202,301 --output "$handoff"
python3 scripts/prepare-property.py --verify "$handoff"
python3 scripts/publish-property.py --check \
  --handoff "$handoff" --owner approved-organization \
  --confirm-property pilot-hotel --expected-source "$(git rev-parse HEAD)"
```

The publisher's `--check` mode stops before authorization, credential and GitHub API checks. It prints the planned owner, repositories and board only.

## One-time protected publication setup

Publication is optional. Keep it disabled until a GitHub organization owner has completed all of these controls:

1. Use a private `main` branch in the approved organization. Create the `property-provisioning` environment with required reviewers, self-review prevention, and deployment restricted to protected `main`. The publish job cannot run for a pull request, another ref or a public repository.
2. Register a GitHub App dedicated to this provisioner and install it only in the approved organization. Grant exactly these permissions, then have an organization owner approve the installation permissions:
   - Repository **Administration: write** — create private repositories and mark the template repository.
   - Repository **Contents: write** — create the initial `main` commit and push it.
   - Repository **Workflows: write** — required because the initial push contains `.github/workflows/validate-room.yml`. GitHub rejects an App-token push that adds or changes workflow files without this permission.
   - Organization **Projects: write** — create the private organization board, fields and repository links.
   - Do not grant Actions, deployments, packages, secrets, webhooks or organization administration permissions. The action requests only the listed permissions; it does not receive OIDC or deployment authority.
3. Add environment variable `HOTEL_PROVISIONING_OWNER` with the exact organization login, `HOTEL_PROVISIONING_APP_ID` with the numeric App ID, and `HOTEL_PUBLISH_AUTHORIZATION` with `CREATE_PRIVATE_PROPERTY_RESOURCES`. Add the App private key only as environment secret `HOTEL_PROVISIONING_APP_PRIVATE_KEY`. Never place the key in an artifact, repository variable, command or log.
4. Confirm the organization already contains the private, active `limi-hotel` repository. The publisher links it to the board but never creates or replaces the central runtime repository.
5. Confirm the organization and its plan permit the intended number of private repositories, private Actions usage/artifact retention, and an organization-owned private Projects board. The App installation must allow repository creation and the approved organization Projects permission. A private repository alone does not bypass organization policy, plan, Actions-minute or storage limits. Restrict GitHub-hosted runner network and Actions settings according to the organization policy; the handoff itself needs no secrets.

To publish, dispatch on private `main`, enable **Request protected creation**, and type the exact property ID in **Confirm property**. The job verifies the artifact, confirmation, authorization variable, checked-out commit and organization before any create call. The short-lived App token is minted only after those offline checks and is revoked by the token action at job completion.

The publisher creates only `limi-hotel-room-template` and selected `limi-hotel-room-<id>` repositories, all private with `main` and without wikis. It pushes each staged tree once without force, marks the template, creates or verifies the private board, adds configured fields and links the central and generated repositories. Existing resources are accepted only when their exact handoff ownership marker and source commit match; existing non-empty repositories must also match every staged file. Unrecognized names, visibility, descriptions, branches or content fail the preflight before any mutation. A retry can resume a marked partial run without overwriting room content.

A partial failure can still leave created repositories or a board because GitHub has no cross-resource transaction. Re-run the same dispatch after correcting the cause. Do not delete or adopt mismatched resources through this workflow; reconcile those through a separately approved operator action.

## Projects board completion

The generated board is titled `LIMI Hotel Pilot · pilot-hotel` and its description carries the property/source ownership marker. The publisher verifies `public == false` before adding fields or links. Fields come from `config/project.json`:

- Text: `Room`, `Case`, `Floor`
- Single select: `Kind` = Request / Work order / Incident; `State` = Received / In progress / Queued / Claimed / Handoff pending / Escalated / Completed / Closed; `Shift` = Day / Evening
- Number: `Event`
- Date: `Due`

The GitHub CLI surface used here can create and edit Projects, fields and repository links, but has no saved-view creation command. Create these views once in the private board using the generated `project.json` as the exact contract:

| View | Filter |
| --- | --- |
| Room 201 | `room:201` |
| Room 202 | `room:202` |
| Room 301 | `room:301` |
| Floor 02 | `floor:02` |
| Floor 03 | `floor:03` |
| Housekeeping | `kind:"Work order"` |

A subset run includes only selected room views and their floors, plus Housekeeping. Use Board layout grouped by `State` for the operational views and Table layout for audit/reconciliation. Save each view after applying its filter. The parent-owned live task board remains separate; this workflow does not project live cases or create issues.

Any later journal bridge must use opaque case/work IDs and sanitized operational summaries only. Persist event cursor and opaque ID mappings in its own protected store, and make item retries idempotent. Guest name, contact details, stay identifiers, request audio/text, credentials and sensor histories do not belong in GitHub issue or Projects payloads.

## Required CI/CD boundaries

The new workflow does not relax the existing release path. Apply these controls in the approved organization; they are prerequisites to call the result protected, not claims made by artifact generation:

| Boundary | Required setting |
| --- | --- |
| Central `main` | Pull request, at least one independent approval, resolved conversations, up-to-date branch, required `validate` check from `.github/workflows/validate.yml`, enforced for administrators, no force pushes or deletions. |
| Workflow changes | Restrict `.github/workflows/**` to platform owners with a ruleset push restriction and/or required CODEOWNERS review. Keep Actions permissions read-only by default and pin every action by full commit SHA. |
| Room repositories | Require the room workflow's `schema` check on `main`; use pull requests and block force pushes/deletions. Room CI has only `contents: read`, no environment secrets, package writes, OIDC or self-hosted runner. |
| Build | Run `.github/workflows/release.yml` only on private `main` by manual dispatch. Its hosted job alone receives package write, attestation write and OIDC for the digest-bound security image. |
| Deploy or roll back | Run `.github/workflows/promote.yml` only through the `hotel-pilot` protected environment on the dedicated `[self-hosted, linux, X64, limi-hotel-pilot]` runner. Require a separate reviewer, verify the exact source and image attestation, and keep site keys outside artifacts and Git. |
| Provisioning | Keep the `property-provisioning` environment and App separate from `hotel-pilot`. The provisioning token cannot deploy, attest images or publish packages; the deployment token cannot create repositories or Projects. |

Private-repository branch/ruleset features and required checks depend on the organization's GitHub plan. If a control is unavailable, stop and obtain the required plan or an explicit compensating-control decision; do not describe the repository as protected merely because the workflow is private. Follow [`docs/verified-release.md`](verified-release.md) for runner provisioning, image verification and rollback. No property host, physical device, PMS, live staff identity or guest system is changed by this GitHub workflow.
