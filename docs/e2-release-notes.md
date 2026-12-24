# E2: synthetic local keyless signing

This experiment signs the ZIP and inventory with short-lived certificates
issued by a **synthetic local issuer**. It does not verify GitHub OIDC,
establish source/build provenance, prove content safety or prevent rollback.
The local transparency log and timestamp authority are test services.

The trust-root fingerprint must be authenticated separately before use.
Release notes, assets, workflow inputs and this repository are not independent
trust channels. The fingerprint printed in this release is only a convenience;
it cannot authenticate the release's own trust root.

## Verify as a client

Use Linux x86_64, Git, Python 3.10+, `sha256sum` and the GitHub CLI. Obtain the
expected lowercase SHA-256 fingerprint of the exact `trusted-root.json` bytes
through a separately authenticated channel and set `E2_TRUST_ROOT_SHA256`.
For this lab, independently provisioning that channel is an explicit
assumption, not something GitHub verifies.

In a directory where `e2-client` does not exist:

```sh
git clone --branch e2-v1.0.1 --depth 1 \
  https://github.com/ai-primitives-attestations/attestation-lab.git e2-client
cd e2-client
bash scripts/install-e1-cosign.sh tools
mkdir downloaded
gh release download e2-v1.0.1 \
  --repo ai-primitives-attestations/attestation-lab \
  --pattern synthetic-collection-1.0.0.zip \
  --pattern synthetic-collection-1.0.0.zip.sigstore.json \
  --pattern inventory.json \
  --pattern inventory.json.sigstore.json \
  --pattern trusted-root.json \
  --dir downloaded
python3 e2.py --cosign tools/cosign-linux-amd64 \
  --trust-root downloaded/trusted-root.json \
  --trust-root-sha256 "$E2_TRUST_ROOT_SHA256" \
  --archive downloaded/synthetic-collection-1.0.0.zip \
  --archive-bundle downloaded/synthetic-collection-1.0.0.zip.sigstore.json \
  --inventory downloaded/inventory.json \
  --inventory-bundle downloaded/inventory.json.sigstore.json \
  --destination verified
```

The verifier pins Cosign and the trust root, enforces the exact synthetic
issuer and identity, checks the certificate SCT, Rekor checkpoint and inclusion
proof, signed timestamp and both signatures, then verifies and safely extracts
the inventory and ZIP. Failures exit nonzero without installing a destination.
It requires the bundled evidence, not the live local services. It does not
perform CT inclusion, global log consistency monitoring or online revocation.
Only the ZIP and inventory are signed; reports, playbook and release notes are
not authenticated by these signatures.
