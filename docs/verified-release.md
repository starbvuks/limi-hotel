# Verified release and secure two-room desk

The pilot has one GitHub rollout workflow. Its deployment target is the secure service desk for Rooms 201 and 301, on Floors 02 and 03. The release reuses the existing security image and the stock Caddy image already used by the floor plan. The profile exercises the shared stay, staff, shift, towel request and audit paths with synthetic data.

The desk exposes a loopback TLS listener. Caddy verifies upstream TLS, allows the existing guest and staff API routes, and refuses device and registrar routes at that listener. The harness and audit service have no host ports and communicate on private networks. An administrator with site host access can perform registration over the internal API using the registrar client certificate. The profile runs no room worker or device gateway. The authenticated guest context omits the room-light tool. Device commissioning remains a separate Room 201 rehearsal because the existing harness and gateway hard-code that room in secure lease authorization. [Desk Compose](../security/service-desk.compose.yaml) · [Caddy policy](../security/service-desk.Caddyfile) · [Device commissioning](security-commissioning.md)

## Enable the private GitHub path

1. Publish the repository to the approved private organization with GitHub Enterprise Cloud artifact attestations and a private GitHub Packages container. Protect `main`, require CI, restrict changes to the workflow files, and restrict package access. The build workflow runs on hosted Linux x86-64 and attests the `security` image and the exact `main` source revision. Its summary records the image digest and source commit. [Build workflow](../.github/workflows/release.yml) · [GitHub private artifact prerequisites](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations)
2. Restrict an isolated Linux x86-64 runner labeled `limi-hotel-pilot` to the trusted deployment repository and workflow. Install Docker with Compose, `gh` with `attestation verify`, `jq`, Git and curl. Protect the `hotel-pilot` environment, require a separate reviewer with self-review disabled, and restrict deployments to protected `main`. Set `HOTEL_PILOT_DEPLOY_ROOT` to an absolute, operator-owned private directory. `HOTEL_DESK_PORT` defaults to `18794`. Set `HOTEL_DESK_INGRESS_SUBNET`, `HOTEL_DESK_API_SUBNET` and `HOTEL_DESK_AUDIT_SUBNET` if the Compose defaults conflict with the site network.
3. Provision the synthetic desk's TLS and audit material under `$HOTEL_PILOT_DEPLOY_ROOT/service-desk` from the secure PKI procedure below. Initialize the database credential files with `python3 scripts/init-database.py "$HOTEL_PILOT_DEPLOY_ROOT/service-desk"` from the verified source checkout. Keep CA signing keys, registrar keys, audit keys and application data outside source and build artifacts. The present passkey fixture expects `https://localhost:<port>` as the relying-party origin. A real deployment requires the property identity integration and an approved origin.
4. Run **Build and attest the secure hotel desk** on `main`. Dispatch **Promote or roll back the verified hotel desk** on `main` using the completed build's source commit and `sha256` image digest. After environment approval, the runner verifies the GitHub private attestation against the configured repo, hosted build workflow, source branch and commit. The runner checks out the verified commit, stages its deployment material, pulls digest-pinned images, and activates Compose with building and implicit pulls disabled. It verifies the running image IDs, trusted TLS health, guest authentication and rejection of writes on the device route. [Promotion workflow](../.github/workflows/promote.yml) · [GitHub verifier options](https://cli.github.com/manual/gh_attestation_verify)
5. For rollback, dispatch the same protected workflow using a previously successful run's digest and source commit. The verifier and readiness gates apply again. Volumes persist. An unsuccessful activation fails the job and requires the operator to review state and select the last approved digest. Check data compatibility before a downgrade. A schema-incompatible rollback requires a verified restore procedure rather than an older image over newer volumes.

The GitHub path and separate approval require the named private repo, package and runner. The local rehearsal uses the same Compose contract and stock images with a local image tag. It provides no GitHub provenance evidence.

## Verification record

On the local pilot, Compose validation and workflow lint passed. The three running containers matched the resolved local images. The ingress was the only published port and was bound to loopback. The CA-verified listener returned `200` for health, `401` for unauthenticated guest status, and `404` for device writes and registrar enrollment through the edge.

Using staff passkeys and two synthetic stays, the rehearsal verified passkey replay rejection, separate guest status, request deduplication, floor-scoped staff queues and claims, a shift handoff preserving the original service deadline, and revocation of both stay grants at checkout. All 59 recorded audit entries verified against the same checkpoint after the three containers were recreated.

GitHub build signing, an independent environment approval, denial of an unapproved artifact, and rollback to an earlier published digest still require a private Enterprise Cloud repository and its dedicated runner.

## Start the local desk

From the pilot directory, run in Bash. This uses the existing local security image and the pinned Caddy image. Build the local image with `docker build --target security -t limi-hotel-security:build .` if absent. Use a distinct directory and project name for any additional installation. GitHub deployment uses a separate operator-owned state directory.

```bash
umask 077
export PILOT_STATE_DIR="$PWD/.pilot/secure-desk-rehearsal" PILOT_PORT=18794
export HOTEL_DESK_CONFIG_DIR="$PILOT_STATE_DIR/config" SECURITY_IMAGE=limi-hotel-security:build
export HOTEL_OPENSSL="$(command -v openssl)"
# On the pilot Mac, set HOTEL_OPENSSL to /opt/homebrew/opt/openssl@3/bin/openssl.
mkdir -p "$HOTEL_DESK_CONFIG_DIR"
python3 scripts/init-database.py "$PILOT_STATE_DIR"
bash -c 'source security/pki.sh "$1"; issue ingress server "DNS:localhost,DNS:ingress,IP:127.0.0.1"' _ "$PILOT_STATE_DIR"
for key in audit.key audit-pseudonym.key; do
  test -s "$PILOT_STATE_DIR/$key" || "$HOTEL_OPENSSL" rand -out "$PILOT_STATE_DIR/$key" 32
done
jq '.rooms |= {"201": ."201", "301": ."301"}' config/property.json > "$HOTEL_DESK_CONFIG_DIR/property.json"
jq 'del(.workspaces.room) | .workspaces.guest.tools -= ["room.light.set"] | .channel_mapping.native_chat = "typed case.submit"' \
  config/workspaces.json > "$HOTEL_DESK_CONFIG_DIR/workspaces.json"
cp security/service-desk.Caddyfile "$HOTEL_DESK_CONFIG_DIR/service-desk.Caddyfile"
docker compose -f security/service-desk.compose.yaml -p limi-hotel-secure-desk-rehearsal \
  up -d --wait --wait-timeout 90 --no-build --pull never
curl --noproxy '*' --fail --cacert "$PILOT_STATE_DIR/pki/ingress/ca.pem" "https://localhost:$PILOT_PORT/health"
```

This surface is an API. Existing prototype UI profiles have their own data and credentials. For a local transport check, `/health` returns `200`, `/v1/status` without a stay grant returns `401`, and the device write path returns `404`. To stop the local rehearsal while retaining its data, use `docker compose -f security/service-desk.compose.yaml -p limi-hotel-secure-desk-rehearsal stop` in the same terminal. The TLS fixture uses short-lived local leaves. After rotating certificates, repeat the startup command with `--force-recreate` to load them.
