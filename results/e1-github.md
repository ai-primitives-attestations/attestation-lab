# E1 GitHub findings

Status: one end-to-end key-based signing run exercised on 2026-12-24.
The planned three end-to-end repetitions and full measurement matrix remain
outstanding; these observations are not a completed comparison.

## Evidence

- [Release e1-v1.0.1](https://github.com/ai-primitives-attestations/attestation-lab/releases/tag/e1-v1.0.1),
  [tagged build](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51610150915)
  and [successful gate, publication and consumer run](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51610261270).
- Tested commit: `44b987657b0f3d2b90a5a8ad219254480c061ec0`.
  Cosign: `v3.0.3`; the test fingerprint is in the release notes.
- ZIP: 1,113 bytes, SHA-256
  `3f98c36f22a78896178fef63287b2ce497edc7ba62b29305145ed958b87bd6fb`;
  inventory: 977 bytes, SHA-256
  `7dd9a49f904dfcbbca8224c04b2208036628aba3be5c9252d11a03e5c72dd6af`.
  Each signature bundle is 383 bytes. GitHub reported the release immutable.
- The tagged build, separate server-gate test and separate consumer test
  each reported 24/24 expected outcomes. Each report contains the same 12
  cases run under two simulated roles, not 24 distinct attack scenarios.
  The server and consumer reports are workflow artifacts; the tagged-build
  report is a release asset. Two earlier local test runs also passed.
- Cases include changed or jointly replaced ZIP and inventory, missing,
  malformed or swapped signatures, wrong key or fingerprint, a signed unsafe
  archive and test-key rotation. These are isolated verifier tests; they do
  not demonstrate every failure at the live publication boundary.
- A separate clean clone followed the release's client instructions, verified
  and extracted the download, and compared the four signed payload/evidence
  files with the local staging copies. A duplicate staging attempt for the
  published version failed before signing or creating a work directory.
- The first [draft-gate attempt](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51609779118)
  failed closed because the release-by-tag REST endpoint does not return
  drafts. Nothing was published in that attempt. The workflow was corrected
  and a new tag used; the failed draft remains unpublished.

## Observed tradeoffs and gaps

The successful run's jobs took approximately 13 seconds for build/tests,
15 for the server gate, 15 for publication and 13 for the consumer; creation
to completion was approximately 70 seconds, including queueing and setup.
These are one run's timings, not a benchmark. Separate signing, downloading,
service-call, resource and monetary costs were not measured; no median or
implementation-effort measurement is available.

Unlike E0, replacing both the ZIP and inventory without the signing key is
rejected in the test harness. The local signer independently compared the
GitHub-built bytes with a local rebuild before signing and did not upload its
private key or password. The manual handoff and key custody increase operational
effort and prevent unattended release. The GitHub server gate requires a
contents-write token to see drafts; this also gives that job publication
authority, so it is not a privilege-separated production gate.

The public-key fingerprint must be authenticated via a separate trusted
channel. The repository and release publish the same fingerprint and are not
independent trust channels. Signatures establish possession of the key for the
signed bytes, not the identity of its custodian, build provenance, safe
content, freshness or revocation status. Build metadata, reports, playbook and
workflow are not covered by the two signatures. GitHub immutability is not a
substitute for independent client trust.

Rekor, Fulcio, timestamps and transparency are intentionally absent.
Verification with pre-provisioned material was exercised with service access
blocked in a local probe, but broad outage, trust-root refresh and rollback
testing remain outstanding. A prior valid release can still be replayed.
Rotation was tested with synthetic keys and policy updates, not a real
revocation or recovery service. The hosted jobs simulate server and client
roles; they are not a production registry or hardened installer. No SLSA level
is claimed.

Before calling E1 complete, repeat the complete release flow twice under
distinct versions, record comparable stage measurements, and complete the
applicable negative and lifecycle checks in the experiment plan. Retire the
one-off private key after these repetitions; do not reuse it in production.
