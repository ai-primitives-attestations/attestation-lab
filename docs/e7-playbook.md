# E7 offline verification

This experiment prefetches the pinned GitHub CLI, exact E3 release evidence
and a trusted-root snapshot, then runs verification in a user/network
namespace sandbox. It does not create a release or
attestation.

## Reproduce

Install the pinned CLI and download E3 evidence:

```sh
bash scripts/install-e3-gh.sh /path/to/tools
mkdir -p /path/to/e7-evidence
gh release download e3-v1.0.3 \
  --repo ai-primitives-attestations/attestation-lab --dir /path/to/e7-evidence
XDG_CACHE_HOME=/path/to/e7-tuf /path/to/tools/gh attestation trusted-root \
  > /path/to/e7-evidence/trusted-root.jsonl
```

Authenticate the trusted-root acquisition independently. Record the UTC
fetch time and root SHA-256 before running verification:

```sh
sha256sum /path/to/e7-evidence/trusted-root.jsonl
python3 tests/test_e7.py \
  --gh /path/to/tools/gh --evidence /path/to/e7-evidence \
  --report /path/to/e7-results.json
```

The harness copies the CLI and evidence into isolated temporary prefetch
directories, then invokes `unshare --user --map-root-user --net`. The child asserts
that `/proc/net/route` has no data route and that loopback connection attempts
fail. It verifies the ZIP and inventory using the existing E3 verifier.

## Cases

Each server and client role runs:

- Valid prefetched evidence.
- Altered archive.
- Missing provenance bundle.
- Wrong trusted-root fingerprint.
- Wrong source ref.

The valid case accepts only after both subjects verify. Rejections leave no
installed destination.

## Limits

Offline verification is not proof of independently current repository ownership
or a fresh trusted root. Namespace isolation removes routing but does not
prove host integrity or that the acquired root/evidence was obtained through
an independent trust channel. Repository name, repository ID and source
constraints are supplied to the pinned CLI policy. No Rekor consistency monitor,
offline freshness authority or revocation service is exercised.

On hosted CI runners that deny unprivileged user/network namespaces, the
workflow records a `platform-limit` result rather than claiming the matrix
passed. The 10-check matrix remains a local-host result until CI provides
the required namespace capability.
