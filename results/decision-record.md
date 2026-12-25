# Attestation lab final decision record

Status: evidence-backed comparison of E0-E9 synthetic experiments.
This record does not recommend a production deployment or claim a SLSA level.
No AI Primitives Hub configuration or production integration was changed.

## Verified observations

- **E0:** A SHA-256 inventory detects accidental change when the expected
  inventory is separately trusted, but it is explicitly unsigned and provides
  no identity or provenance.
- **E1:** A dedicated Cosign key authenticates a blob and supports offline
  verification, with key custody and rotation obligations.
- **E2:** Keyless synthetic identities and Sigstore evidence increase
  portability, but the synthetic issuer and local trust material do not prove
  GitHub OIDC or an independently authenticated consumer.
- **E3:** GitHub artifact provenance binds a repository workflow and source
  claims to subjects. It is convenient but does not independently establish
  every predicate claim, freshness or content safety.
- **E4:** Requiring E2 and E3 evidence for the same package catches missing or
  mismatched evidence, but both checks share repository and GitHub trust domains.
- **E5:** Signed in-toto layout and functionary links enforce an explicit
  validate/package chain and final subject. Co-generated synthetic keys do not
  prove independent runner custody.
- **E6:** Exact-byte mirror ingest separates distribution promotion from
  original producer verification. A mirror's signature cannot replace the
  producer bundle.
- **E7:** Prefetched, exact evidence supported 10/10 network-disabled checks
  on a local Linux host. GitHub-hosted runners denied namespace creation,
  so public CI recorded a platform-limit report rather than a success.
- **E8:** Baseline and reusable workflow builds produced identical fixture
  bytes. This proves reproducibility only, not platform isolation or a SLSA
  Build level.
- **E9:** Podman built and exported an OCI layout, with exact archive and
  inventory subjects and a manifest digest. Authenticated GHCR push/pull
  passed. Anonymous pull failed, so public package visibility remains
  private/unknown.

## Recommended architecture direction

Use an **evidence-composition policy**, not a central certification claim:

1. Start from a content digest and safe-extraction policy.
2. Require independently provisioned version/freshness state and trust roots.
3. Add producer identity/provenance and explicit policy constraints.
4. Use in-toto layout/link evidence only where multi-step authorization is
   required; keep it separate from GitHub SLSA-format provenance.
5. Use mirrors only as exact evidence stores plus independent client
   verification.
6. Preprovision offline bundles only with an explicit snapshot date,
   acquisition method and recovery/rollback authority.
7. Treat OCI tags as mutable discovery names; verify manifest digests and
   exact subjects, and add signatures/attestations separately.
8. Keep content safety and evaluation evidence independent from cryptographic
   authenticity.

## Decisions for production

- **Cosign keyless and GitHub attestations:** suitable candidates for a
  managed build identity, but require exact issuer/workflow, independent trust
  material, rollback/freshness and private metadata review.
- **Rekor:** useful transparency evidence only after exact inclusion/checkpoint
  behavior and availability tradeoffs are documented; do not claim global
  consistency without independent monitoring.
- **in-toto:** useful for multi-step authorization and evidence relationships,
  with materially higher layout/key governance cost.
- **TUF:** useful for policy distribution and retained-state rollback detection;
  it must be paired with independently current, authenticated bootstrap and
  protected monotonic state.
- **OCI/GHCR:** useful distribution and tooling integration, not an
  authenticity substitute. Public visibility and package retention require
  separate approval.

## Residual gaps

No experiment independently authenticated every trust root or authority.
No real GitHub OIDC private signing run established an independently operated
consumer. No experiment proved automatic revocation, independent transparency
monitoring, an emergency rollback authority, content safety or a SLSA Build
level. E7 public namespace isolation was blocked by hosted-runner policy.
E9 public visibility remains unknown.

The next work should be a production decision record for a single selected
stack, followed by independent key/trust provisioning and an implementation
threat model before using live identities or public attestations.
