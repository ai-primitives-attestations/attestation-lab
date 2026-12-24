#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 1 ]; then
  echo "Usage: bash scripts/install-e1-cosign.sh <empty-directory>" >&2
  exit 2
fi
if [ "$(uname -s)" != Linux ] || [ "$(uname -m)" != x86_64 ]; then
  echo "This pinned binary supports Linux x86_64 only." >&2
  exit 1
fi
mkdir -p "$1"
gh release download v3.0.3 --repo sigstore/cosign --pattern cosign-linux-amd64 --dir "$1"
echo "052363a0e23e2e7ed53641351b8b420918e7e08f9c1d8a42a3dd3877a78a2e10  $1/cosign-linux-amd64" | sha256sum --check
chmod 755 "$1/cosign-linux-amd64"
