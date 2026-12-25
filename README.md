# Attestation lab

- [E0: unsigned release baseline](docs/e0-release-notes.md)
- [E1: self-managed Cosign signing](docs/e1-release-notes.md)
- [E2: isolated keyless feasibility](results/e2-local-feasibility.md)
- [E3: GitHub provenance privacy preflight](docs/e3-preflight.md)

## E3: GitHub provenance

Three synthetic releases passed the server gate and fresh-download client
verification; a malformed draft was rejected. The trust root was accepted as
a lab-only assumption, not independently authenticated; policy gaps remain. See the
[findings](results/e3-github.md), [playbook](docs/e3-playbook.md)
and [verifier feasibility findings](results/e3-verifier-feasibility.md).

The [local TUF policy simulation](results/e3-tuf-local.md) tests version
floors, metadata rollback and synthetic targets-key rotation. It is not an
independently administered trust service or a completed CI release.
The [operator recovery simulation](results/e3-tuf-recovery-local.md) tests
independently assumed root and freshness floors after cache loss; a stale
operator record remains a demonstrated gap. Reproduce it with the
[recovery playbook](docs/e3-tuf-recovery-playbook.md).
The [live checkpoint simulation](results/e3-checkpoint-local.md) adds an
online freshness check and tests the residual authority-state rollback gap.
[E4 combined evidence](results/e4-local.md) requires both E2 Cosign bundles
and E3 GitHub provenance to verify the exact same package subjects.
The [E5 in-toto chain](results/e5-local.md) verifies a signed layout and two
authorized functionary links before safely extracting the final ZIP.
The [E6 mirror ingest](results/e6-local.md) serves exact existing evidence
through a local mirror and verifies original producer provenance on download.
The [E7 offline verification](results/e7-local.md) prefetched the CLI,
release evidence and trusted root, then verified with network access disabled.
The [E8 reusable builder comparison](results/e8-local.md) compares baseline
and reusable-build outputs and records missing SLSA Build evidence.
The [E9 OCI layout experiment](results/e9-local.md) builds a local synthetic
OCI image and checks exact subjects, mutable tags and digest-pinned layouts.
The [final decision record](results/decision-record.md) summarizes verified
results, residual gaps and the recommended next production decisions.

## E2: isolated keyless feasibility

Three synthetic releases have passed their GitHub server and fresh-download
client checks. The local signer uses a synthetic OIDC issuer, Fulcio,
certificate transparency, Rekor, a timestamp authority and Cosign; it does
not test GitHub's OIDC identity or meet the shared mandatory policy. See the
[GitHub findings](results/e2-github.md), [feasibility results](results/e2-local-feasibility.md) and
[release instructions](docs/e2-release-notes.md).

## E1: self-managed Cosign signing

Three CI-to-release and independent-client runs passed. See the
[E1 findings](results/e1-github.md) for evidence, trust assumptions and
remaining policy gaps. A signature is not provenance or content safety.

## E0: unsigned release baseline

**Status: E0 has been exercised locally and through one GitHub release.** See
[the observed results](results/e0-github.md) for evidence and outstanding
gaps. This synthetic experiment is not an authentication system.
Its ZIP and inventory are unsigned: anyone able to replace both can make the
checks pass. No signer, provenance, freshness or safe content is established.

The fixture is a self-contained synthetic collection format, not a claim of
compatibility with any production system. Python 3.10+ and the standard
library are sufficient for local execution. No secrets or network are needed.

## Run locally

From this directory:

```sh
python3 tests/test_e0.py --report out/results.json
python3 e0.py build --source fixtures/collection --output out/bundle
python3 e0.py verify --archive out/bundle/synthetic-collection-1.0.0.zip \
  --inventory out/bundle/inventory.json --destination out/verified
```

Use a fresh destination for every verification. The tests build from two
independent fixture copies, exercise both server and client processes, and
write machine-readable outcomes. The deliberate `unsigned-replacement`
case **passes** to demonstrate the missing trust anchor. Cases requiring a
signature, signer identity, provenance, release or live service are not
applicable locally and are not counted as passes.

For a fresh client downloading the published release, follow the
[release verification instructions](docs/e0-release-notes.md).

Verification checks the ZIP digest, inventory membership, per-file digests,
size limits and safe paths/types. It stages extraction before moving the
result into a previously nonexistent destination. It assumes the caller
controls the destination's parent directory and prevents concurrent
modification of its input files; it is a lab tool, not a hardened installer.
It rejects links, explicit ZIP directory entries and unsupported compression.
Failures exit nonzero and do not install a destination.

## GitHub flow

The workflow builds and runs tests, then a separate server job
verifies the package. Only a `v1.0.0` tag initiates publication: a publishing
job stages a draft, downloads and compares its assets, verifies them again,
then publishes; a clean consumer job downloads and verifies the release.
The workflow records whether GitHub reports the release immutable. It does
not enable immutability and must not be described as doing so.

The observed run and duplicate-release rejection are documented separately.
If publication fails after draft creation, leave the draft
unpublished and investigate; do not silently overwrite an existing version.
Workflow logs and release metadata are public when the repository is public.

## Interpreting results

The inventory is a list of relative paths, sizes and SHA-256 values plus the
ZIP digest. It is not signed and is not an SBOM. The controls only compare
the bytes with the supplied inventory and do not prove who produced either.
An attacker who can replace both is deliberately accepted in this experiment.
Later experiments must supply and independently provision an actual trust root.
The workflow's build metadata, test report and documentation are also unsigned
and are published for observation, not as authenticated evidence.
GitHub documents an automatically generated release attestation for immutable
releases; E0 does not verify it or treat it as package provenance.

See [the E0 playbook](docs/e0-playbook.md) for operation and failure handling.
