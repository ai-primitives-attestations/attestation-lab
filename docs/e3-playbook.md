# E3 GitHub provenance playbook

**Status: three end-to-end releases and a malformed draft exercised.** Do not treat this
prototype as a production release process. See the
[findings](../results/e3-github.md). The
[privacy preflight](e3-preflight.md) and its explicit approval remain
prerequisites to any signing.

## Trust and privacy

The public-repository action uses public Sigstore and an immutable
transparency log. The reviewed action logs the signing certificate, and its
provenance includes the repository, workflow path, ref, commit and a
workflow-run link. GitHub's OIDC token contains additional claims including
the triggering actor; inspecting the action source does not establish exactly
what all services retain or expose. A bot actor is not an anonymity guarantee.
Runner debug logging must be disabled. Never print or persist the OIDC token;
the debug check alone does not establish that external tools cannot leak it.
The actor probe did not create an E3 attestation.

The gate checks the configured App actor and triggering actor, a reviewed tag
commit, an expected root fingerprint and the `public_log_approved` input.
That input is an operator assertion, not evidence of independent approval.
The actor variable, workflow, approved commit, CLI and trusted root require
independently administered protection. All hosted jobs are part of the same
GitHub trust domain; the draft-reading gate has contents-write permission.
There is a race between checking a tag and subsequent operations: a later
check before publication does not undo a transparency entry.

## Prepare a run

1. Review the exact tagged commit, App actor, action dependencies, public
   metadata and current OIDC claim customization. Obtain explicit approval
   for the irreversible public log entry. This repository's instructions and
   workflow inputs are not an independent authorization channel.
2. Obtain and authenticate a trusted-root snapshot independently. On an
   online machine using the pinned GitHub CLI, for example:

   ```sh
   bash scripts/install-e3-gh.sh tools
   tools/gh attestation trusted-root > trusted-root.jsonl
   sha256sum trusted-root.jsonl
   ```

   Verify the CLI and root acquisition against the operator's own trusted
   policy; a hash calculated locally is not authentication. The workflow
   independently fetches the root and must get exactly the approved bytes.
   A changed snapshot fails closed and needs a fresh review.
3. Use a new, reviewed, supported E3 tag. Record its full commit SHA. Never
   move or reuse a tag or overwrite a draft or published release.
4. Dispatch `.github/workflows/e3.yml` **as the approved App installation**
   on that tag, with `approved_commit`, `trust_root_sha256` and
   `public_log_approved=true`. Do not put App keys or tokens in inputs,
   command arguments, logs or the repository. Triggering with a personal
   account, absent consent, the wrong tag or a mismatched commit must fail
   before the attesting job.

## What the workflow attempts

The build produces the fixture twice, compares both ZIP and inventory, and
attests both subjects in one provenance bundle. It stages a new draft,
compares its contents with the build and verifies it in a separate server
job. A separate publish job re-downloads and re-verifies the draft and
tag before publication. A fresh consumer job then downloads and verifies
the released files. The workflow summary and release include client
instructions.

`e3-v1.0.4-negative` is reserved for a malformed-bundle draft test.
Publication is independently disabled for that tag even if verification
unexpectedly succeeds. The test still creates a public attestation before
corrupting its draft copy and therefore also needs explicit privacy approval.

On failure, do not overwrite or publish the draft. Record the failed run,
its precise stage and the recovery decision. The verifier enforces both
artifact attestations and safe extraction, but does not prove content safety,
freshness, automatic revocation, current offline repository ownership, or a
SLSA level. A compromised trusted workflow can make misleading provenance
claims.
