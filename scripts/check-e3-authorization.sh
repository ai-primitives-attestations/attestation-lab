#!/usr/bin/env bash
set -euo pipefail

[[ "${RUNNER_DEBUG:-}" != 1 ]] ||
  { echo "Runner debug logging must be disabled." >&2; exit 1; }
[[ "$GITHUB_REPOSITORY" == ai-primitives-attestations/attestation-lab ]] ||
  { echo "Unexpected repository." >&2; exit 1; }
[[ "$APPROVED_ACTOR" =~ ^[a-zA-Z0-9][a-zA-Z0-9-]*\[bot\]$ ]] ||
  { echo "Approved App actor is missing or invalid." >&2; exit 1; }
[[ "${ACTOR,,}" == "${APPROVED_ACTOR,,}" && "${TRIGGERING_ACTOR,,}" == "${APPROVED_ACTOR,,}" ]] ||
  { echo "Workflow actor does not match the approved App." >&2; exit 1; }
[[ "$PUBLIC_LOG_APPROVED" == true ]] ||
  { echo "Public transparency logging has not been approved." >&2; exit 1; }
[[ "$APPROVED_COMMIT" =~ ^[0-9a-f]{40}$ && "$ROOT_SHA256" =~ ^[0-9a-f]{64}$ ]] ||
  { echo "Approved commit or trusted-root fingerprint is invalid." >&2; exit 1; }
case "$GITHUB_REF" in
  refs/tags/e3-v1.0.1|refs/tags/e3-v1.0.2|refs/tags/e3-v1.0.3|refs/tags/e3-v1.0.4-negative) ;;
  *) echo "Unsupported E3 tag." >&2; exit 1 ;;
esac
[[ "$GITHUB_REF" == "refs/tags/$GITHUB_REF_NAME" ]] ||
  { echo "Tag name does not match the requested ref." >&2; exit 1; }
[[ "$APPROVED_COMMIT" == "$GITHUB_SHA" ]] ||
  { echo "Workflow commit differs from the approved commit." >&2; exit 1; }
tag_commit="$(gh api "repos/$GITHUB_REPOSITORY/commits/$GITHUB_REF_NAME" --jq .sha)"
[[ "$tag_commit" == "$APPROVED_COMMIT" ]] ||
  { echo "Tag commit differs from the approved commit." >&2; exit 1; }
