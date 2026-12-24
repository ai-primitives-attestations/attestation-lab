# E2: isolated keyless feasibility

**Status: preliminary local feasibility, not a completed E2 experiment.**
The E2 release workflow has been implemented but not yet exercised; no
independent consumer deployment or production identity validation is
established. No SLSA level is claimed.

## What was exercised

On Linux x86_64, a test-only synthetic issuer signed a token for a fabricated
workflow identity. Local Fulcio issued a short-lived certificate, a local
certificate-transparency log produced an embedded signed certificate
timestamp (SCT), and Cosign signed synthetic text. Rekor v2 returned an
inclusion proof and signed checkpoint. A local RFC 3161 timestamp authority
provided the signed timestamp needed for verification with Rekor v2.

The harness starts the services in a new user and network namespace, checks
that loopback is the only interface and that the default IPv4 and IPv6 route
tables are empty, and explicitly configures local service URLs and trust
material. It removes inherited credentials from the child environment. The
client tests run after all services stop, using the bundle and trust root.
The host filesystem is **not** sandboxed. Temporary private material resides
in a private temporary directory and is deleted afterward; secure erasure is
not established.

The local issuer is **not** GitHub's issuer, even though its synthetic
certificate identity resembles a workflow URL. This proves neither a GitHub
workload identity nor access to public Sigstore services.

## Observed results

Three repetitions of the final harness passed 13/13 checks for each simulated
role, with new test trust material in each run. Each negative check asserted
both failure and the expected category of diagnostic:

| Case | Expected outcome |
| --- | --- |
| Unchanged artifact, bundle, identity and trust | Accept |
| Altered artifact | Reject signature |
| Wrong identity or issuer | Reject identity policy |
| Altered checkpoint or inclusion proof | Reject transparency evidence |
| Missing Rekor entry or Rekor trust | Reject transparency evidence |
| Missing timestamp or timestamp trust | Reject timestamp policy |
| Missing CT trust | Reject SCT verification |
| Missing signing CA trust | Reject certificate |
| Truncated bundle | Reject bundle |

The artifact was the second log entry, and the harness checked that its
inclusion proof had a tree size of at least two and a nonempty hash path.
Cosign verified the SCT and the Rekor signed checkpoint and inclusion proof;
an SCT is a promise, **not** a CT inclusion proof. No independent witness,
log consistency monitor, or CT inclusion check was exercised. The server and
client roles invoke the same verifier on the same host; they are not
independently administered implementations. Those initial runs did not test
packaging, safe extraction, a draft gate or a released download.

An initial run exposed a checkpoint-origin mismatch: the pinned verifier
uses the URL hostname without its port for the Rekor v2 checkpoint verifier.
The local Rekor hostname and trusted-root origin were made consistent with
that behavior. A subsequent run demonstrated that this configuration requires
an RFC 3161 timestamp and that `--use-signed-timestamps` is necessary for the
pinned `verify-blob` invocation. Checks were not disabled to obtain a pass.
The test TSA uses the host clock with NTP monitoring disabled, so the timestamp
does not establish independently trusted time.

## Reproduce the local smoke test

The harness requires Linux x86_64, Python 3, OpenSSL, iproute2 and permission
to create unprivileged user and network namespaces. Run only on a host where
that isolation is permitted and the caller trusts the binaries. The harness
fails if it cannot establish its namespace and network checks. It is a lab
prototype, not a hardened isolation boundary against a hostile local user.

Prepare a private working directory outside the repository. Download the
following official release assets there and mark the executables executable:

| Tool | Version | Asset | SHA-256 |
| --- | --- | --- | --- |
| Cosign | v3.0.3 | `cosign-linux-amd64` | `052363a0e23e2e7ed53641351b8b420918e7e08f9c1d8a42a3dd3877a78a2e10` |
| Fulcio | v1.10.2 | `fulcio-linux-amd64` | `553aadc78ce9970e3fd97185eced784a04c9ccbb92a3b1a55c9430ed881161a6` |
| Rekor Tiles | v2.4.12 | `rekor-server-posix-linux-amd64` | `b5149e30c6c61327935a3ca8b08b475786e30d41b2ea7b5de8a5b6edf2f6540c` |
| Timestamp authority | v2.2.2 | `timestamp-server-linux-amd64` | `e227d841f8d32e7dc2ecf5934db7e4b69caf0913f54ef75c70efb9921bdea263` |

These are pinned bootstrap checks, not independently established binary
provenance. Build `github.com/transparency-dev/tesseract/cmd/tesseract/posix`
at `v0.3.0` with Go in a separate temporary build and module cache; allow
sufficient disk space and inspect its source and dependencies according to
your own policy. The tested build used Go 1.27.1. The build's digest was
`404ee4850be35e9002cc38c924c21cf71c10f504050b890d4f2192b2e69f331f`;
different toolchains or build paths may produce a different digest. The
caller must independently trust and supply the actual CT binary digest;
computing a digest alone does not establish its provenance.

Place the three server release assets and CT executable named `posix` in one
directory, and keep Cosign separately. Then run from the lab root:

```sh
python3 e2-local-smoke.py --tools-dir /path/to/servers \
  --cosign /path/to/cosign-linux-amd64 \
  --ct-sha256 <independently-approved-ct-binary-sha256>
```

The script pins the release-binary hashes, checks the supplied CT hash, creates
the namespace itself and exits nonzero on any failed check. It uses no existing
OIDC or GitHub credentials. By default it does not publish or retain the
generated artifact, evidence or test trust root. The optional package/export
mode described in the E2 playbook exports an allowlisted synthetic package,
public evidence and a results report after offline verification.

## Remaining work

Exercise the local-signing-to-GitHub handoff, draft server gate, publication
and fresh-download client verification; retain public-safe evidence and
measure the complete flow. The separately authenticated consumer trust
channel remains an external assumption. Add the remaining applicable shared
policy cases, including rollback, trust rotation and post-gate substitution.
Record unresolved security assumptions and operational effort before
deciding whether the stack meets the mandatory policy.
