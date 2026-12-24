# E3: GitHub build provenance

This synthetic experiment verifies a GitHub Actions provenance attestation
for both the ZIP and its inventory. It is not a separate Cosign blob
signature, proof of safe content, automatic revocation, or rollback protection.
The workflow and release metadata are not authenticated by these artifact
attestations. No SLSA level is claimed.

## Client verification

Use Linux x86_64, Git, Python 3.10+ and the GitHub CLI. Obtain the expected
source commit and SHA-256 of the trusted-root file via a separately
authenticated policy channel. Set `E3_SOURCE_COMMIT` and `E3_ROOT_SHA256`
from that channel; this release and its workflow inputs do not supply
independent trust. The verifier code and pinned CLI must also be authenticated
according to the consumer's policy.

```sh
git clone --branch e3-v1.0.1 --depth 1 \
  https://github.com/ai-primitives-attestations/attestation-lab.git e3-client
cd e3-client
bash scripts/install-e3-gh.sh tools
mkdir downloaded
gh release download e3-v1.0.1 \
  --repo ai-primitives-attestations/attestation-lab \
  --pattern synthetic-collection-1.0.0.zip \
  --pattern inventory.json \
  --pattern provenance.sigstore.jsonl \
  --pattern trusted-root.jsonl \
  --dir downloaded
python3 e3.py --gh tools/gh \
  --trust-root downloaded/trusted-root.jsonl \
  --trust-root-sha256 "$E3_ROOT_SHA256" \
  --bundle downloaded/provenance.sigstore.jsonl \
  --archive downloaded/synthetic-collection-1.0.0.zip \
  --inventory downloaded/inventory.json \
  --source-commit "$E3_SOURCE_COMMIT" \
  --source-ref refs/tags/e3-v1.0.1 --destination verified
```

The verifier enforces the pinned CLI binary, trusted-root bytes, repository
name and immutable repository ID, exact signer workflow and workflow/source
commit, source tag, GitHub OIDC issuer, SLSA provenance predicate and
GitHub-hosted runner. It checks each artifact against the bundle before safe
extraction. Offline verification checks historical certificate identity; it
does not establish current repository ownership, current root freshness or
revocation. The source commit and root must not be trusted solely because
they appear in this release.
