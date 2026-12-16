#!/usr/bin/env bash
# Local commissioning PKI. Production runtimes use property-managed certificate issuance.
set -euo pipefail
umask 077
root=${1:?Specify a private profile directory}
mkdir -p "$root/pki"
root=$(cd "$root/pki" && pwd)
openssl_bin=${HOTEL_OPENSSL:-openssl}
if [[ ! -e "$root/ca.pem" ]]; then
  "$openssl_bin" req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -sha256 -days 30 \
    -subj '/CN=LIMI Hotel Local Rehearsal CA' -addext 'basicConstraints=critical,CA:TRUE,pathlen:0' \
    -addext 'keyUsage=critical,keyCertSign,cRLSign' -keyout "$root/ca.key" -out "$root/ca.pem" 2>/dev/null
fi
"$openssl_bin" x509 -checkend 86400 -noout -in "$root/ca.pem" >/dev/null ||
  { echo 'The rehearsal CA expires within one day. Use a new rehearsal profile.' >&2; exit 1; }

issue() {
  local name=$1 kind=$2 alt=${3:-} node mode
  node="$root/$name"
  mkdir -p "$node"
  cp "$root/ca.pem" "$node/ca.pem"
  for mode in $kind; do
    if [[ -e "$node/$mode.pem" && -e "$node/$mode.key" ]] &&
      "$openssl_bin" x509 -checkend 3600 -noout -in "$node/$mode.pem" >/dev/null &&
      "$openssl_bin" verify -x509_strict -CAfile "$root/ca.pem" "$node/$mode.pem" >/dev/null 2>&1; then
      continue
    fi
    {
      printf 'basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\nsubjectKeyIdentifier=hash\nauthorityKeyIdentifier=keyid,issuer\n'
      if [[ $mode == server ]]; then
        printf 'extendedKeyUsage=serverAuth\nsubjectAltName=%s\n' "$alt"
      else
        printf 'extendedKeyUsage=clientAuth\n'
      fi
    } > "$node/extensions"
    "$openssl_bin" req -new -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes \
      -subj "/CN=$name" -keyout "$node/$mode.next.key" -out "$node/leaf.csr" 2>/dev/null
    "$openssl_bin" x509 -req -days 2 -in "$node/leaf.csr" -CA "$root/ca.pem" -CAkey "$root/ca.key" \
      -CAcreateserial -extfile "$node/extensions" -out "$node/$mode.next.pem" 2>/dev/null
    mv "$node/$mode.next.key" "$node/$mode.key"
    mv "$node/$mode.next.pem" "$node/$mode.pem"
  done
}
issue harness 'server peer' 'DNS:harness,DNS:localhost,IP:127.0.0.1'
issue room-201 peer
issue device-gateway 'server peer' 'DNS:device-gateway'
issue home-assistant server 'DNS:home-assistant,IP:127.0.0.1'
issue audit server 'DNS:audit,IP:127.0.0.1'
issue registrar peer
