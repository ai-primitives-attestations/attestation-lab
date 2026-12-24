#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 6 ]; then
  echo "Usage: bash scripts/e2-stage-release.sh <tag> <tag-build-run-id> <cosign> <servers-dir> <ct-sha256> <new-work-directory>" >&2
  exit 2
fi
repo=ai-primitives-attestations/attestation-lab
tag="$1"
run_id="$2"
cosign="$3"
servers="$4"
ct_sha256="$5"
work="$6"

case "$tag" in
  e2-v1.0.1|e2-v1.0.2|e2-v1.0.3|e2-v1.0.5) ;;
  *) echo "Unsupported E2 release tag." >&2; exit 2 ;;
esac
if [ -e "$work" ] || [ -L "$work" ]; then
  echo "Work directory already exists." >&2
  exit 1
fi
tag_commit="$(git rev-parse "$tag^{commit}")"
test "$(git rev-parse HEAD)" = "$tag_commit"
test -z "$(git status --porcelain --untracked-files=no)"
gh run view "$run_id" --repo "$repo" --json status,conclusion,headSha,headBranch,event,workflowName |
  jq -e --arg sha "$tag_commit" --arg tag "$tag" \
    '.status == "completed" and .conclusion == "success" and .headSha == $sha and .headBranch == $tag and .event == "push" and .workflowName == "E2 synthetic keyless signing"' > /dev/null
if ! gh api --paginate --slurp "repos/$repo/releases?per_page=100" |
  jq -e --arg tag "$tag" '[.[][] | select(.tag_name == $tag)] | length == 0' > /dev/null; then
  echo "Release lookup failed or release already exists; refusing to stage." >&2
  exit 1
fi

mkdir -m 700 "$work"
mkdir "$work/build"
echo "052363a0e23e2e7ed53641351b8b420918e7e08f9c1d8a42a3dd3877a78a2e10  $cosign" | sha256sum --check
download_start="$(date +%s%N)"
gh run download "$run_id" --repo "$repo" --name e2-build --dir "$work/build"
download_end="$(date +%s%N)"
python3 e0.py build --source fixtures/collection --output "$work/rebuilt"
cmp "$work/build/bundle/synthetic-collection-1.0.0.zip" "$work/rebuilt/synthetic-collection-1.0.0.zip"
cmp "$work/build/bundle/inventory.json" "$work/rebuilt/inventory.json"

sign_start="$(date +%s%N)"
python3 e2-local-smoke.py --tools-dir "$servers" --cosign "$cosign" --ct-sha256 "$ct_sha256" \
  --package-dir "$work/build/bundle" --export-dir "$work/export"
sign_end="$(date +%s%N)"
root_sha256="$(sha256sum "$work/export/trusted-root.json" | cut -d ' ' -f 1)"
python3 tests/test_e2.py --cosign "$cosign" --evidence-dir "$work/export" \
  --trust-root-sha256 "$root_sha256" --role both --report "$work/e2-signer-results.json"
python3 e2.py --cosign "$cosign" \
  --trust-root "$work/export/trusted-root.json" --trust-root-sha256 "$root_sha256" \
  --archive "$work/export/synthetic-collection-1.0.0.zip" \
  --archive-bundle "$work/export/synthetic-collection-1.0.0.zip.sigstore.json" \
  --inventory "$work/export/inventory.json" \
  --inventory-bundle "$work/export/inventory.json.sigstore.json" --destination "$work/verified"
awk -v ds="$download_start" -v de="$download_end" -v ss="$sign_start" -v se="$sign_end" \
  'BEGIN { printf "CI artifact download: %.3f s; isolated signer and smoke matrix: %.3f s\n", (de-ds)/1e9, (se-ss)/1e9 }'

test "$(gh api "repos/$repo/commits/$tag" --jq .sha)" = "$tag_commit"
sed "s/e2-v1.0.1/$tag/g" docs/e2-release-notes.md > "$work/release-notes.md"
printf '\nThe locally generated trust-root SHA-256 is %s. Authenticate it independently; this release is not an independent trust channel.\n' \
  "$root_sha256" >> "$work/release-notes.md"
gh release create "$tag" --repo "$repo" --draft --verify-tag \
  --title "E2 synthetic local keyless signing" --notes-file "$work/release-notes.md" \
  "$work/export/synthetic-collection-1.0.0.zip" \
  "$work/export/synthetic-collection-1.0.0.zip.sigstore.json" \
  "$work/export/inventory.json" "$work/export/inventory.json.sigstore.json" \
  "$work/export/trusted-root.json" "$work/export/e2-isolated-results.json" "$work/e2-signer-results.json" \
  "$work/build/e2-build-results.json" "$work/build/build-info.json" docs/e2-playbook.md
gh workflow run e2.yml --repo "$repo" --ref "$tag" -f "trust_root_sha256=$root_sha256"
echo "Draft staged and verification workflow dispatched. Authenticate the trust-root digest separately."
