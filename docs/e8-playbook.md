# E8 reusable builder comparison

This non-signing experiment compares an inline baseline build with a pinned
reusable GitHub Actions workflow build. It creates no attestations or release.

## Reproduce

Run the local comparison:

```sh
python3 e8.py compare \
  --source fixtures/collection \
  --baseline /path/to/baseline \
  --reusable /path/to/reusable \
  --report /path/to/e8-results.json

python3 tests/test_e8.py \
  --source fixtures/collection --role both \
  --report /path/to/e8-matrix-results.json
```

The baseline and reusable directories are built independently with the same
`e0.build` implementation and synthetic fixture. The verifier compares exact
ZIP and inventory bytes. The matrix also rejects an altered baseline subject.

The public workflow has an inline baseline job and calls
`.github/workflows/e8-reusable-build.yml` with a relative workflow reference.
The caller commit pins that workflow source. Each job uploads a separate
artifact for comparison.

## SLSA interpretation

SLSA 1.2 Build requirements are assessed in [the findings](../results/e8-local.md).
Observed reproducibility is evidence of deterministic fixture packaging, not
proof that the builder is isolated, non-forkable, hermetic or independently
controlled. Source provenance and branch/tag controls remain separate E3/SLSA
Source concerns.

No Build level is claimed. Platform isolation requires evidence about runner
architecture and the hosted platform, including whether build steps can
observe or mutate other steps. Network and filesystem behavior need a
separate instrumented experiment.
