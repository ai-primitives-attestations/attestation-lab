# E4 combined evidence: simulation playbook

This non-signing experiment combines existing E2 Cosign bundles with existing
E3 GitHub provenance for the same synthetic package. It creates no attestations
or release. The [findings](../results/e4-local.md) distinguish evidence
composition from independent trust.

## Client and server check

Download the public E2 and E3 evidence:

```sh
mkdir -p /path/to/e2 /path/to/e3
gh release download e2-v1.0.5 --repo ai-primitives-attestations/attestation-lab --dir /path/to/e2
gh release download e3-v1.0.3 --repo ai-primitives-attestations/attestation-lab --dir /path/to/e3
```

Install the pinned Cosign and GitHub CLI through this repository's existing
scripts, then run both simulated roles:

```sh
python3 tests/test_e4.py \
  --cosign /path/to/cosign-linux-amd64 --gh /path/to/tools/gh \
  --e2-evidence /path/to/e2 --e3-evidence /path/to/e3 \
  --role both --report /path/to/e4-results.json
```

The harness compares exact SHA-256 digests for the ZIP and inventory before
verification. It first checks E2 signatures, certificate identity, transparency
and timestamp evidence. It then checks E3 attestations with the pinned GitHub
CLI, repository, workflow, source commit/ref and predicate constraints. Safe
extraction occurs only after both checks pass. A pre-existing destination
prevents installation.

The six matrix cases for each role are matching evidence, altered E2 subject,
missing E2 bundle, missing E3 bundle, mismatched package subjects and an
existing destination. Missing evidence, altered bytes and mismatched subjects
fail closed.

## Trust boundaries

E2 uses a synthetic issuer and synthetic trust material. E3 uses GitHub-hosted
attestations and public Sigstore evidence. Both depend on the same package
bytes, lab repository and local verifier assumptions. Their checks are separate
evidence mechanisms, not independent authorities. E3 workflow predicate fields
remain workflow-controlled claims. Shared infrastructure, release plumbing,
runner compromise and synchronized trust failures are not excluded.

The matrix does not establish Rekor global consistency, independent witnesses,
freshness, revocation, content safety or a SLSA level. PURL and SPDX inventory
ideas from the FOSDEM 2026 talks may be useful later as separate composition
and policy experiments; they do not replace the two checked signatures.
