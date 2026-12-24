# E0 playbook

## Before a release

1. Use only the synthetic fixtures. Inspect files, commit identity, workflow
   logs, release metadata and the GitHub account profile for personal or
   sensitive information before making a repository public.
2. Verify organization permissions and enable immutable releases if available.
   Record the actual setting and any limitations; a tag is not immutable
   merely because it has a version-looking name.
3. Run the tests and manual build/verify commands in the README. Preserve the
   report, Python version, source commit, archive digest and run timestamps.
4. Review the workflow and pin changes. See the GitHub results for the
   previously observed release and remaining limitations.

## Publishing and consuming

Push the approved release tag only after the above checks pass. Confirm the
build, separate server gate, draft verification, publish and consumer jobs all
succeeded. Download the release into a clean environment and run the README
verification command against those downloaded files. Record the release and
workflow links, exact asset hashes, test results and actual immutability status.
Verification of the unsigned inventory is not publisher authentication.

## Failure or suspected substitution

Do not install or publish on any failed check. Retain the report and compare
the ZIP, inventory and expected source commit in an isolated environment.
If the tag or release already exists, stop; do not replace its contents.
A mutable release may require an independently communicated withdrawal and a
new version. A matching inventory does not rule out replacement of both files.
E0 has no signer, revocation mechanism or reliable offline freshness check.
Key and identity rotation are deliberately deferred to signed experiments.
