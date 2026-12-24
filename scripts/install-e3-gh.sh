#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 1 ]; then
  echo "Usage: bash scripts/install-e3-gh.sh <new-directory>" >&2
  exit 2
fi
if [ "$(uname -s)" != Linux ] || [ "$(uname -m)" != x86_64 ]; then
  echo "This pinned binary supports Linux x86_64 only." >&2
  exit 1
fi
if [ -e "$1" ] || [ -L "$1" ]; then
  echo "The installation directory must not already exist." >&2
  exit 1
fi
mkdir -m 700 "$1"
archive="$1/gh_2.104.0_linux_amd64.tar.gz"
gh release download v2.104.0 --repo cli/cli --pattern gh_2.104.0_linux_amd64.tar.gz --dir "$1"
echo "98cb101ad87dbbd3f6b2f2bfcbd43197ccd07643140121d8a9cfaa91eadbc24e  $archive" | sha256sum --check
tar -xOzf "$archive" gh_2.104.0_linux_amd64/bin/gh > "$1/gh"
echo "fca7ac8a8386e3ad65c9a96a96cbf272d1dcc4f76de174dae91d54e50729e240  $1/gh" | sha256sum --check
chmod 755 "$1/gh"
rm -- "$archive"
