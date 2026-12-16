# Verified release and secure two-room desk

The pilot has one GitHub rollout workflow. Its deployment target is the secure service desk for Rooms 201 and 301, on Floors 02 and 03. The release reuses the existing security image and the stock Caddy image already used by the floor plan. The profile exercises the shared stay, staff, shift, towel request and audit paths with synthetic data.

The desk exposes a loopback TLS listener. Caddy verifies upstream TLS, allows the existing guest and staff API routes, and refuses device and registrar routes at that listener. The harness and audit service have no host ports and communicate on private networks. An administrator with site host access can perform registration over the internal API using the registrar client certificate. The profile runs no room worker or device gateway. The authenticated guest context omits the room-light tool. Device commissioning remains a separate Room 201 rehearsal because the existing harness and gateway hard-code that room in secure lease authorization. [Desk Compose](../security/service-desk.compose.yaml) · [Caddy policy](../security/service-desk.Caddyfile) · [Device commissioning](security-commissioning.md)

The secure profile uses authenticated reviewer dispatch. Automatic OpenAI review runs in the London demo profile. Connecting automatic dispatch to this release requires a scoped reviewer identity and access to its typed dispatch tools on the private network.

## Enable the private GitHub path

1. Publish the repository to the approved private organization with GitHub Enterprise Cloud artifact attestations and a private GitHub Packages container. Protect `main`, require CI, restrict changes to the workflow files, and restrict package access. The build workflow runs on hosted Linux x86-64 and attests the `security` image and the exact `main` source revision. Its summary records the image digest and source commit. [Build workflow](../.github/workflows/release.yml) · [GitHub private artifact prerequisites](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations)
2. Restrict an isolated Linux x86-64 runner labeled `limi-hotel-pilot` to the trusted deployment repository and workflow. Install Docker with Compose, `gh` with `attestation verify`, `jq`, Git and curl. Protect the `hotel-pilot` environment, require a separate reviewer with self-review disabled, and restrict deployments to protected `main`. Set `HOTEL_PILOT_DEPLOY_ROOT` to an absolute private directory owned by the runner account. The ingress, harness and audit services read owner-only key mounts using that account's numeric UID and GID. `HOTEL_DESK_PORT` defaults to `18794`. Set `HOTEL_DESK_INGRESS_SUBNET`, `HOTEL_DESK_API_SUBNET`, `HOTEL_DESK_AUDIT_SUBNET`, `HOTEL_DESK_DB_SUBNET` and `HOTEL_DESK_AUDIT_DB_SUBNET` if the Compose defaults conflict with the site network.
3. Provision the synthetic desk's TLS and audit material under `$HOTEL_PILOT_DEPLOY_ROOT/service-desk` from the secure PKI procedure below. Initialize the database credential files with `python3 scripts/init-database.py "$HOTEL_PILOT_DEPLOY_ROOT/service-desk"` from the verified source checkout. Keep CA signing keys, registrar keys, audit keys and application data outside source and build artifacts. The present passkey fixture expects `https://localhost:<port>` as the relying-party origin. A real deployment requires the property identity integration and an approved origin.
4. Run **Build and attest the secure hotel desk** on `main`. Dispatch **Promote or roll back the verified hotel desk** on `main` using the completed build's source commit and `sha256` image digest. After environment approval, the runner verifies the GitHub private attestation against the configured repo, hosted build workflow, source branch and commit. The runner checks out the verified commit, stages its deployment material, pulls digest-pinned images, and activates Compose with building and implicit pulls disabled. It verifies the running image IDs, trusted TLS health, guest authentication and rejection of writes on the device route. [Promotion workflow](../.github/workflows/promote.yml) · [GitHub verifier options](https://cli.github.com/manual/gh_attestation_verify)
5. For rollback, dispatch the same protected workflow using a previously successful run's digest and source commit. The verifier and readiness gates apply again. Volumes persist. An unsuccessful activation fails the job and requires the operator to review state and select the last approved digest. Check data compatibility before a downgrade. A schema-incompatible rollback requires a verified restore procedure rather than an older image over newer volumes.

The GitHub path and separate approval require the named private repo, package and runner. The local rehearsal uses the same Compose contract and stock images with a local image tag. It provides no GitHub provenance evidence.

## Verification record

The local PostgreSQL rehearsal started five containers from fresh state. The service desk and audit collector had separate PostgreSQL services and volumes. Only the Caddy ingress published a host port, on loopback. The CA-verified listener returned `200` for database-backed health, `401` for unauthenticated guest status, and `404` for device writes and registrar enrollment. The guest access denial reached the audit database. The audit chain verified against its prior checkpoint after all five containers were replaced with their existing volumes.

An earlier two-floor desk rehearsal exercised passkey replay rejection, separate guest status, request deduplication, floor-scoped staff queues and claims, shift handoff preserving the deadline, and revocation of both stay grants at checkout. The current GitHub validation job boots the PostgreSQL profile and checks HTTPS, authentication boundaries and audit delivery.

GitHub build signing, an independent environment approval, denial of an unapproved artifact, and rollback to an earlier published digest still require a private Enterprise Cloud repository and its dedicated runner.

## Start the local desk

From the pilot directory, run in Bash with Docker Compose, Python 3, OpenSSL, curl and jq. The wrapper builds the security image from this checkout, starts the pinned Caddy and PostgreSQL images, and generates local TLS and database material under `.pilot/limi-hotel-secure-desk-rehearsal`. The fixture uses synthetic data. The same configuration and HTTP checks run during approved promotion with operator-provisioned credentials.

```bash
bash scripts/secure-desk.sh up
bash scripts/secure-desk.sh check
bash scripts/secure-desk.sh stop
```

This surface is an API. The prototype UI profiles have their own data and credentials. The `stop` command retains both databases. For a second instance, set a unique `HOTEL_DESK_PROJECT` matching `limi-hotel-*-rehearsal`, a free `PILOT_PORT` and unique desk subnets. Use the same overrides for all three commands. If the platform OpenSSL lacks the required certificate-generation options, set `HOTEL_OPENSSL` to a compatible binary. Startup refreshes the local short-lived TLS leaves when needed and restarts containers when the certificate revision changes.
