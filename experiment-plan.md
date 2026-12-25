# Attestation and provenance experiment plan

Status: E0-E9 are complete as local or public experiments as recorded below.
E0 establishes an unsigned control; E1-E3 establish signing/provenance
experiments with explicit policy gaps; E4-E9 add composition, layout,
distribution, offline and OCI comparisons. E7's public namespace check is
explicitly limited by hosted-runner policy. E9 package visibility is not
claimed public until anonymous pull succeeds. Updated: 2026-12-25.

An E3 follow-up locally simulates TUF policy distribution, rollback and
targets-key rotation; it does not establish independent bootstrap or client
state recovery. See [the findings](results/e3-tuf-local.md). A subsequent
[operator recovery simulation](results/e3-tuf-recovery-local.md) models
provisioned root and freshness floors but does not establish an independently
authenticated, fresh operator record or protected storage.
The [live checkpoint follow-up](results/e3-checkpoint-local.md) tests an
online authority as a separate process, including outage and state loss;
it does not establish independent administration or durable monotonic state.
[E4 combined evidence](results/e4-local.md) requires matching E2 and E3
checks for the same package bytes; it does not establish that either
authority is independent of the lab or GitHub trust domain.
[E5 in-toto chain](results/e5-local.md) verifies a two-step signed layout
and link chain; the layout owner and functionary keys are synthetic and
co-generated on one host.
[E6 mirror ingest](results/e6-local.md) verifies an exact-byte mirror of
existing evidence and keeps mirror promotion separate from original producer
attestation.
[E7 offline verification](results/e7-local.md) prefetches the exact verifier,
bundle, archive, inventory and trusted root, then uses a network-unshared
Bubblewrap sandbox for server/client verification.
[E8 reusable builder comparison](results/e8-local.md) compares inline and
reusable workflow builds. It demonstrates reproducible bytes, not an
independent builder or SLSA Build level.
[E9 OCI layout experiment](results/e9-local.md) exports the same synthetic
subjects to a local OCI layout and distinguishes mutable tags from manifest
digests. Public GHCR publication remains separate and approval-bound.

## 1. Objective and boundaries

Evaluate practical combinations of artifact signing, provenance, transparency,
distribution and consumer policy for synthetic AI-asset bundles. Each experiment
must exercise a complete CI-to-consumer flow and produce reproducible evidence
before its conclusions are considered proven. The goal is to inform a later
system design, not to change AI Primitives Hub or claim that a prototype is a
production integration.

Work one use case at a time, keeping the dataset and test harness comparable.
Start with GitHub Releases; add other distribution options only in their own
experiments. Use the public `ai-primitives-attestations` organization if and
when a public experiment is ready. Do not copy internal documents, production URLs, source code,
secrets, actual customer data or personal details into the public organization.
GitHub activity, commits, workflows, release metadata, and public transparency
records can expose account or identity information even if files contain none:
inspect these before publishing; do not claim anonymity if it cannot be ensured.
Public transparency entries cannot be treated as deletable test data.

The existing research provides hypotheses, not independent evidence. In
particular, a signature alone is not build provenance; an in-toto statement is
not proof that its claims are true; and a signed artifact is not necessarily
safe, authorized, fresh or correctly built.

## 2. Research questions and comparison

1. Can an independent client prove the exact downloaded bytes came from an
   authorized identity or workflow and were not altered?
2. Which provenance and intermediate supply-chain claims can the verifier
   actually validate, and which remain assertions by the producer?
3. What changes if we use a managed key, keyless signing, GitHub attestations,
   an in-toto layout, or a combination?
4. Can a server verify on ingestion and a separate client verify on download,
   including without network access? What trust material must each hold?
5. What happens when evidence is missing, a version is replaced or rolled back,
   a signer changes, services are unavailable, or trust material is stale?
6. What is the operational cost, privacy exposure, portability, developer
   experience and incident response burden?

### Proposed sequence

