# E5 in-toto signed chain: local findings

Status: local synthetic chain using official in-toto 3.1.0, not an
independent supply-chain deployment or completed CI release. No public
attestation or release was created. See the
[playbook](../docs/e5-playbook.md) and
[machine-readable report](e5-local.json).

## Observed behavior

The experiment generated one layout owner key and two separate functionary
keys for `validate` and `package`. The layout authorized threshold 1 for each
step and required the package inventory material to match the validate step
product. It then bound the package step product to the synthetic ZIP.

The official `in_toto_verify` implementation accepted the valid layout and
link chain and performed safe extraction. Two independent server/client
matrix runs passed 16/16 outcomes each:

- Valid chain: accept.
- Missing required link: reject.
- Altered link payload/signature: reject.
- Altered layout payload/signature: reject.
- Wrong layout owner key: reject.
- Altered final ZIP: reject at inventory digest.
- Missing inventory: reject.
- Existing destination: reject.

The existing E0 suite passed 27/27 archive checks. Pylance and Python syntax
checks passed. Pinned package dependencies passed `pip check`.
A fresh virtualenv using `requirements-e5.txt` reproduced generation and
16/16 server/client outcomes. This is a setup observation, not a benchmark.

The [non-signing GitHub workflow](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51812752671)
passed at commit `90e658352e2cdbff85de28921343958cfe2a14b1`. Its downloaded
artifact contained 16/16 passing outcomes and the generated public evidence;
it created no release or public attestation.

## Tradeoffs

**Benefit:** in-toto adds explicit step authorization and material/product
rules. It makes the final artifact part of a declared chain instead of being
authenticated as an isolated blob.

**Cost:** layout, functionary key, threshold and rule governance add
operational material. Links must be retained and associated with the exact
step names and key prefixes. Reproducing a chain requires the layout, links,
functionary public keys and release subjects.

**Unproven:** independent runner or key custody, layout-owner authenticity,
key rotation and revocation, runtime command correctness, Rekor or
transparency evidence, signed release metadata, network isolation and
content safety. The synthetic layout owner and functionaries are co-generated
on one host, so the test demonstrates cryptographic structure, not independent
execution.

## Decision

E5 is useful for enforcing an explicit multi-step chain and should remain
separate from E3 artifact provenance. It is not a substitute for independent
signer identity or content evaluation. Next, proceed to E6 mirror/import
ingest if the plan sequence is unchanged.
