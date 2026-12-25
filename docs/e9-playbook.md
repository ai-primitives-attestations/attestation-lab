# E9 OCI layout

This experiment builds one synthetic package as a scratch OCI image using
Podman. It tests exact subjects, exported layout discovery and manifest
digests. It does not publish to GHCR or create an attestation.

## Reproduce

Use Linux x86_64 with Podman and the standard lab fixture:

```sh
mkdir -p /path/to/e9-source
python3 e0.py build --source fixtures/collection --output /path/to/e9-source
python3 e9.py build \
  --archive /path/to/e9-source/synthetic-collection-1.0.0.zip \
  --inventory /path/to/e9-source/inventory.json \
  --context /path/to/e9-context \
  --tag localhost/e9-synthetic:v1 \
  --layout /path/to/e9-layout \
  --digest /path/to/e9-digest.txt \
  --report /path/to/e9-build.json

python3 tests/test_e9.py \
  --archive /path/to/e9-source/synthetic-collection-1.0.0.zip \
  --inventory /path/to/e9-source/inventory.json \
  --role both --report /path/to/e9-results.json
```

The image contains the ZIP and inventory at its root. The harness creates a
temporary container and exports its root filesystem, verifies exact SHA-256
subjects, pushes the image to a local `dir:` OCI layout and records the
manifest digest file.

## GHCR boundary

Public GHCR publication is a separate approval-bound operation. It requires
explicit scope for the target package, public visibility, registry account
permissions and cleanup. Use a digest reference for verification; do not treat
an image tag as immutable. The matrix is not a Cosign or Sigstore attestation
experiment and does not establish package provenance.
After approval, the workflow logs in to GHCR with the GitHub Actions token,
publishes a commit-SHA tag and `latest`, and verifies a digest-pinned pull.
The commit-SHA tag and `latest` are mutable reference names; the manifest
digest is the pinned subject. Package visibility is controlled in GHCR package
settings and is not inferred from repository visibility.
The workflow verifies only an authenticated registry push and digest-pinned
pull. Anonymous pull success is a separate visibility check. Do not call the
package public unless an anonymous bearer-token and digest manifest request
both succeed.

## Limits

The local image is synthetic and not public. Podman image/config behavior,
platform metadata, registry retention and signature attachment are not
independently audited. A GHCR run may expose repository, workflow and package
metadata under public-visibility settings.