| ID | Single primary question | Signing / evidence | Distribution | Hypothesis, not a result | Incremental effort |
|---|---|---|---|---|---|
| E0 | Can we reproduce and safely transport the same bundle? | SHA-256 manifest only; explicitly unsigned control | GitHub Releases | A digest detects accidental change only when the expected digest is independently trusted. | 1-2 person-days |
| E1 | Can a separately trusted key authenticate a release? | Cosign blob signature, dedicated test key | GitHub Releases | Simple offline verification, with key custody, rotation and compromise obligations. | 2-3 days |
| E2 | Can CI identity replace a long-lived signing key? | Cosign keyless, Sigstore bundle, Fulcio and Rekor | GitHub Releases | Exact OIDC issuer and workflow identity plus transparency support portable verification; online services and public metadata are tradeoffs. | 2-3 days |
| E3 | Can GitHub attest the build and can consumers enforce it? | GitHub Actions artifact attestation, in-toto statement, SLSA provenance | GitHub Releases and GitHub attestation API | GitHub-native provenance is convenient, but policy must constrain signer and source and cannot assume every predicate claim is independent. | 2-4 days |
| E4 | Does combining a package signature and provenance add useful assurance? | E2 Cosign signature **and** E3 GitHub provenance | GitHub Releases | Independent mandatory checks may improve policy coverage, but add dependencies and do not imply independent trust roots. | 2-3 days |
| E5 | Can we verify a multi-step chain, not just one build statement? | in-toto signed layout and step link metadata; an authenticated final artifact | GitHub Releases | A separately trusted layout and verified links enforce declared steps and material/product relationships, at additional management cost. | 3-5 days |
| E6 | Can an independent mirror enforce and preserve evidence? | Repeat a selected winning stack; retain upstream evidence | Synthetic file-backed mirror or local HTTP service | Ingest verification plus independent client verification should prevent the mirror from silently changing accepted bytes. | 2-4 days |
| E7 | Can we trust and use an already released artifact offline? | Selected bundle and explicitly provisioned trusted roots | Disconnected client, using E2 and E3 evidence separately | Offline verification is possible with pre-provisioned material, but cannot provide live revocation or current repository-name ownership. | 2-3 days |
| E8 | Does a hardened reusable build improve the SLSA posture? | GitHub attestation from pinned reusable workflow | GitHub Releases | Assess actual builder and workflow isolation against the selected SLSA requirements; reusable workflow alone is not proof of a level. | 3-5 days |
| E9 | Can an OCI registry carry the same artifact and evidence? | Selected signature/attestation stack | GHCR OCI artifact | OCI distribution may improve attachment/discovery, with registry tooling and support tradeoffs. | 2-4 days |

Efforts are rough implementation-and-validation estimates for one experienced
engineer, not measurements or commitments; include one review cycle, exclude
access delays and external service outages. E0-E3 establish the baseline. E4-E9
are conditional on findings; record a reason for skipping any experiment.
E1-E3 compare different evidence, not equivalent security guarantees. E5
distinguishes the in-toto **attestation statement format** used by E3 from
in-toto **layout/link supply-chain verification**. E8 evaluates the SLSA
specification and version explicitly; it must not assign a level based only on
the presence of an attestation.

## 3. Shared synthetic fixture and threat model

Use the same small, public-safe fixture in every experiment:

- One synthetic collection with two inert Markdown primitives, a manifest,
  a non-executable resource, documentation and fixed test data. No network
  actions, real instructions or personal identities.
- One versioned, deterministic ZIP and an inventory recording normalized
  relative paths, file sizes and SHA-256 digests. Fix archive ordering,
  timestamps, permissions and tool versions; verify the exact ZIP bytes by
  building twice from the same commit in clean environments. If a builder
  cannot reproduce the ZIP, report it as a failure, not a signing failure.
- Synthetic cases for an extra entry, missing entry, traversal, absolute path,
  symlink, duplicate path and oversized/uncompressed data. Generate unsafe
  archives only in isolated temporary directories; never extract them
  unsafely. Integrity verification and safe extraction are separate checks.
- Use a small deliberately modified artifact and evidence for negative cases.
  Avoid publishing modified versions as real releases.

Trust boundaries: source and workflow -> build runner -> signer and evidence
service -> release or mirror -> verifier -> extraction/install destination.
Assume the distribution endpoint, archive, adjacent public key and client
network may be untrusted. Trust roots and policy must be provisioned separately
from the artifact; a public key downloaded from the same release is not by
itself an authorization decision. A compromised trusted workflow can still
produce authentic malicious content. No experiment should imply that scanning,
signing, provenance, or a transparency entry establishes content safety.

