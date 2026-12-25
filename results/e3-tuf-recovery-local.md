# E3 operator-provisioned recovery: local findings

Status: local same-process simulation, not an independently administered
service or a completed CI-to-release experiment. No new public attestation
or release was created. See the [reproduction playbook](../docs/e3-tuf-recovery-playbook.md)
and [machine-readable report](e3-tuf-recovery-local.json).

## Observed outcomes

The recorded run exercised 12 scenarios each for a simulated server and
client, using separate caches and existing e3-v1.0.1 and e3-v1.0.3 release
evidence. Both roles:

- Accepted initial provisioning and an updated operator record. After
  simulated state loss, rejected timestamp version 2 below the record's
  floor of 3 and then accepted current metadata and the newer release in
  that same fresh cache.
- Rejected a missing record, substituted bootstrap root, superseded current
  root, insufficient policy release floor, mismatched source commit,
  mismatched E3 root, and an old release. Each rejection asserted the exact
  reason and absence of an installed destination.
- Accepted the older, still-unexpired policy and release after state loss when
  the old operator record was treated as authoritative. These two
  `accept-gap` results demonstrate a limitation, not a security success.

The old-timestamp fixture is synthetic metadata signed by the rotated targets
key, not a claim that the exact bytes were ever published historically. Root
version 2 changed the targets key, while the root key remained unchanged.
The report records one fresh-key run of 24 expected outcomes in 1.056 seconds;
this excludes setup and downloads and is not a performance benchmark.
Dependencies were Python-TUF 7.0.1, securesystemslib 1.6.0,
cryptography 51.0.1 and urllib3 2.8.1. The original TUF regression also
produced all 19 expected outcomes, including its known state-loss gaps.

The [non-signing GitHub workflow](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51784211930)
passed at commit `df4545c96c95dbdc0ba91abfea05fe8e72ea01df`. Its downloaded
artifact contained both reports: 19 original TUF outcomes and 24 recovery
outcomes, including the two recovery gaps. The recovery report recorded
0.804 seconds; this single runner observation is not a benchmark. Both roles
and their synthetic authorities still shared that runner.

## Tradeoffs and limitations

**Benefit:** a separately authenticated and current checkpoint, if actually
available, supplies an external lower bound that an empty TUF cache alone
cannot remember. Exact root and E3 policy pins also reject tested substitutions.

**Cost and consequences:** each approved root update requires distributing a
new exact digest. Raising the minimum can block legitimate older releases and
offline or disconnected clients until the correct record reaches them. The
design requires trusted operators, checkpoint governance, secure distribution,
protected state, incident procedures and a reliable clock. Actual staffing,
latency and financial costs were not measured.

**Unproven:** the record's independent authentication, freshness and
protection; real server/client separation; concurrent input protection;
root-key compromise or rotation; availability during outages; audit, revocation
of already installed content and content safety. A timestamp floor cannot
protect against an authorized signer issuing newer malicious metadata. The E3
root remains a lab trust assumption.

## Decision

The modeled record closes the tested lost-cache rollback only **when the
consumer already has a current authoritative record**. Authentication without
freshness is insufficient. Before recommending deployment, study a separately
administered monotonic checkpoint or transparency-backed operator record,
including offline availability and recovery, as the next distinct use case.
