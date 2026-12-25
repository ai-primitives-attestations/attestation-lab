# E3 operator-provisioned recovery: simulation playbook

This is a local, non-signing experiment against existing E3 release evidence.
It is **not** an operational recovery procedure or production client. The
[findings](../results/e3-tuf-recovery-local.md) distinguish observed behavior
from assumptions.

## Trust model and checks

The in-process operator record contains the SHA-256 digest of the original TUF
bootstrap root, the digest of the currently approved TUF root, a minimum TUF
timestamp version, a minimum E3 release version, the approved E3 source
commit and the approved E3 trust-root digest. The exercise assumes that the
record was independently authenticated, is current, and cannot be changed by
the repository or consumer. None of those properties is implemented or tested:
the record is a Python value generated in the same process as the signers.

For each simulated server or client, the harness checks the bootstrap digest,
then uses Python-TUF to refresh metadata and fetch a signed policy. It compares
the validated cached root digest and timestamp version to the operator record,
checks the policy's release floor, source commit and E3 root against that
record, then calls the existing E3 verifier. Rejection cases assert an exact
reason and no installation destination. Separate caches model the two roles;
keys, metadata, records and both roles nevertheless share one host and process.
The cache and inputs are assumed protected against concurrent modification.

The current-root digest pins exact serialized bytes, not just a root version.
A new root therefore requires an updated operator record before that root can
be accepted. The TUF root and E3 root are simulated trust anchors; an E3
signature or a public release does not independently authenticate them.
The timestamp and release floors do not detect a dishonest authority issuing
freshly numbered metadata, content safety, or a stale but accepted operator
record. TUF expiration also requires a trustworthy clock.

## Reproduce

Follow the [TUF playbook](e3-tuf-playbook.md#reproduce) to install pinned
dependencies and download the two existing E3 releases. Then, from the lab
repository, using the same paths:

```sh
env /path/to/tuf-venv/bin/python tests/test_e3_tuf_recovery.py \
  --gh /path/to/tools/gh \
  --old-evidence-dir /path/to/e3-old --new-evidence-dir /path/to/e3-new \
  --report /path/to/e3-tuf-recovery-results.json
```

The test generates new synthetic keys and metadata, runs 12 scenarios per role
and records reasons in JSON. The `accept-gap` result is a deliberate rollback
demonstration, not a passed security guarantee. Temporary caches are removed
automatically. The fixture transport is in memory; network isolation of the
separately invoked E3 CLI has not been established.

The modified non-signing workflow is configured to run both simulations and
upload both reports. It does not publish releases or create attestations. A
local workflow change is not evidence that GitHub has run it.

## Incident and recovery boundaries

The test models loss using a new empty cache, not deletion or restoration of
a real client's state. With a current operator record it rejects an old
timestamp and subsequently accepts current metadata in that same cache. The
old-timestamp fixture is synthetically signed under the rotated root; it is
not a recorded historical release. Separately, an old root is rejected.
When the initial, otherwise valid record is treated as authoritative after
state loss, old unexpired metadata and an old E3 release are accepted.

For a real incident, stop installation until an independently authenticated
and demonstrably current record is available. Establish root and role
integrity, trusted time, the latest authorized checkpoint, and a protected
way to persist or re-provision monotonic state. Require a reviewed process for
key compromise, root rotation, record updates, verifier outages, existing
installations and audit. This experiment provides none of those mechanisms;
do not use its synthetic fingerprints or code as an incident procedure.