## 4. End-to-end protocol for every experiment

E0 is a clearly marked unsigned negative control; it intentionally cannot
demonstrate authenticated origin or satisfy signature-required tests. Each
other experiment independently supplies the following:

1. **Prepare:** document hypothesis, pinned dependency versions, the expected
   trust root, exact identity and policy, required permissions and services.
   Record the baseline commit and policy version. Do not use production
   credentials or production infrastructure.
2. **Build in CI:** check out the intended immutable commit, validate the
   synthetic inputs, build the ZIP twice and compare, calculate inventory and
   checksums. Capture materials, tools, build inputs and outputs without
   claiming that an arbitrary inventory is an SBOM. If an SBOM is generated,
   declare its format, subject, scope and omissions.
3. **Authenticate:** generate the experiment-specific signatures and/or
   attestations for the precise ZIP and any independently consumed manifest.
   Make clear which outputs are signed directly and which are covered through
   an authenticated manifest. Never imply that signing a checksum authenticates
   other files unless the verifier checks their relationship.
4. **Server gate:** a separate CI job, acting as the publishing server, obtains
   the bytes and evidence, independently loads trust policy and verifies all
   required signatures, provenance and content inventory before publishing.
   E6 adds an actual synthetic ingest/mirror server. Negative tests must show
   rejection prevents the publish/ingest step.
5. **Release:** stage all assets in a GitHub draft release, publish only after
   the gate passes, then download the published assets afresh. Enable and
   verify GitHub immutable-release protections where available; if unavailable,
   record the gap and do not assert equivalent immutability. Document the
   tag-to-commit binding and demonstrate rejection of a conflicting version.
6. **Independent consumer:** in a clean, separate process/environment, acquire
   artifacts and evidence from the release, use separately provisioned policy
   and roots, validate all required relationships, then safely extract to a
   temporary destination. Do not trust CI's earlier success as proof. Show the
   server and client decisions separately.
7. **Evidence:** publish only sanitized synthetic assets and record workflow
   run and release URLs, tested commit, tool versions, SHA-256 digests, exact
   policy version, machine-readable positive and negative outcomes, timing and
   limitations. Store complete reproducer instructions and a concise summary.

Pin third-party Actions by reviewed immutable commit, use least-privilege
per-job permissions, separate pull-request execution from publishing privileges,
and protect release refs as far as the organization permits. Document runner
and dependency trust; do not use untrusted PR code with release credentials.

## 5. Verification policy and required test matrix

Policy defaults to **deny** for a required check that is missing, invalid,
unsupported or unavailable. Record `pass`, `fail`, or `blocked`, the reason
and which component made the decision. Include an optional advisory mode only
if explicitly labelled as non-enforcing; never call it verification success.

For the relevant stack, bind all of: actual ZIP digest and subject, expected
predicate type, OIDC issuer and exact signer identity/workflow or separately
trusted public key, source repository and immutable commit/ref, approved
workflow version/builder where supported, and permitted release version.
Specify what each verifier really checks. A repository/owner-only match is not
equivalent to checking an approved workflow. Treat predicate fields controlled
by workflow code as claims rather than independently authenticated facts.
Enforce freshness/rollback with a separately trusted version policy or
checkpoint; a valid old signature alone does not establish freshness.

Run each applicable test against both the server gate and the independent
client, unless the table says otherwise. The harness must assert a nonzero
exit, no publication or install, and a recorded reason for every rejection.
Mark stack-specific tests not applicable with a reason; do not count them as
passes.

