# E1 key-based signing playbook

## Provisioning a test key

Use a dedicated encrypted key, generated outside the repository. Provision the
encrypted private key and its password as separate protected CI secrets named
`E1_COSIGN_KEY` and `E1_COSIGN_PASSWORD`; never commit, print or publish either.
The signing job accepts secrets only on the E1 release-tag push, after checking
that the target commit is reachable from the default branch. The repository
must restrict who can change workflows, create tags and read or replace
secrets. This example does not by itself enforce those administrative controls.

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

The release workflow stages and verifies a draft, publishes it only after
the gate succeeds, and checks a fresh download. Review the workflow run,
release immutability and test results. A failed draft remains unpublished;
investigate rather than silently replacing an existing release.

## Rotation, compromise and recovery

On suspected compromise, remove or disable the affected CI secrets and stop
trusting the affected fingerprint. Generate a new dedicated key and
distribute its fingerprint through a separately authenticated channel.
Publish a new version; retain the old evidence for incident analysis. An
offline client cannot learn a changed trust policy automatically and may
continue accepting an old signature until its policy is updated. This lab
does not implement a revocation service or freshness/rollback protection.

Delete the dedicated CI secrets and local private key after completing this
one-off experiment. To repeat signing later, provision a new test key and
update the trust policy; old signatures remain verifiable with the old public
key, but must not be accepted after that key is removed from policy.
