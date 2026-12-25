# E5 in-toto supply-chain chain

This experiment uses the official Python in-toto 3.1.0 models and verification
library. It is non-signing externally: the layout and functionary keys are
synthetic and private material is never written or published.

## Reproduce

Create an isolated environment and install pinned dependencies:

```sh
python3 -m venv /path/to/e5-venv
/path/to/e5-venv/bin/python -m pip install -r requirements-e5.txt
/path/to/e5-venv/bin/python -m pip check
```

Generate evidence and run server/client cases:

```sh
/path/to/e5-venv/bin/python e5.py generate \
  --source fixtures/collection/README.md --output /path/to/e5-evidence
/path/to/e5-venv/bin/python tests/test_e5.py \
  --evidence /path/to/e5-evidence --role both \
  --report /path/to/e5-results.json
```

The layout has two authorized steps:

1. `validate` must be signed by one synthetic functionary. It allows the source
   and inventory products.
2. `package` must be signed by a separate synthetic functionary. Its inventory
   material must match the validate step product, and its final product must be
   the synthetic ZIP.

The verifier checks layout signatures and expiration, loads links, checks link
thresholds and signatures, processes artifact rules and invokes safe archive
extraction only for a valid final result.

## Failures

The matrix rejects missing step links, altered layout or link signatures,
wrong layout owner keys, altered final ZIP bytes, missing inventory and
pre-existing destinations. It asserts exact rejection reasons and no
installation on failure.

## Trust boundaries

The layout owner, two functionary signers and all private material are
generated in one process on one host. This does not establish independent
runner administration, threshold custody, key rotation, revocation,
Rekor transparency, network isolation or a production release. A
valid in-toto chain proves declared step relationships and signatures only;
it does not by itself prove content safety or a SLSA Build level.
