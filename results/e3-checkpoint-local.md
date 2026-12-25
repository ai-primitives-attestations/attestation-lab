# E3 live checkpoint: local findings

Status: local simulation against existing E3 evidence, not an independently
operated authority or a completed CI-to-release experiment. No new public
attestation or release was created. See the
[playbook](../docs/e3-checkpoint-playbook.md) and
[machine-readable results](e3-checkpoint-local.json).

## Results

An Ed25519-signed, challenge-bound response from a separate authority process
was checked before TUF and E3 verification. In one local run, the authority,
simulated server and simulated client produced 23 expected outcomes:

- The authority rejected decreasing freshness floors and a non-increasing
  checkpoint sequence.
- Each consumer accepted an initial record and, with an empty client cache,
  the current record and new release. Each rejected a stale record, replayed
  response, wrong authority key, modified response and old release.
- With the authority process stopped, both consumers failed closed. Restarting
  it with the current state allowed verification again.
- When restarted with the old state and the same authority key, it issued a
  fresh valid response for the old record and both consumers accepted the old
  release. These `accept-gap` cases show that freshness of a response does
  not establish freshness of the authority's own state.

The scenario reuses existing GitHub E3 attestation evidence. The two consumer
roles are simulated on one host; the parent creates the authority key and
controls its records and restarts. The subprocess has in-memory state, and
correct restart state is supplied by the test. The experiment does not show
real administration, persistence, network failure or independent deployment.
Timing and dependency versions are in the report, not a benchmark.

The [non-signing GitHub workflow](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51788604871)
also passed at commit `afaa34bbf29d84e6629a89be40f2017ea4acc01a`. Its
downloaded artifact contained all 23 checkpoint outcomes, including the two
state-rollback gaps, and the previous 19 TUF and 24 operator-recovery
outcomes. The checkpoint report recorded 1.093 seconds on that runner;
this is not a benchmark or evidence of independently operated roles.

## Tradeoffs and next decision

Live challenges prevent the tested replay of an old signed response and
provide a current answer *from the authority's perspective*. This adds a
live availability dependency and key/authority operations; without a
protected, independently checked monotonic state, it merely moves the
rollback problem. Neither a signed checkpoint nor Git notes alone establishes
global consistency. No cost, latency or availability estimate was measured.

The useful next question is how a real independently administered authority
preserves and recovers its current state, including offline clients and
compromise response. Do not select this fixture as a production architecture.

## Talk applicability

The referenced [presentation](https://docs.google.com/presentation/d/1rVn0w6CyfgHQfWe1mq5DmZow4ra9HGI5lWkwNyc6O2I/htmlpresent)
introduces the SLSA Source Tool. Its
[design](https://github.com/slsa-framework/source-tool/blob/main/docs/DESIGN.md)
describes storing source verification summaries and source provenance in Git
notes. That is a useful **separate** experiment for source evidence discovery,
not a solution to checkpoint freshness. Notes are mutable, may be omitted and
must be fetched; consumers must independently verify the attestation and bind
its subject and policy. Existing E3 artifact provenance is not automatically
a SLSA Source VSA. The tool describes itself as an in-development proof of
concept; do not install its GitHub integration or generate public attestations
without a separate privacy and permission review.
