#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 5 ]; then
  echo "Usage: bash scripts/e1-stage-release.sh <tag> <successful-tag-run-id> <private-key> <cosign> <new-work-directory>" >&2
  exit 2
fi
: "${COSIGN_PASSWORD:?Set COSIGN_PASSWORD securely before running}"
signing_password="$COSIGN_PASSWORD"
unset COSIGN_PASSWORD
repo=ai-primitives-attestations/attestation-lab
tag="$1"
run_id="$2"
private_key="$3"
cosign="$4"
work="$5"

case "$tag" in
  e1-v1.0.2|e1-v1.0.3) ;;
  *) echo "Unsupported E1 repetition tag." >&2; exit 2 ;;
esac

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
download_start="$(date +%s%N)"
gh run download "$run_id" --repo "$repo" --name e1-build --dir "$work/build"
download_end="$(date +%s%N)"
python3 e0.py build --source fixtures/collection --output "$work/rebuilt"
cmp "$work/build/bundle/synthetic-collection-1.0.0.zip" "$work/rebuilt/synthetic-collection-1.0.0.zip"
cmp "$work/build/bundle/inventory.json" "$work/rebuilt/inventory.json"
COSIGN_PASSWORD="$signing_password" "$cosign" public-key --key "$private_key" > "$work/actual.pub"
cmp policies/e1-signing.pub "$work/actual.pub"

sign_start="$(date +%s%N)"
for file in "$work/build/bundle/synthetic-collection-1.0.0.zip" "$work/build/bundle/inventory.json"; do
  COSIGN_PASSWORD="$signing_password" "$cosign" sign-blob --yes --key "$private_key" \
    --signing-config policies/e1-signing-config.json \
    --trusted-root policies/e1-trusted-root.json \
    --bundle "$file.sigstore.json" "$file"
done
sign_end="$(date +%s%N)"
unset signing_password
awk -v ds="$download_start" -v de="$download_end" -v ss="$sign_start" -v se="$sign_end" \
  'BEGIN { printf "CI artifact download: %.3f s; signing both files: %.3f s\n", (de-ds)/1e9, (se-ss)/1e9 }'
python3 e1.py --cosign "$cosign" \
  --key policies/e1-signing.pub --key-sha256 "$(cat policies/e1-key.sha256)" \
  --archive "$work/build/bundle/synthetic-collection-1.0.0.zip" \
  --archive-bundle "$work/build/bundle/synthetic-collection-1.0.0.zip.sigstore.json" \
  --inventory "$work/build/bundle/inventory.json" \
  --inventory-bundle "$work/build/bundle/inventory.json.sigstore.json" \
  --destination "$work/verified"

test "$(gh api "repos/$repo/commits/$tag" --jq .sha)" = "$tag_commit"
sed "s/e1-v1.0.1/$tag/g" docs/e1-release-notes.md > "$work/release-notes.md"
gh release create "$tag" --repo "$repo" --draft --verify-tag \
  --title "E1 self-managed Cosign signing" --notes-file "$work/release-notes.md" \
  "$work/build/bundle/synthetic-collection-1.0.0.zip" \
  "$work/build/bundle/synthetic-collection-1.0.0.zip.sigstore.json" \
  "$work/build/bundle/inventory.json" "$work/build/bundle/inventory.json.sigstore.json" \
  "$work/build/e1-results.json" "$work/build/build-info.json" docs/e1-playbook.md
gh workflow run e1.yml --repo "$repo" --ref "$tag"
echo "Draft staged and verification workflow dispatched. Check its result before treating the release as published."
