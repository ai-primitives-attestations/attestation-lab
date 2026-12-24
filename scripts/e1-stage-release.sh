#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 4 ]; then
  echo "Usage: bash scripts/e1-stage-release.sh <successful-tag-run-id> <private-key> <cosign> <new-work-directory>" >&2
  exit 2
fi
: "${COSIGN_PASSWORD:?Set COSIGN_PASSWORD securely before running}"
signing_password="$COSIGN_PASSWORD"
unset COSIGN_PASSWORD
repo=ai-primitives-attestations/attestation-lab
tag=e1-v1.0.1
run_id="$1"
private_key="$2"
cosign="$3"
work="$4"

if [ -e "$work" ]; then
  echo "Work directory already exists." >&2
  exit 1
fi
tag_commit="$(git rev-parse "$tag^{commit}")"
test "$(git rev-parse HEAD)" = "$tag_commit"
test -z "$(git status --porcelain --untracked-files=no)"
gh run view "$run_id" --repo "$repo" --json status,conclusion,headSha,headBranch,event,workflowName |
  jq -e --arg sha "$tag_commit" --arg tag "$tag" \
    '.status == "completed" and .conclusion == "success" and .headSha == $sha and .headBranch == $tag and .event == "push" and .workflowName == "E1 key-based signing"' > /dev/null
if ! gh api --paginate --slurp "repos/$repo/releases?per_page=100" |
  jq -e --arg tag "$tag" '[.[][] | select(.tag_name == $tag)] | length == 0' > /dev/null; then
  echo "Release lookup failed or release already exists; refusing to stage." >&2
  exit 1
fi

mkdir -p "$work/build"
echo "052363a0e23e2e7ed53641351b8b420918e7e08f9c1d8a42a3dd3877a78a2e10  $cosign" | sha256sum --check
gh run download "$run_id" --repo "$repo" --name e1-build --dir "$work/build"
python3 e0.py build --source fixtures/collection --output "$work/rebuilt"
cmp "$work/build/bundle/synthetic-collection-1.0.0.zip" "$work/rebuilt/synthetic-collection-1.0.0.zip"
cmp "$work/build/bundle/inventory.json" "$work/rebuilt/inventory.json"
COSIGN_PASSWORD="$signing_password" "$cosign" public-key --key "$private_key" > "$work/actual.pub"
cmp policies/e1-signing.pub "$work/actual.pub"

for file in "$work/build/bundle/synthetic-collection-1.0.0.zip" "$work/build/bundle/inventory.json"; do
  COSIGN_PASSWORD="$signing_password" "$cosign" sign-blob --yes --key "$private_key" \
    --signing-config policies/e1-signing-config.json \
    --trusted-root policies/e1-trusted-root.json \
    --bundle "$file.sigstore.json" "$file"
done
unset signing_password
python3 e1.py --cosign "$cosign" \
  --key policies/e1-signing.pub --key-sha256 "$(cat policies/e1-key.sha256)" \
  --archive "$work/build/bundle/synthetic-collection-1.0.0.zip" \
  --archive-bundle "$work/build/bundle/synthetic-collection-1.0.0.zip.sigstore.json" \
  --inventory "$work/build/bundle/inventory.json" \
  --inventory-bundle "$work/build/bundle/inventory.json.sigstore.json" \
  --destination "$work/verified"

test "$(gh api "repos/$repo/commits/$tag" --jq .sha)" = "$tag_commit"
gh release create "$tag" --repo "$repo" --draft --verify-tag \
  --title "E1 self-managed Cosign signing" --notes-file docs/e1-release-notes.md \
  "$work/build/bundle/synthetic-collection-1.0.0.zip" \
  "$work/build/bundle/synthetic-collection-1.0.0.zip.sigstore.json" \
  "$work/build/bundle/inventory.json" "$work/build/bundle/inventory.json.sigstore.json" \
  "$work/build/e1-results.json" "$work/build/build-info.json" docs/e1-playbook.md
gh workflow run e1.yml --repo "$repo" --ref "$tag"
echo "Draft staged and verification workflow dispatched. Check its result before treating the release as published."
