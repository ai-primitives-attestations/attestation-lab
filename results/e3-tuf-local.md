# E3 TUF policy: local feasibility findings

Status: local simulation against existing E3 releases, not a completed
CI-to-release experiment or independently administered trust deployment.
No new public Sigstore attestation was created.

## Observed behavior

Python-TUF 7.0.1 verified synthetic role metadata and a policy target before
the harness invoked the existing E3 verifier against the actual e3-v1.0.1
and e3-v1.0.3 releases. Separate server and client caches ran the same
scenarios, but all roles shared one process and host. The
[machine-readable report](e3-tuf-local.json) records three fresh-key runs,
each with 19 outcomes: nine scenarios for each simulated role, plus one client
wrong-root check. These are repeated scenarios, not 57 distinct scenarios. The
`accept-gap` outcomes are **known security gaps**, not security successes.

For both roles:

- The original policy accepted the old release; an updated policy accepted
  the newer release and rejected the old release below its minimum.
- With retained client state, an old timestamp was rejected as metadata
  rollback; a modified policy target and a newly issued expired timestamp
  were also rejected.
- A new root signed by the unchanged root key replaced the targets-role key.
  The updated policy signed by the new key was accepted, and a subsequent
  policy signed by the retired targets key was rejected.
- A fresh cache bootstrapped from the original root accepted the old,
  still-unexpired metadata and old release. This models a new client or lost
  cache; it did not delete an existing cache. TUF alone cannot infer a
  previously observed version after state loss.

An unrelated TUF bootstrap root rejected the repository metadata in a client
check. Both real release subjects still passed E3's provenance checks for
each accepted installation. These results do not prove an independently
operated server or client, or independent authentication of either trust root.

The three local runs took 2.395, 2.368 and 2.371 seconds, respectively.
They ran concurrently on one host, include multiple E3 CLI invocations and
exclude dependency installation and release downloads; these are observations,
not independent performance benchmarks. A preliminary altered-target check
initially expected a hash mismatch for an oversized target; the harness was
corrected to alter equal-length bytes, and all final runs passed.

The [non-signing GitHub workflow](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51766722709)
also completed successfully and retained its own report as a workflow
artifact: 19 expected outcomes, including the two state-loss gaps. Its
simulation job took 16 seconds and the report recorded 0.708 seconds inside
the test. These are single-run observations, not benchmarks. The CI job
still simulates all roles on one runner and does not publish a release.

## Limits and next decision

- The test root and all four role keys are generated in one process; only
  synthetic public metadata is passed to the verifiers. No key custody,
  threshold signing or independently authenticated bootstrap is demonstrated.
- The E3 root fingerprint and source commit are observed lab values, not an
  independently authenticated policy. Package versions are pinned but their
  provenance and hashes are not independently established.
- Retained state and a trustworthy clock are assumptions. A fresh or state-lost
  client can accept stale unexpired policy, and a previously accepted policy
  can remain usable until expiry. The test does not provide immediate
  revocation or recover already-installed content.
- Targets-key rotation assumes a trusted, available root key and trusted
  snapshot/timestamp roles. Root-key compromise or rotation, signer threshold
  recovery, network outage and stale-client recovery remain untested.
- TUF metadata is served by an in-memory fixture, not an actual service.
  Network isolation of the E3 CLI, separately administered consumers, CI
  publication, release artifacts and a production client integration remain
  untested. No change was made to the existing E3 release workflow.

The simulation makes TUF a useful candidate for policy distribution and
stateful rollback detection, not a complete solution to independent trust or
incident recovery. The next use case should test authenticated initial
provisioning and recovery of protected freshness state before drawing a
production recommendation or combining stacks.

See the [playbook](../docs/e3-tuf-playbook.md) for reproduction and the
[E3 findings](e3-github.md) for the underlying releases.
