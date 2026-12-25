# E3 verifier feasibility

Status: preliminary verifier work predating the first E3 release; no new
attestation was created for the checks described here. See the
[first-run findings](e3-github.md) for subsequent results.

On 2026-12-25, the pinned GitHub CLI 2.104.0 verified a pre-existing public
[`cli/cli` release artifact](https://github.com/cli/cli/releases/tag/v2.104.0)
using its downloaded attestation bundle and a separately fetched public
trusted-root snapshot. This was an interoperability fixture, not evidence
about the lab's own workflow or build. Verification also succeeded with
inherited credentials removed. Twelve interoperability cases passed: valid
evidence was accepted, while changed bytes, wrong repository or repository
ID, workflow, source commit, source ref, missing or malformed bundle, wrong
root, issuer and predicate were rejected. A matching repository ID and
statement type were read from the verified result.

The lab's preliminary verifier also passed five focused orchestration tests
using mocked CLI results, including rejection before extraction if the
inventory attestation fails. The shared E0 extraction suite passed 27/27
checks. Mock results do not prove GitHub generated the intended E3 bundle.

The tested CLI archive SHA-256 was
`98cb101ad87dbbd3f6b2f2bfcbd43197ccd07643140121d8a9cfaa91eadbc24e`,
and its extracted Linux x86_64 binary SHA-256 was
`fca7ac8a8386e3ad65c9a96a96cbf272d1dcc4f76de174dae91d54e50729e240`.
These pins are bootstrap integrity checks, not independent binary provenance.
Two separate trusted-root fetches produced identical bytes during this
observation; this does not guarantee future snapshots will match or stay
current.

To repeat the interoperability cases, download the named release archive,
then use `gh attestation download` and `gh attestation trusted-root` to place
the bundle and `trusted-root.jsonl` in a separate fixture directory. Install
the pinned CLI with `scripts/install-e3-gh.sh`, then run:

```sh
python3 tests/test_e3_public_interop.py --gh /path/to/gh \
  --fixture-dir /path/to/fixture --report /path/to/new-report.json
```

Trust-root acquisition requires an independently trusted bootstrap. The
external release, attestation API and trust snapshot may change or become
unavailable; this fixture is not a permanent guarantee.

At this preliminary stage, real E3 build attestations, release gates and
fresh-download client verification were outstanding. The first-run findings
record their later exercise and the remaining negative matrix, rollback
prevention and independent policy provisioning gaps.
