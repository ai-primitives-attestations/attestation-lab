# E3 GitHub provenance: first release findings

Status: one end-to-end release exercised on 2026-12-25. This is an initial
observation, not a completed three-run comparison or a production policy.

## Evidence

The [E3 run](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51691030684)
built the synthetic ZIP and inventory twice, attested both subjects, staged
a draft, verified it, published it and verified a fresh client download.
GitHub reports [e3-v1.0.1](https://github.com/ai-primitives-attestations/attestation-lab/releases/tag/e3-v1.0.1)
as immutable. The API flag was observed; mutation was not attempted. The
release and build-job summary contain client instructions; summary visibility
in the GitHub UI was not independently checked.

The server and client each passed eight cases: one valid acceptance and
seven rejections for altered ZIP, altered inventory, missing or malformed
bundle, wrong root fingerprint, wrong commit and wrong ref. These are eight
scenarios repeated for each role, not 16 distinct scenarios. Rejected cases
left no installed destination. The server and client reports are retained as
workflow artifacts.

A separate local client freshly cloned the tag, installed the pinned CLI,
downloaded the release and successfully verified and extracted it. This
replay used the same lab-provisioned root and source-commit assumptions as
CI; it is not an independently administered trust policy.

The ZIP is 1,113 bytes with SHA-256
`3f98c36f22a78896178fef63287b2ce497edc7ba62b29305145ed958b87bd6fb`;
the 977-byte inventory has SHA-256
`7dd9a49f904dfcbbca8224c04b2208036628aba3be5c9252d11a03e5c72dd6af`.
The provenance bundle is 11,829 bytes and the trusted-root snapshot 39,439
bytes. These observations are not an independent authentication channel.

## Measurements and tradeoffs

| Tests | Authorization | Build and attest | Draft staging | Server gate | Publish | Client | Total elapsed |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 6 s | 11 s | 13 s | 6 s | 17 s | 12 s | 9 s | 101 s |

Job times include setup and tests; elapsed time includes scheduling. This
single small run is not a benchmark. Separate signing, downloading, network
call counts, monetary cost and engineering effort were not measured.

GitHub's hosted attestation avoids operating E2's local signing services
and binds provenance to a workflow identity, but adds dependence on GitHub
and public Sigstore and discloses metadata to an immutable public log.
The App bot provides a non-personal triggering identity, not anonymity.
The in-toto statement uses SLSA provenance format; it is not an in-toto
layout/link chain, a separate Cosign blob signature or proof of a SLSA level.

## Trust and remaining work

- The root snapshot SHA-256
  `b751601b8a079b8cbacff365715fa4f4dd769f90aed105cf517debc3903fcd91`
  was fetched through the pinned CLI/TUF and matched across fetches. It was
  explicitly accepted as a **lab-only bootstrap assumption**, not
  independently authenticated. The release and workflow inputs are not
  independent trust channels. CLI pins are bootstrap integrity checks, not
  independently authenticated binary provenance.
- GitHub-hosted jobs share a trust domain. The server gate requires
  contents-write access, and a tag can change between checks; later checks
  cannot undo a transparency entry. The local client uses the same verifier
  and trust assumptions, not an independently administered consumer.
- The mandatory policy is not established: independently provisioned policy,
  freshness, rollback prevention, automatic revocation, current offline
  ownership and content safety remain unproven. Safe extraction does not
  approve content, and workflow-controlled claims can be misleading.
- Two further clean repetitions and the actual malformed-draft gate remain
  outstanding. Each new attestation creates an irreversible public entry and
  requires its own appropriate privacy approval. Wrong repository, workflow,
  issuer, predicate and repository ID were tested against a separate public
  interoperability fixture, not this release.

See the [playbook](../docs/e3-playbook.md), [client instructions](../docs/e3-release-notes.md)
and [preliminary interoperability findings](e3-verifier-feasibility.md).
