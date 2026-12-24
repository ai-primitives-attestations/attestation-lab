# E1 GitHub findings

Status: three end-to-end key-based signing runs exercised on 2026-12-24.
The evaluation identified mandatory-policy gaps, so E1 is not sufficient as a
standalone production policy. Parts of the measurement matrix remain
outstanding; these observations are not a completed comparison.

## Evidence

- [Release e1-v1.0.1](https://github.com/ai-primitives-attestations/attestation-lab/releases/tag/e1-v1.0.1),
  [tagged build](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51610150915)
  and [successful gate, publication and consumer run](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51610261270).
- [Release e1-v1.0.2](https://github.com/ai-primitives-attestations/attestation-lab/releases/tag/e1-v1.0.2),
  [tagged build](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51613819738)
  and [gate, publication and consumer run](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51613946049).
- [Release e1-v1.0.3](https://github.com/ai-primitives-attestations/attestation-lab/releases/tag/e1-v1.0.3),
  [tagged build](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51613820119)
  and [gate, publication and consumer run](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51613946079).
- Tested commits: `44b987657b0f3d2b90a5a8ad219254480c061ec0` for
  e1-v1.0.1 and `1900c93ed062be649e89f4b8d9391d7cde3d1cae` for the
  repetitions. The latter changed release orchestration, not the verifier.
  Cosign: `v3.0.3`; the test fingerprint is in the release notes.
- ZIP: 1,113 bytes, SHA-256
  `3f98c36f22a78896178fef63287b2ce497edc7ba62b29305145ed958b87bd6fb`;
  inventory: 977 bytes, SHA-256
  `7dd9a49f904dfcbbca8224c04b2208036628aba3be5c9252d11a03e5c72dd6af`.
  Each signature bundle is 383 bytes. GitHub reported all three releases
  immutable, with the same ZIP and inventory digests.
- Each tagged build, separate server-gate test and separate consumer test
  reported 24/24 expected outcomes. Each report contains the same 12
  cases run under two simulated roles, not 24 distinct attack scenarios.
  The server and consumer reports are workflow artifacts; the tagged-build
  report is a release asset. Two earlier local test runs also passed.
- Subsequent tests added truncated-evidence and retired-key-policy cases for
  both simulated roles: 28/28 outcomes passed locally and in a
  [main-branch CI run](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51614907613).
  These added cases were not part of the three tagged release runs.
- Cases include changed or jointly replaced ZIP and inventory, missing,
  malformed or swapped signatures, wrong key or fingerprint, a signed unsafe
  archive and test-key rotation. These are isolated verifier tests; they do
  not demonstrate every failure at the live publication boundary.
- Separate clean clones followed each release's client instructions, verified
  and extracted the downloads, and compared the four signed payload/evidence
  files with the local staging copies. Modifying the downloaded e1-v1.0.3 ZIP
  after server acceptance caused client rejection before extraction.
  A duplicate staging attempt for the
  published version failed before signing or creating a work directory.
- The first [draft-gate attempt](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51609779118)
  failed closed because the release-by-tag REST endpoint does not return
  drafts. Nothing was published in that attempt. The workflow was corrected
  and a new tag used; the failed draft remains unpublished.
- An [intentional negative draft run](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51615119668)
  used a malformed ZIP signature bundle. The actual server-gate verification
  failed with `signature verification failed`; publication and consumer jobs
  were skipped and the draft remains unpublished. Publication was also
  explicitly disabled for this negative-test tag as an independent safeguard,
  so this run alone does not isolate the gate as the only publication barrier.
- In a separate [synthetic immutable-release probe](https://github.com/ai-primitives-attestations/attestation-lab/releases/tag/e1-mutation-probe-1),
  replacing the existing asset and uploading an additional asset each failed
  with HTTP 422 and an explicit immutable-release message. A fresh download
  matched the original 40-byte file. Editing the release notes succeeded while
  the release was still reported immutable and the asset digest stayed the
  same: release notes are not protected by this asset immutability check.
- GitHub rejected a fast-forward move of that release's tag with HTTP 422,
  saying it could not update a protected ref. The same move succeeded on a
  separate tag without a release, demonstrating the caller could perform
  the operation on that control. The control tag was then removed. The precise
  rule behind the protected-ref rejection was not independently identified.
- The current client accepted signed bytes downloaded from e1-v1.0.1. It has
  no trusted minimum-version input or tag binding; the older and newer ZIP
  bytes were identical. This demonstrates a freshness-policy gap, not a
  signature failure.

## Observed tradeoffs and gaps

GitHub job durations in seconds, including setup and tests, from the run API:

| Release | Build/tests | Server gate | Publish | Consumer | Workflow elapsed |
|---|---:|---:|---:|---:|---:|
| e1-v1.0.1 | 13 | 15 | 15 | 13 | 70 |
| e1-v1.0.2 | 18 | 14 | 29 | 18 | 94 |
| e1-v1.0.3 | 12 | 24 | 19 | 20 | 88 |
| Median | 13 | 15 | 19 | 18 | 88 |

Elapsed time includes queueing and setup but excludes the earlier tagged build
and manual signing handoff. GitHub timestamps have one-second resolution.
The last two runs and local operations ran concurrently and use a later
orchestration revision, so these numbers are indicative, not a benchmark.
For e1-v1.0.2 and e1-v1.0.3 respectively, local CI-artifact downloads took
1.739 and 1.650 seconds, signing both files took 0.462 and 0.372 seconds,
release downloads took 1.228 and 1.383 seconds, and client verification plus
extraction took 0.234 and 0.237 seconds. These stages were not separately
timed for e1-v1.0.1, so a three-run median is unavailable. Service-call,
resource, monetary and implementation-effort costs were not measured.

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
Rotation and retired-key rejection were tested with synthetic keys and policy
updates, not a real revocation or recovery service. The dedicated local
private-key and password files were removed after the repetitions; filesystem
secure erasure and copies outside those paths were not verified.
The hosted jobs simulate server and client
roles; they are not a production registry or hardened installer. No SLSA level
is claimed.

The [machine-readable policy evaluation](e1-policy-evaluation.json) records
passes, gaps and inapplicable cases against the shared test matrix. Rollback
prevention, source/build provenance and revocation remain unmet requirements,
not passing checks. Do not reuse the one-off test key in production.
