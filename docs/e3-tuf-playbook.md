# E3 TUF policy: local feasibility playbook

This is a local simulation, not a released or independently administered
policy service. It uses existing E3 release evidence and does not create new
attestations. The [findings](../results/e3-tuf-local.md) record the tested
outcomes and gaps.

## Trust boundaries

The harness creates separate synthetic keys for the TUF root, targets,
snapshot and timestamp roles. It gives each simulated verifier a separate
metadata cache and bootstraps its root out of band in memory. All roles,
including the private keys, run in one process on one host. This simulates
but does not demonstrate independent administration or secure distribution.
Keys are generated for each run and are not written to the report.

The signed TUF target supplies a minimum E3 release version, source commit
and E3 trusted-root fingerprint. After TUF validates and downloads that
target, the harness applies its version floor and invokes the existing E3
provenance and safe-extraction verifier. The E3 verifier still fixes the
repository, workflow and other identity constraints in its own code. The TUF
root and E3 root fingerprint are lab-only trust assumptions; neither becomes
independently authenticated by this simulation.

TUF uses retained client metadata to reject metadata rollback. A fresh client,
or one that has lost that state, may accept an older still-unexpired policy.
The test deliberately demonstrates this gap; it does not implement a
production bootstrap, state-recovery procedure, or protected monotonic
checkpoint. Expiration depends on a trustworthy clock. Existing installations
are not automatically revoked.

## Reproduce

Use Linux x86_64, Python 3.10+, GitHub CLI and access to the existing public
E3 releases. Substitute fresh local paths below. Dependency versions are
pinned in the requirements file, but package hashes and independent package
provenance are not pinned. Select the same virtual environment in the editor
if its Python analysis otherwise reports missing TUF imports.

```sh
python3 -m venv /path/to/tuf-venv
/path/to/tuf-venv/bin/python -m pip install -r requirements-tuf.txt
bash scripts/install-e3-gh.sh /path/to/tools
mkdir -p /path/to/e3-old /path/to/e3-new
gh release download e3-v1.0.1 --repo ai-primitives-attestations/attestation-lab --dir /path/to/e3-old
gh release download e3-v1.0.3 --repo ai-primitives-attestations/attestation-lab --dir /path/to/e3-new
env /path/to/tuf-venv/bin/python tests/test_e3_tuf.py \
  --gh /path/to/tools/gh \
  --old-evidence-dir /path/to/e3-old --new-evidence-dir /path/to/e3-new \
  --report /path/to/e3-tuf-results.json
```

The harness creates and removes a private temporary directory, runs the same
scenarios for simulated server and client caches, and writes the outcome
report to the requested path. Its in-memory TUF fetcher has no network
transport; network isolation of the separately invoked E3 CLI was not tested.
Do not treat the synthetic keys, test policy or report as production trust.

The non-signing `.github/workflows/e3-tuf.yml` is configured to repeat this
feasibility check and the separate [operator recovery simulation](e3-tuf-recovery-playbook.md)
on pull requests, pushes to `main` and manual dispatch, and to retain their
machine-readable reports as a workflow artifact. It does not publish a release.

## Recovery boundaries

The local scenario rotates a **targets-role** key through a new root signed by
the unchanged root key, accepts a policy signed by the new key and rejects a
policy signed by the retired key. It assumes the root, snapshot and timestamp
keys remain trustworthy and available. It does not test root-key rotation,
threshold custody, compromise response, protected client state, stale-client
recovery, online outages, or distribution of emergency policy changes.

For an actual incident, a policy authority would need a separately reviewed
bootstrap, key custody and threshold plan, authenticated update channel,
client-state recovery procedure and explicit fail-closed behavior. None is
established by this experiment.

## References

- [Python-TUF updater API](https://theupdateframework.readthedocs.io/en/latest/api/tuf.ngclient.updater.html)
- [TUF specification](https://theupdateframework.github.io/specification/latest/)
- [E3 release findings](../results/e3-github.md)