| Case | Expected result |
|---|---|
| Valid artifact, evidence and pinned policy | Accept; installed files match the authenticated inventory. |
| Changed ZIP or substituted evidence | Reject before publication/install. |
| Missing, truncated or malformed signature/attestation | Reject. |
| Valid signature by an untrusted key or identity; wrong issuer or workflow | Reject. |
| Mismatched source commit/ref, provenance subject or required predicate type | Reject when the stack supports the claimed check; otherwise report gap. |
| Missing required in-toto step, altered link, wrong layout signer or material/product mismatch | E5 rejects. |
| Unsafe archive with otherwise valid authentication | Safe extraction rejects and writes nothing outside the isolated destination. |
| Old but valid release against a newer trusted minimum/checkpoint | Reject as rollback; show behavior when freshness state is unavailable. |
| Conflicting version, modified release asset or moved tag | Reject at policy/gate; separately record what GitHub actually prevents. |
| Missing transparency proof, untrusted root or stale/offline trust material | Reject when required, or explicitly report the documented offline limitation. |
| Network outage during online verification | Fail closed; E7 tests pre-provisioned offline verification separately. |
| Server accepted, then distribution content altered | Independent client rejects before extraction. |
| Legitimate test key rotation / revoked or retired key policy | New approved key accepted; old key rejected after policy update. Document that offline clients cannot learn changes automatically. |
| Validly signed unsafe or misleading content | Authentication can pass; content/safety policy must make a separate decision. |

For each stack capture what the verifier actually proves about Rekor: an
inclusion proof, a signed inclusion promise, a live lookup and/or checkpoint
validation are distinct. Do not claim global consistency monitoring merely
because a bundle verifies. Use public Rekor only with fully synthetic public
metadata.

## 6. Per-experiment execution notes

- **E0:** Publish the digest control alongside the bundle and explicitly show
  that replacing both yields no trusted authenticity guarantee. Do not promote
  it as a secure signature alternative.
- **E1:** Generate a dedicated ephemeral test key using an approved local
  procedure; place the private key only in a dedicated secret store for the
  experiment, never in the repository or release. Pin the public-key
  fingerprint in independently provisioned consumer policy. Measure
  generation, access control, rotation and recovery; destroy the test key per
  the documented procedure. State whether Rekor is used or intentionally not.
- **E2:** Sign the ZIP with Cosign keyless in a trusted GitHub workflow; retain
  its Sigstore bundle and constrain the exact certificate identity and issuer.
  Verify the inclusion evidence actually supported by the pinned tool and
  inspect what identity metadata is public before any signing. The selected
  privacy-preserving variant uses a synthetic local issuer, not GitHub OIDC;
  its three release repetitions do not test real GitHub OIDC identity.
