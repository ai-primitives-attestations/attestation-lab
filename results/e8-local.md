# E8 reusable builder comparison: local findings

Status: local and non-signing workflow comparison, not an independently
audited builder or SLSA level assessment. No public attestation or release
was created. See the [playbook](../docs/e8-playbook.md).

## Observed behavior

The baseline and reusable builders both produced:

- ZIP SHA-256: `3f98c36f22a78896178fef63287b2ce497edc7ba62b29305145ed958b87bd6fb`
- Inventory SHA-256: `7dd9a49f904dfcbbca8224c04b2208036628aba3be5c9252d11a03e5c72dd6af`

The server/client matrix passed 4/4:

- Matching baseline and reusable outputs accepted for both roles.
- An altered baseline archive was rejected for both roles.

The reusable workflow is pinned by the caller commit; the baseline is inline
workflow code. This does not make the reusable builder independently controlled:
both currently run in the lab repository and share the same GitHub trust domain.

## SLSA 1.2 mapping

The approved plan requires mapping observed controls to the exact SLSA
version and Build requirements rather than claiming a level from an attestation.
The experiment observed:

| Area | Evidence |
|---|---|
| Build execution | A deterministic Python builder is called by both jobs. |
| Reproducibility | Both produced exact ZIP and inventory bytes. |
| Script pinning | Reusable workflow source is associated with the caller commit. |
| Source provenance | Not tested; source controls belong to a separate E3/SLSA Source review. |
| Platform isolation | No independent audit or isolation proof. |
| Hermetic/network behavior | Not instrumented. |
| Build provenance | The workflow creates no signing/attestation evidence in this experiment. |

This evidence supports only “observed byte reproducibility” and a reusable
workflow structure. It does not prove Build L1, L2 or L3.

## Tradeoffs

**Benefit:** reusable build code provides a reviewable, shareable builder
definition and makes output differences visible. **Cost:** it still requires
workflow input auditing, dependency pinning, runner trust and provenance
identity. Reusability can create a shared control plane: compromise of the
workflow or platform affects every caller.

Independent platform isolation, network/file-system instrumentation and
runner attestation remain unproven. A later experiment may use a separate
repository or organization for the reusable builder to test control separation.

The [public non-signing workflow](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51837497435)
passed at commit `becdcd633d58309ca7da45fcdae6a1f02dcbc858`. Its baseline
and reusable jobs produced the exact digests listed above, and the downloaded
comparison artifact passed 4/4 matrix outcomes. The workflow created no
attestation or release.
