# E2 synthetic keyless signing: GitHub findings

Status: three end-to-end releases exercised on 2026-12-24. This is a
privacy-preserving local-identity variant, not the originally proposed GitHub
OIDC signing experiment. It does **not** meet the shared mandatory policy.

## Evidence

| Release | Tagged build | Gate, publish and fresh-download client | Trust-root SHA-256 |
|---|---|---|---|
| [e2-v1.0.1](https://github.com/ai-primitives-attestations/attestation-lab/releases/tag/e2-v1.0.1) | [51629561532](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51629561532) | [51629721092](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51629721092) | `70708062567b14e4a5a1085852aa53fb43f652321d0327cbf7370f12f0165063` |
| [e2-v1.0.2](https://github.com/ai-primitives-attestations/attestation-lab/releases/tag/e2-v1.0.2) | [51629978510](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51629978510) | [51630183882](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51630183882) | `c6b456949ca1a14dfc7c4bd54555d80a9abb8c78960ee43dc51ae010e022bf29` |
| [e2-v1.0.5](https://github.com/ai-primitives-attestations/attestation-lab/releases/tag/e2-v1.0.5) | [51630791875](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51630791875) | [51630973069](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51630973069) | `41f4839e019451b45e90574f5f76b348d93ecdef2ba0373f5e5ae3299fd13d24` |

These fingerprints are observations, **not** an independent trust channel.
The first two releases used commit `3abd5ae`; the third used `93a724b`, which
added bounded service cleanup. GitHub reports each published release immutable,
with ten assets and client instructions in its release notes. The workflow
also writes client instructions to its job summary; their visibility in the
GitHub UI was not independently confirmed. The release API's immutable flag
was observed, but E2-specific asset or tag mutation was not attempted.

Each local isolated signer ran 14 cases for each simulated role, and its
package-verifier report recorded 22/22 outcomes: 11 cases for each role, not
22 distinct scenarios. GitHub ran separate server and client tests. The
isolated client cases ran after the test services stopped. The cases include
bad identity or issuer, changed bytes, missing or altered transparency
evidence, missing timestamp or trust components, and a validly signed unsafe
archive rejected without installation. See the release reports and workflow
artifacts for individual outcomes.

The [negative draft run](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51630543357)
reached the real server verification step with a malformed ZIP signature
bundle and failed there; publish and consumer jobs were skipped. The tag also
explicitly disables publication, so this is not evidence that the gate was
the only barrier. The draft remains unpublished. Its synthetic public
evidence and unsigned build metadata were taken from the second release; its
ZIP and inventory matched the negative tag's build.

The attempted e2-v1.0.3 local signing run failed when a CT service did not
exit within 20 seconds; no draft was created. A later bounded, PID-specific
termination and forced-stop fallback passed two lifecycle tests and a fresh
local smoke run. The third published repetition reported no forced shutdown.
The failed tag was not moved or reused.

In local client probes, old e2-v1.0.1 evidence was accepted with its old
still-configured root. Replacing the policy pin with the new root rejected
the old root, and using the new root with old evidence also failed. This
shows manual trust retirement, **not** automatic revocation or a
minimum-version policy; the signed ZIP bytes across these releases were
identical. A locally modified copy of the older published ZIP was rejected
before extraction. No immutable release asset was changed.

## Measurements and effort

| Release | Build/tests | Server gate | Publish | Client | Workflow elapsed | Local download | Local signer and smoke matrix |
|---|---:|---:|---:|---:|---:|---:|---:|
| e2-v1.0.1 | 6 s | 13 s | 9 s | 16 s | 58 s | 1.708 s | 27.721 s |
| e2-v1.0.2 | 8 s | 15 s | 13 s | 10 s | 60 s | 1.768 s | 27.548 s |
| e2-v1.0.5 | 7 s | 10 s | 15 s | 9 s | 56 s | 1.782 s | 27.611 s |

GitHub job durations include setup and tests; elapsed time includes queueing,
but excludes the initial tagged build and the manual signing handoff. The
second and failed third local attempts overlapped. These are small-sample
observations, not benchmarks. Monetary cost, resource usage and engineering
effort were not measured.

The 1,113-byte ZIP has SHA-256
`3f98c36f22a78896178fef63287b2ce497edc7ba62b29305145ed958b87bd6fb`;
the 977-byte inventory has SHA-256
`7dd9a49f904dfcbbca8224c04b2208036628aba3be5c9252d11a03e5c72dd6af`.
ZIP bundles were 7,681–7,685 bytes and root files 3,667–3,671 bytes. The
signer used Cosign 3.0.3, Fulcio 1.10.2, Rekor Tiles 2.4.12, timestamp server
2.2.2 and locally built TesseraCT 0.3.0. Tool bootstrap fingerprints are in
the [local feasibility findings](e2-local-feasibility.md); pinning them does
not independently establish their provenance.

Relative to E1, certificate, transparency and timestamp evidence permit
portable offline checking without a persistent signing key, but add multiple
services, trust material, lifecycle operations and substantial manual
handoff. Every run creates a new test root; distributing and retiring roots
requires an independently authenticated policy process. The GitHub draft
gate needs contents-write authority and is not privilege-separated from
publication. The consumer job is a separate fresh download, not an
independently administered production consumer.

## Trust boundaries and outstanding requirements

- The issuer, workflow-like identity and certificates are synthetic. No real
  GitHub OIDC identity or public Sigstore service was exercised. The pinned
  identity proves only what this synthetic issuer asserted.
- The dispatch input and release notes are not independent root-provisioning
  channels. The verifier and Cosign binary must also be acquired and
  authenticated through a suitable trust process. Release metadata, reports,
  workflow and playbook are not signed by these two artifact signatures.
- Verification checks the certificate SCT and Rekor signed checkpoint and
  inclusion proof. An SCT is a promise, not CT inclusion. There is no
  independent witness, global consistency monitor or CT inclusion check.
  The local timestamp uses the host clock without independent NTP monitoring.
- No source/build provenance, version or tag binding, trusted minimum version,
  automatic revocation, online compromise recovery or content-safety policy
  is established. Safe archive extraction is not content approval. E2 alone
  fails the mandatory policy; no SLSA level is claimed.
- The isolated network namespace had loopback only and the child environment
  excluded inherited credentials, but the host filesystem was not sandboxed.
  Temporary keys and credentials were removed with their private directory;
  secure erasure was not established.
- Online outage behavior, real root distribution and recovery, independent
  audit/monitoring, full cost and production operational performance remain
  untested. The next comparison is E3, GitHub artifact attestations and
  provenance, as a separate use case.

See the [playbook](../docs/e2-playbook.md), [initial local findings](e2-local-feasibility.md)
and [machine-readable evaluation](e2-policy-evaluation.json).
