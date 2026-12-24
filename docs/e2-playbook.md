# E2 local signing and release playbook

This is a synthetic experiment. Do not use real identities, credentials or
public Sigstore endpoints. The signer creates a new local OIDC issuer, CA,
certificate-transparency log, Rekor and timestamp authority in a loopback-only
network namespace. Its host filesystem is not sandboxed. Private test material
stays in a private temporary directory and is deleted afterward; secure erasure
is not established. The local timestamp uses the host clock without independent
NTP monitoring. These services and their trust root are not production-ready.
If a test service does not terminate promptly, the harness forcibly stops that
specific process and records the event in the isolated-results report.

## Prepare and sign

Follow `results/e2-local-feasibility.md` to prepare pinned local tools and
review the test-only isolation assumptions. On the exact tagged commit, wait
for the E2 tag-push build to succeed. From the lab root run:

```sh
bash scripts/e2-stage-release.sh <release-tag> <tag-build-run-id> \
  /path/to/cosign-linux-amd64 /path/to/servers \
  <independently-approved-ct-binary-sha256> /path/to/new-work-directory
```

The stage script downloads and rebuilds the synthetic package, compares its
bytes, runs the isolated signer, verifies both bundles and stages only an
allowlisted set of public files in a draft. It dispatches the server gate
with the local trust-root digest. This workflow input is separate from the
release asset but is controlled through GitHub: it is not an independently
authenticated trust channel. Record and authenticate the digest for consumers
through a genuinely separate channel before treating it as trusted.

No signing key, OIDC token or password is intentionally exported or uploaded.
The signer rejects package bytes different from the fixture, checks exported
files against its test secrets and exports only package bytes, bundles, a
test-results report and the public trust root. Review the files and metadata before any
reuse. The signer is a lab prototype, not a general data-loss-prevention tool.

## Gate, client and recovery

The GitHub server job downloads the draft, compares the ZIP and inventory to
the tagged build, checks negative cases and verifies the trust-root digest and
both bundles before extraction. A separate publish job re-downloads and
rechecks the draft and tag before publication. A separate client job downloads
the published assets afresh and repeats the checks. Consult the release notes
for client commands and the workflow summary for their current status.

On failure, leave the draft unpublished and investigate. Do not overwrite
or reuse a published version. The experiment does not enforce freshness,
rollback protection, automatic trust rotation or revocation; an offline client
will not learn a changed policy automatically. A signed old artifact may be
accepted. The fixed synthetic identity is unrelated to the actual GitHub
workflow or commit.

The workflow reserves `e2-v1.0.4-negative` for a malformed draft evidence
test. Publication is explicitly disabled for that tag even if the gate
unexpectedly accepts it; no release should be published from this test.
