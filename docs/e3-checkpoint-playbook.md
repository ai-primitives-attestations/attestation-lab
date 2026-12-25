# E3 live checkpoint: simulation playbook

This non-signing experiment reuses existing E3 release evidence. It is not a
production service, an authenticated network protocol, or a transparency log.
See the [findings](../results/e3-checkpoint-local.md) for the observed results.

## Model

The test starts a checkpoint authority as a separate subprocess. Its synthetic
Ed25519 key signs a response containing an operator record, a sequence number
and a random request challenge. The simulated consumer checks the signature
against an assumed pre-provisioned public key, checks the challenge and record,
then executes the existing TUF, E3 provenance and extraction verifiers.
The authority rejects ordinary updates with a non-increasing sequence or lower
timestamp or release floor.

The key is generated in the parent and passed to the subprocess. The parent
also controls the authority's initial state and its updates. Separate processes
do not establish independent administration, key custody, authenticated
transport or a protected monotonic store. The harness assumes a current
authority, secure key provisioning, a fresh unpredictable challenge for every
request, and inputs protected against concurrent modification. The record's
other fields remain the operator's responsibility.

The verifier requires a live response; after the subprocess stops, installation
fails closed. Restarting with the current state restores operation. Restarting
with stale state and the same key returns a fresh valid signature over an old
record, which the new client accepts: a live response proves neither current
authority state nor global consistency. No network partition, latency, replay
cache, trusted time or offline grace period is implemented.

## Reproduce

First follow the [TUF playbook](e3-tuf-playbook.md#reproduce) to install
dependencies and download the two existing E3 releases. Then run:

```sh
env /path/to/tuf-venv/bin/python tests/test_e3_checkpoint.py \
  --gh /path/to/tools/gh \
  --old-evidence-dir /path/to/e3-old --new-evidence-dir /path/to/e3-new \
  --report /path/to/e3-checkpoint-results.json
```

The report records 23 expected outcomes, including two deliberate
`accept-gap` cases. Temporary directories and subprocesses are cleaned up.
The non-signing GitHub workflow is configured to run the experiment and
upload the report; local configuration alone does not demonstrate a CI run.

## Operational boundary

For real deployment, separately establish who can advance checkpoints, how
signing keys and current state survive recovery without rollback, how the
authority is monitored, and how availability and offline verification work.
Do not treat this fixture's key, message format or subprocess as an operational
protocol. Existing installations are not automatically revoked.
