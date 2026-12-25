# E6 isolated mirror ingest: local findings

Status: local loopback mirror with existing E3 evidence, not an independently
administered mirror or release experiment. No public attestation or release
was created. See the [playbook](../docs/e6-playbook.md).

## Observed behavior

The E6 harness ingested the existing e3-v1.0.3 evidence allowlist into a
temporary store, served it through a loopback HTTP server and downloaded it
separately for simulated server and client roles.

A 12-check matrix passed:

- Valid evidence ingest and exact fresh downloads passed.
- Both roles verified original E3 producer evidence.
- A signed synthetic mirror promotion passed when bound to the exact mirror
  digest set; a promotion without valid producer binding was rejected.
- Missing evidence assets were rejected at ingest.
- An altered ZIP in the mirror left exact-byte distribution intact but was
  rejected by original-producer verification for both roles.

The mirror stores exact producer assets and does not re-sign or repackage them.
This demonstrates distribution and promotion separation, not independent
ingest authority.

The [non-signing GitHub workflow](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51825820141)
passed at commit `097647f2835d24c5bf27670e15c9bb18428a4798`. Its downloaded
artifact contained 12/12 passing outcomes; it created no release or public
attestation.

## Limits

The mirror is a same-host synthetic HTTP service. Promotion signing uses a
synthetic in-memory key and is not a mirror identity trust root. The producer
check repeats existing E3 trust assumptions, including the lab-only trusted
root and source commit. No independent mirror operator, persistent store,
content safety gate, availability policy or Rekor consistency monitor was
tested.
