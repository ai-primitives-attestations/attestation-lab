# E4 combined evidence: local findings

Status: local and public-evidence simulation, not an independent production
policy or completed signed release experiment. The test creates no public
attestations or release changes. See the
[playbook](../docs/e4-playbook.md) and
[machine-readable report](e4-local.json).

## Observed behavior

The public E2 e2-v1.0.5 evidence and public E3 e3-v1.0.3 evidence covered
the exact same package:

- ZIP SHA-256: `3f98c36f22a78896178fef63287b2ce497edc7ba62b29305145ed958b87bd6fb`
- Inventory SHA-256: `7dd9a49f904dfcbbca8224c04b2208036628aba3be5c9252d11a03e5c72dd6af`

A 12-check matrix ran twice for server and client roles with 12/12 outcomes
each time. Each role passed matching evidence and rejected an altered E2
subject, missing E2 evidence, missing E3 evidence, mismatched subjects and an
existing destination. Exact reasons were captured in JSON.

The first pass used the session's pinned Cosign copy and took under a second
in the harness; the repeat used a second independently pinned copy. These are
single local observations, not benchmarks or independence measurements.
E0 also remained 27/27; the existing E3 orchestration and authorization tests
passed 5/5 and 3/3.

The [non-signing GitHub workflow](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51809049217)
passed at commit `3b36cce88b51eba4e60af291367daf62e20167df`. Its downloaded
artifact contained 12/12 passing outcomes: one acceptance and five rejections
for each simulated role. It downloaded existing public E2 and E3 evidence
and did not create a release or attestation.

## Practical finding

Composing two verifiers is useful for enforcing one package's complete
package-policy gate, especially when one evidence source is unavailable or
substituted. It reduces the chance of accidentally verifying unrelated E2
and E3 artifacts. It does not create an independent trust majority:

- E2 is a synthetic issuer, not GitHub OIDC.
- E3 is GitHub-hosted and depends on the lab repository, workflow, runner
  and public Sigstore infrastructure.
- Both share the publication repository and the same package bytes.
- The workflow-controlled E3 predicate fields are not independently verified
  source facts.
- No PURL/SPDX inventory, freshness, revocation, transparency consistency,
  content safety or SLSA level is established.

The first removal or substitution failure points to the affected stack, but
an outage or shared compromise can affect both. A mirror, fallback or
secondary publisher is needed to test genuine independence.

## FOSDEM 2026 relevance

The FOSDEM notes support policy-as-code and standard evidence formats, while
warning that signatures do not prove content safety. E4 is a small
policy-composition experiment and is consistent with that advice. PURL/SPDX
composition and independent rebuilding are valuable later experiments; they
are not prerequisites for proving that E2 and E3 cover the same bytes.
