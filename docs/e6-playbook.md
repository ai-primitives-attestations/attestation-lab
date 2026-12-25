# E6 isolated mirror ingest

This non-signing experiment imports existing E3 evidence into a local HTTP
mirror. It does not create or replace evidence and does not publish a release.

## Reproduce

Install the pinned GitHub CLI and a small Python environment, then download
the existing E3 release evidence:

```sh
python3 -m venv /path/to/e6-venv
/path/to/e6-venv/bin/python -m pip install -r requirements-e6.txt
/path/to/e6-venv/bin/python -m pip check
bash scripts/install-e3-gh.sh /path/to/tools

mkdir -p /path/to/e3
gh release download e3-v1.0.3 \
  --repo ai-primitives-attestations/attestation-lab --dir /path/to/e3
```

Run server/client cases:

```sh
/path/to/e6-venv/bin/python tests/test_e6.py \
  --gh /path/to/tools/gh --evidence /path/to/e3 --role both \
  --report /path/to/e6-results.json
```

The harness rejects an asset set with missing files, serves exact allowlisted
bytes over loopback, downloads them as separate server/client roles, and invokes
the existing E3 verifier. It also creates a synthetic mirror-promotion
statement bound to the exact mirror digest set. A promotion alone cannot
replace producer provenance.

## Trust boundaries

The mirror and promotion key are synthetic and co-generated on one host. The
producer check uses the existing E3 trusted-root and source-commit assumptions,
not an independently authenticated trust policy. The HTTP server is loopback-only
and no persistence, mirror key custody, mirror compromise recovery or
Rekor consistency monitor is modeled.
