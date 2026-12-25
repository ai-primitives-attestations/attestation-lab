# E7 offline verification: local findings

Status: local network-disabled verification against prefetched E3 evidence,
not an independently administered offline trust system. No public attestation
or release was created. See the [playbook](../docs/e7-playbook.md).

## Observed behavior

Linux `unshare --user --map-root-user --net` was used for network isolation.
The child process confirmed `/proc/net/route` had no data route and could not
establish a loopback connection. It received a copy of the pinned GH CLI,
trusted root, provenance bundle, ZIP and inventory.

Ten server/client checks passed:

- Valid prefetched evidence accepted for both roles.
- Altered ZIP rejected.
- Missing provenance bundle rejected.
- Wrong trusted-root fingerprint rejected.
- Wrong source ref rejected.

The measured prefetched CLI SHA-256 was
`fca7ac8a8386e3ad65c9a96a96cbf272d1dcc4f76de174dae91d54e50729e240`.
The trusted-root snapshot SHA-256 was
`b751601b8a079b8cbacff365715fa4f4dd769f90aed105cf517debc3903fcd91`.
The bundle, ZIP and inventory SHA-256 values are recorded in the JSON report.
These observations are not independently authenticated acquisition.

## Tradeoffs

Offline verification avoids live transparency/API dependencies but adds
requirements for exact prefetch, trusted-root freshness, tool integrity,
snapshot dating and incident revocation. It can accept an old but intact root
and bundle; it cannot establish that the repository owner or source ref is
presently authorized. Network isolation also does not protect the host or
prevents an offline attacker who controls prefetch inputs.

Linux namespace isolation provides a practical sandbox for the experiment,
but CI availability and host capabilities must be recorded. The existing E3 source commit and root
remain lab-only trust assumptions.

The GitHub-hosted public reruns showed that the runner denied user and
network namespace creation, including UID-map setup and loopback setup.
The workflow now preflights namespace support and uploads a
`platform-limit` report when it is unavailable. That report is not counted
as a passing offline verification.

The [honest public rerun](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51827011192)
passed only as a limitation-aware workflow. Its artifact recorded
`status: platform-limit`, `network_disabled: false`, and the observed local
10/10 result. It did not claim hosted offline verification.
