# E1 key-based signing playbook

## Provisioning a test key

Use a dedicated encrypted key, generated and retained outside the repository.
Never commit, print, publish or transfer the private key or its password to
GitHub. The signing stage runs locally; GitHub builds the fixture and performs
the server gate and consumer checks. This manual handoff is a deliberate lab
limitation, not an unattended CI signing service. Restrict who can change
workflows, create tags and publish releases; this example does not itself
enforce those administrative controls.

Independently distribute the authorized public-key fingerprint and review
the public key and policy in the tagged commit before trusting either. For a
new experiment key, update the public key and fingerprint, re-run the tests,
and release under a new version. Do not reuse the E1 test key for production.

## Verification and release

Follow the release notes using a clean destination. The server and consumer
must each verify both signatures and the inventory before extracting. A
signature failure, key fingerprint mismatch or unsafe archive stops
installation. `--insecure-ignore-tlog` deliberately excludes transparency;
it is not a general-purpose production policy.

The tagged GitHub run builds the artifact. On a trusted local signer, set
`COSIGN_PASSWORD` without displaying it, then run
`bash scripts/e1-stage-release.sh <tag> <successful-tag-run-id> <private-key> <cosign> <new-work-directory>`.
This revision accepts the two repetition tags `e1-v1.0.2` and `e1-v1.0.3`;
the script and workflow deliberately reject other tags. The release notes and
workflow summary render the client commands for the selected tag.
The script downloads the CI artifact, independently rebuilds and compares it,
signs the ZIP and inventory, stages a draft and dispatches a separate server
gate. The gate and client run on GitHub; the private key stays local. Review
the workflow run, release immutability and test results. A failed draft
remains unpublished; investigate rather than silently replacing a version.
The server-gate job has contents-write permission because GitHub draft releases
are not visible to read-only tokens; this increases the gate's authority and
is an explicit limitation of this experimental GitHub-hosted design.

The dedicated `e1-v1.0.4-negative` tag is reserved for a malformed-signature
draft gate test. Its workflow explicitly disables publication even if the
gate unexpectedly accepts the draft. It is not a release or a client
verification target. For that test, the draft contained the tagged CI build,
the valid inventory signature from e1-v1.0.3, and a deliberately malformed
ZIP signature bundle. Confirm that the gate fails specifically at signature
verification, that publication and consumer jobs are skipped, and that the
draft remains unpublished. A new test requires a new explicitly guarded tag;
do not overwrite the retained draft.

## Rotation, compromise and recovery

On suspected compromise, stop trusting the affected fingerprint. Generate a new dedicated key and
distribute its fingerprint through a separately authenticated channel.
Publish a new version; retain the old evidence for incident analysis. An
offline client cannot learn a changed trust policy automatically and may
continue accepting an old signature until its policy is updated. This lab
does not implement a revocation service or freshness/rollback protection.

Delete the local private key after completing this one-off experiment. To
repeat signing later, provision a new test key and
update the trust policy; old signatures remain verifiable with the old public
key, but must not be accepted after that key is removed from policy.
