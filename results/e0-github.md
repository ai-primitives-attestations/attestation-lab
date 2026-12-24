# E0 GitHub findings

Status: one end-to-end unsigned control exercised on 2026-12-24. This is not
proof of publisher authenticity, build provenance or artifact safety.

## Evidence

- [Release v1.0.0](https://github.com/ai-primitives-attestations/attestation-lab/releases/tag/v1.0.0)
  and [successful release workflow](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51604690323).
- Source commit: `d629e7ff3398e3a9403a16129d3cf64d331daa64`.
- ZIP: 1,113 bytes;
  SHA-256 `3f98c36f22a78896178fef63287b2ce497edc7ba62b29305145ed958b87bd6fb`.
- GitHub reported the published release as immutable. The workflow checked
  the tag against the run commit before creating and publishing the draft.
- The release's `results.json` reports 27/27 checks passing on Python 3.12.3.
  Three local repetitions also passed on Python 3.10.12 with the same digest.
- A separate clean GitHub consumer job and a subsequent local download both
  verified and extracted the published ZIP. Changing a downloaded ZIP while
  retaining the inventory caused local verification to fail with no
  destination created.
- An [intentional duplicate-release attempt](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51604895655)
  failed at the publishing gate with `Release already exists; refusing to
  overwrite.` The published release remained immutable with the same ZIP
  digest. The red workflow result is expected for this negative test.

## Observed costs and tradeoffs

The successful run reported approximately 5 seconds for build/tests, 6 for
the server gate, 18 for publication, and 4 for the consumer job; queueing and
setup bring the run from creation to completion to approximately 47 seconds.
These are one run's job timings, not a benchmark. The ZIP is 1,113 bytes and
the unsigned inventory is 977 bytes. Runner cost and rate limits were not
measured. Three full release repetitions were not run; the three repetitions
above were local and concurrent.

The inventory detects a changed ZIP when the inventory remains unchanged.
However, the explicit replacement test demonstrates that replacing **both**
the ZIP and inventory passes. The E0 verifier has no independent trust root.
Release immutability narrows post-publication changes on GitHub but does not
authenticate an arbitrary downloaded ZIP or prove how it was built.

GitHub documents a release attestation for immutable releases. E0 does not
verify that attestation and does not claim that its artifact inventory or
build metadata is signed. Signature, provenance, signer authorization,
offline freshness, outage behavior and key rotation are separate experiments.
The hosted CI gate and test processes simulate server and client roles; they
are not a production registry or production installer. Contents were not
evaluated for safety, and no SLSA level is claimed.
