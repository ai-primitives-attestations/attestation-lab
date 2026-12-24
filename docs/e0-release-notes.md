# E0: unsigned integrity baseline

This synthetic release is an **unsigned control**. A matching inventory does
not establish who produced the files, build provenance, freshness, or safety.
Replacing both the archive and inventory can still pass verification.

## Verify as a client

Requirements: Git, Python 3.10+, and the GitHub CLI authenticated with
`gh auth login`. Run these commands in a directory where `e0-client` does not
already exist:

```sh
git clone --branch v1.0.0 --depth 1 \
  https://github.com/ai-primitives-attestations/attestation-lab.git e0-client
cd e0-client
mkdir downloaded
gh release download v1.0.0 \
  --repo ai-primitives-attestations/attestation-lab \
  --pattern inventory.json \
  --pattern synthetic-collection-1.0.0.zip \
  --dir downloaded
python3 e0.py verify \
  --archive downloaded/synthetic-collection-1.0.0.zip \
  --inventory downloaded/inventory.json \
  --destination verified
```

The verifier checks the archive and its entries against the supplied inventory
and safely stages extraction to the new `verified` directory. A successful
check prints `PASS` and exits with status zero; any verification failure exits
nonzero. Do not treat this result as a signature or provenance verification.
The verifier itself is also obtained from GitHub and is not independently
authenticated in E0.

The release also contains the unsigned inventory, build metadata, test
results, README and playbook. See the
[E0 results](https://github.com/ai-primitives-attestations/attestation-lab/blob/main/results/e0-github.md)
for observed checks and limitations.
