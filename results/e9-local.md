# E9 OCI layout: local findings

Status: local Podman OCI image and layout experiment, not GHCR publication,
Cosign signing or an attestation stack.

## Observed behavior

The synthetic scratch OCI image exported two subjects with:

- ZIP SHA-256: `3f98c36f22a78896178fef63287b2ce497edc7ba62b29305145ed958b87bd6fb`
- Inventory SHA-256: `7dd9a49f904dfcbbca8224c04b2208036628aba3be5c9252d11a03e5c72dd6af`

A final local build reported:

- Image ID: `cfcdd6fdf33b375a34ce87966a4933bc8749ce52eead2557193cb0201dbd2e49`
- Layout/manifest digest:
  `sha256:2c83ab80d36712ab47bf9410d1ad3be8700c1e5d0491f0c3996af4ad2475b306`

The 10-check server/client matrix passed:

- Matching OCI subjects accepted.
- A digest-pinned layout shape accepted.
- Altered archive subject rejected.
- Mutable tag versus digest explicitly distinguished and rejected as a pin
  case.
- Missing layout rejected.

See [the build report](e9-build-local.json) and
[machine-readable matrix](e9-local.json).

## Tradeoffs

OCI distribution is more standard for tooling attachment than a release asset,
but image tags and manifest digests are distinct. Registry discovery, package
retention and platform metadata require explicit policy. The local layout does
not contain a signature or provenance attestation.

Podman export/list behavior was exercised locally. It does not prove GHCR
handling, public package visibility, registry immutability, platform
verification or independent registry identity. The next decision is whether
to create a public GHCR package; no publication is implied by this experiment.

The approved public E9 workflow ran and pushed an image, then authenticated
a digest-pinned pull. The public rerun artifact recorded GHCR manifest digest
`sha256:9fe63f3844dcdcef250487a5c1b2bcadb5760c01ae68c5ce1fd531c6600a4e`.
It passed 10/10 OCI matrix outcomes. Subsequent anonymous bearer-token and
Podman pull checks failed with unauthorized. Therefore package visibility
must remain private/unknown until an anonymous pull succeeds.
