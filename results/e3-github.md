# E3 GitHub provenance: release findings

Status: three end-to-end releases and one malformed-draft test exercised on
2026-12-25. This is a synthetic experiment, not a production policy.

## Evidence

| Release | Workflow | Result |
|---|---|---|
| [e3-v1.0.1](https://github.com/ai-primitives-attestations/attestation-lab/releases/tag/e3-v1.0.1) | [51691030684](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51691030684) | Server, publish and fresh-download client passed |
| [e3-v1.0.2](https://github.com/ai-primitives-attestations/attestation-lab/releases/tag/e3-v1.0.2) | [51759530388](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51759530388) | Server, publish and fresh-download client passed |
| [e3-v1.0.3](https://github.com/ai-primitives-attestations/attestation-lab/releases/tag/e3-v1.0.3) | [51759806239](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51759806239) | Server, publish and fresh-download client passed |

Each run built the synthetic ZIP and inventory twice, compared the bytes,
attested both subjects, staged a draft, verified it, published it and
verified a fresh client download. All three used source commit
`3f02a6377a8c011f678c010002f0159cda0ae6d2`. GitHub reports each published
release as immutable; mutation was not attempted. The release notes and
build-job summary contain client instructions; summary visibility in the
GitHub UI was not independently checked.

For each release the server and client each passed eight cases: one valid
acceptance and seven rejections for altered ZIP, altered inventory, missing or
malformed bundle, wrong root fingerprint, wrong commit and wrong ref. These
are eight scenarios repeated for each role and release, not 48 distinct
scenarios. Rejected cases left no installed destination. The server and client
reports are retained as workflow artifacts.

Separate local clients freshly cloned each tag, installed the pinned CLI,
downloaded its release and verified and extracted it. They used the same
lab-provisioned root and source-commit assumptions as CI, not an independently
administered trust policy. A local check against the third release separately
rejected wrong repository, repository ID, workflow, issuer and predicate for
both subjects; this was not a separate CI server-gate test.

The [negative draft run](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51760119059)
created a real public attestation, replaced its draft bundle with malformed
data, and failed at the server's `Verify draft before publication` step.
Publish and consumer were skipped; the draft remains unpublished. Publication
is also independently disabled for this negative tag, so this does not prove
the verification gate was the only barrier.

The second release's valid evidence was rejected when checked with the third
release's expected ref, without installing a destination. The older release
was also accepted under its own configured ref: exact ref binding does not
provide a trusted minimum version or automatic rollback protection.

The ZIP is 1,113 bytes with SHA-256
`3f98c36f22a78896178fef63287b2ce497edc7ba62b29305145ed958b87bd6fb`;
the 977-byte inventory has SHA-256
`7dd9a49f904dfcbbca8224c04b2208036628aba3be5c9252d11a03e5c72dd6af`.
These bytes were identical across all three releases. Provenance bundles were
11,684-11,829 bytes; each root snapshot was 39,439 bytes. The third bundle
contains a transparency-log inclusion promise, inclusion proof and checkpoint;
their presence alone is not evidence of independent monitoring or of which
individual checks the pinned CLI performs. The reported digests are
observations, not an independent authentication channel.

## Measurements and tradeoffs

| Release | Tests | Authorization | Build and attest | Draft staging | Server gate | Publish | Client | Total elapsed |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| e3-v1.0.1 | 6 s | 11 s | 13 s | 6 s | 17 s | 12 s | 9 s | 101 s |
| e3-v1.0.2 | 8 s | 5 s | 16 s | 13 s | 13 s | 13 s | 10 s | 105 s |
| e3-v1.0.3 | 10 s | 5 s | 15 s | 13 s | 8 s | 15 s | 13 s | 111 s |
| Median | 8 s | 5 s | 15 s | 13 s | 13 s | 13 s | 10 s | 105 s |

Job times include setup and tests; elapsed time includes scheduling. Three
small runs are not a benchmark. Separate signing, downloading, network call
counts, monetary cost and engineering effort were not measured.

GitHub's hosted attestation avoids operating E2's local signing services
and binds provenance to a workflow identity, but adds dependence on GitHub
and public Sigstore and discloses metadata to an immutable public log.
The App bot provides a non-personal triggering identity, not anonymity.
The in-toto statement uses SLSA provenance format; it is not an in-toto
layout/link chain, a separate Cosign blob signature or proof of a SLSA level.

## Repeat the client cases

Follow the [client instructions](../docs/e3-release-notes.md) for
`e3-v1.0.3`, then run the test harness in the cloned directory with the same
independently provisioned policy values:

```sh
python3 tests/test_e3_live.py --gh tools/gh --evidence-dir downloaded \
  --trust-root-sha256 "$E3_ROOT_SHA256" --source-commit "$E3_SOURCE_COMMIT" \
  --source-ref refs/tags/e3-v1.0.3 --role client --report e3-client-results.json
```

For this experiment only, using the observed values above reproduces the
lab-only trust assumption; it does not authenticate them. The third release
has tag-specific instructions in its release notes. The command above runs
the eight client cases; it does not reproduce the separate local identity
checks or the malformed draft.

## Trust and remaining work

- The root snapshot SHA-256
  `b751601b8a079b8cbacff365715fa4f4dd769f90aed105cf517debc3903fcd91`
  was fetched through the pinned CLI/TUF and matched across fetches. It was
  explicitly accepted as a **lab-only bootstrap assumption**, not
  independently authenticated. Release assets and workflow inputs are not
  independent trust channels. CLI pins are bootstrap integrity checks, not
  independently authenticated binary provenance.
- GitHub-hosted jobs share a trust domain. The server gate requires
  contents-write access, and a tag can change between checks; later checks
  cannot undo a transparency entry. Local clients use the same verifier and
  trust assumptions, not an independently administered consumer.
- The mandatory policy is not established: independently provisioned policy,
  freshness, rollback prevention, automatic revocation, current offline
  ownership and content safety remain unproven. Safe extraction does not
  approve content, and workflow-controlled claims can be misleading.
- A validly attested unsafe archive, transparency-proof removal, current
  trust-root freshness, online outage/recovery and E3-specific release or
  tag mutation remain untested. Do not equate bundle verification with global
  transparency-log consistency monitoring.

Before combining stacks, resolve how trust policy, version freshness and
incident recovery will be administered independently. E4 can then evaluate
whether an additional signature provides useful assurance without assuming
independence from shared infrastructure.

See the [policy evaluation](e3-policy-evaluation.json), [playbook](../docs/e3-playbook.md),
[client instructions](../docs/e3-release-notes.md) and
[preliminary interoperability findings](e3-verifier-feasibility.md).
