# E1: self-managed Cosign signing

This synthetic experiment signs the ZIP and its inventory separately with a
dedicated test key. Verification requires a public key and its SHA-256
fingerprint obtained through a separately trusted channel. A valid signature
proves possession of the corresponding private key, not who controlled it,
how the artifact was built, or whether its contents are safe.

The test fingerprint, over the exact PEM file bytes, is:

```
f9cfd6123bde8654d249626ba6baa020e846957cd5b134ed99db9513021658c4
```

For this demonstration the same fingerprint is published here and in the
repository; neither is an independent trust channel. Real consumers must
authenticate their own expected fingerprint and policy before verifying.
The release is not a source of trust for its own public key.

## Verify as a client

Requirements: Linux x86_64, Git, Python 3.10+, `sha256sum`, and the GitHub CLI
authenticated with `gh auth login`. The installer downloads pinned Cosign
v3.0.3 and compares its digest with the value pinned in the repository; this
is a bootstrap assumption, not an independent verification of Cosign.

Run in a directory where `e1-client` does not exist:

```sh
git clone --branch e1-v1.0.0 --depth 1 \
  https://github.com/ai-primitives-attestations/attestation-lab.git e1-client
cd e1-client
bash scripts/install-e1-cosign.sh tools
mkdir downloaded
gh release download e1-v1.0.0 \
  --repo ai-primitives-attestations/attestation-lab \
  --pattern synthetic-collection-1.0.0.zip \
  --pattern synthetic-collection-1.0.0.zip.sigstore.json \
  --pattern inventory.json \
  --pattern inventory.json.sigstore.json \
  --dir downloaded
python3 e1.py \
  --cosign tools/cosign-linux-amd64 \
  --key policies/e1-signing.pub \
  --key-sha256 f9cfd6123bde8654d249626ba6baa020e846957cd5b134ed99db9513021658c4 \
  --archive downloaded/synthetic-collection-1.0.0.zip \
  --archive-bundle downloaded/synthetic-collection-1.0.0.zip.sigstore.json \
  --inventory downloaded/inventory.json \
  --inventory-bundle downloaded/inventory.json.sigstore.json \
  --destination verified
```

The verifier checks the supplied key fingerprint, both signatures, the
inventory and archive extraction safety before creating `verified`. Success
prints `PASS`; failures exit nonzero. E1 intentionally uses no Rekor,
certificate, timestamp authority or transparency verification. Cosign's
`--insecure-ignore-tlog` flag is necessary for this specific no-log
experiment and must not be interpreted as transparency assurance.

Only the ZIP and inventory are signed; the README, reports, workflow and
other release metadata are not authenticated by these signatures. A valid
old signed release can still be replayed. Signing is a manual local stage,
not an unattended GitHub CI job. Refer to the playbook for key handling and
the results for observed outcomes and remaining limitations.
