# E0: unsigned release baseline

**Status: local prototype. The GitHub workflow and release path have not been
run or validated.** This synthetic experiment is not an authentication system.
Its ZIP and inventory are unsigned: anyone able to replace both can make the
checks pass. No signer, provenance, freshness or safe content is established.

The fixture is a self-contained synthetic collection format, not a claim of
compatibility with any production system. Python 3.10+ and the standard
library are sufficient for local execution. No secrets or network are needed.

## Run locally

From this directory:

```sh
python3 tests/test_e0.py --report out/results.json
python3 e0.py build --source fixtures/collection --output out/bundle
python3 e0.py verify --archive out/bundle/synthetic-collection-1.0.0.zip \
  --inventory out/bundle/inventory.json --destination out/verified
```

Use a fresh destination for every verification. The tests build from two
independent fixture copies, exercise both server and client processes, and
write machine-readable outcomes. The deliberate `unsigned-replacement`
case **passes** to demonstrate the missing trust anchor. Cases requiring a
signature, signer identity, provenance, release or live service are not
applicable locally and are not counted as passes.

Verification checks the ZIP digest, inventory membership, per-file digests,
size limits and safe paths/types. It stages extraction before moving the
result into a previously nonexistent destination. It assumes the caller
controls the destination's parent directory and prevents concurrent
modification of its input files; it is a lab tool, not a hardened installer.
It rejects links, explicit ZIP directory entries and unsupported compression.
Failures exit nonzero and do not install a destination.

## Planned GitHub flow

After resolving public identity disclosure and reviewing the repository
settings, the workflow builds and runs tests, then a separate server job
verifies the package. Only a `v1.0.0` tag initiates publication: a publishing
job stages a draft, downloads and compares its assets, verifies them again,
then publishes; a clean consumer job downloads and verifies the release.
The workflow records whether GitHub reports the release immutable. It does
not enable immutability and must not be described as doing so.

This design has not yet been exercised on GitHub. Verify every job, the
tag-to-commit binding, permissions, GitHub's immutability setting, and
duplicate-version rejection on the real repository before calling E0
complete. If publication fails after draft creation, leave the draft
unpublished and investigate; do not silently overwrite an existing version.
Workflow logs and release metadata are public when the repository is public.

## Interpreting results

The inventory is a list of relative paths, sizes and SHA-256 values plus the
ZIP digest. It is not signed and is not an SBOM. The controls only compare
the bytes with the supplied inventory and do not prove who produced either.
An attacker who can replace both is deliberately accepted in this experiment.
Later experiments must supply and independently provision an actual trust root.
The workflow's build metadata, test report and documentation are also unsigned
and are published for observation, not as authenticated evidence.

See [the E0 playbook](docs/e0-playbook.md) for operation and failure handling.