- **E3:** Use GitHub's artifact-attestation action with the minimum permissions
  needed. Verify using `gh attestation verify` scoped to the repository and
  signer workflow, plus source constraints supported by the pinned CLI. Retain
  the attestation bundle and inspect verified output; distinguish certificate
  claims from workflow-controlled predicate fields. Attestation of the ZIP
  is a signed provenance claim, not automatically a separate Cosign blob
  signature.
  A later, separate source-provenance experiment may evaluate the
  [SLSA Source Tool](https://github.com/slsa-framework/source-tool) and Git
  notes for discovery. Notes are mutable and do not establish freshness or
  replace signature, identity, subject and policy verification. The tool is
  an in-development proof of concept; assess privacy and setup side effects
  before using its GitHub integration or creating public attestations.
- **E4:** Require both E2 and E3 checks for the same ZIP digest. Test removal
  and substitution of each independently. Record shared identity and trust
  infrastructure; do not count these as fully independent authorities.
- **E5:** Establish a separately trusted layout owner and authorized test
  functionaries. Record at least two meaningful steps (e.g. validate and
  package), their materials/products and signed link metadata. Verify the
  signed layout, authorized steps and artifact rules, and bind the final
  product to the released ZIP. Document any trust placed in each runner.
- **E6:** Import a release into a small isolated synthetic service. At ingest,
  reject invalid evidence; store exact bytes and evidence, and serve them
  without re-signing. An independent client verifies the original producer
  identity after a fresh download. Separately test a mirror-signed promotion
  statement if needed; it must not replace producer provenance.
- **E7:** Prefetch the exact artifact, evidence, tool and trusted-root snapshot
  in an online setup step. Disable network access during the actual test and
  record root acquisition, snapshot date and update procedure. For GitHub
  offline bundles, compare the authenticated repository ID against a
  previously trusted ID; name alone does not prove present-day ownership.
- **E8:** Compare the baseline builder with a pinned, independently controlled
  reusable workflow. Map observed controls and missing evidence to the exact
  SLSA version and Build requirements; include source controls separately.
  Any Build L3 assertion needs supporting platform isolation evidence.
- **E9:** Preserve the same fixture and policy while publishing to GHCR as an
  OCI artifact. Prove what the chosen tooling stores, discovers and verifies;
  pin digests rather than assuming mutable tags provide integrity.

## 7. Deliverables and experiment record

Recommended initial public topology: one repository
`ai-primitives-attestations/attestation-lab` with `fixtures/`, `experiments/`,
`policies/`, `.github/workflows/`, `docs/` and `results/`. Each experiment is
self-contained: it declares its dependencies and can be run and verified
without running earlier experiments, even if it reuses versioned fixtures.
Create a separate repository only when an experiment requires a genuinely
separate trust boundary. Do not create public repositories, publish a release,
or submit entries to a public transparency log until the public identity and
content checks have passed.

Each completed experiment provides:

1. README: question, architecture diagram, prerequisites, setup, exact
   commands, expected outputs, independent verification and cleanup.
2. CI workflow, pinned tools and synthetic dataset; release asset inventory and
   explicit evidence/subject mapping.
3. Machine-readable result matrix with case IDs, observed outcome, expected
   outcome, reason, tool version and evidence link; CI must fail on mismatch.
4. Playbooks for onboarding a verifier, normal release, incident/compromise,
   key or identity rotation, unavailable service, offline root refresh,
   failed verification, rollback and recovery.
5. A sanitized results summary: measured durations, resource/cost estimates,
   failure results, limitations, security assumptions, pros/cons, decision and
   remaining unknowns. Keep hypotheses separate from observations.
6. GitHub release containing the ZIP, authenticated inventory, relevant
   signatures/attestation bundles and verification instructions. Avoid
   recursive signing of evidence: document what is authenticated and how.

## 8. Measurement, decision and milestones

Run three clean, successful repetitions per experiment where services permit;
record individual runs and median build, signing, publish, server verification,
download and client verification durations. Record artifact/evidence bytes,
number of required services and trust roots, network calls, operational steps,
runner minutes and observed or estimated costs with assumptions. Record flaky
runs and rate limits rather than excluding them silently. Use the same fixture,
runner class and measurement definitions; report deviations. Keep measured
times separate from implementation effort estimates.

Evaluate each candidate across authenticity, provenance completeness,
transparency, isolation, content safety, offline operation, portability,
privacy, availability, usability and lifecycle/incident operations. Record
explicit tradeoffs and a recommendation only after tests pass; no numerical
score can substitute for mandatory security gates.

Milestones:

1. Review this plan and public-data constraints; establish permitted accounts,
   tooling and GitHub capabilities. No public artifacts yet.
2. Implement and validate E0 as the common release and consumer harness.
3. Run E1, E2 and E3 individually, in order, and publish comparable evidence.
4. Review the baseline findings; select follow-on experiments, starting with E4
   or E5 according to the unanswered question.
5. Run chosen distribution/offline/hardening experiments and prepare an
   evidence-backed decision record. Production integration is a separate
   decision and is out of scope.

An experiment is complete only when clean CI publishes a release, the separate
server and client positive/negative checks behave as specified, evidence and
reproduction steps are available, and limitations are recorded. E0 is complete
only as an explicitly unauthenticated control. A blocked service, permission or
identity/privacy prerequisite is recorded as **blocked**, not passed.

## 9. References

- [GitHub artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations)
- [Generating GitHub artifact attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations)
- [GitHub CLI attestation verification and policy options](https://cli.github.com/manual/gh_attestation_verify)
- [Offline attestation verification and repository IDs](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/verify-attestations-offline)
- [GitHub immutable releases](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases)
- [Cosign blob signing](https://docs.sigstore.dev/cosign/signing/signing_with_blobs/)
- [Cosign verification](https://docs.sigstore.dev/cosign/verifying/verify/)
- [Rekor transparency log](https://docs.sigstore.dev/logging/overview/)
- [in-toto specification](https://github.com/in-toto/specification/blob/master/in-toto-spec.md)
- [SLSA specification, approved version 1.2](https://slsa.dev/spec/v1.2/)
- [AI Primitives Hub publishing guidance](https://github.com/AmadeusITGroup/prompt-registry/blob/main/docs/author-guide/publishing.md)
- [AI Primitives Hub security scanning](https://github.com/AmadeusITGroup/prompt-registry/blob/main/docs/user-guide/security-scanning.md)
