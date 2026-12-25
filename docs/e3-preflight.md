# E3: GitHub provenance preflight

Status: the preflight preceded one E3 attestation and release. See the
[first-run findings](../results/e3-github.md) for observed behavior and
remaining gaps. This document retains the preflight context.
The [experiment plan](../experiment-plan.md) defines the full release and
verification matrix.

## Which identity is needed?

There are two distinct identities:

- The **triggering actor** starts the GitHub Actions run. Its public run
  record can identify that account. The proposed privacy gate restricts this
  actor to an approved non-personal identity.
- The **signing identity** is the GitHub Actions workflow identity asserted
  through GitHub OIDC and certified by Sigstore. An App or account that
  triggers the run is not itself the workflow signing certificate.

Possible triggering actors include:

| Option | What it means | E3 consequence |
|---|---|---|
| Existing GitHub user login | The account already used for repository operations dispatches the run. | Technically plausible, but the public run can link back to that user. It is not suitable for the chosen non-personal-actor policy unless independently confirmed to be an appropriate non-personal automation account. |
| Dedicated automation user | A separate GitHub user account is operated for the lab. | Its non-personal status and public profile/history require review; its credentials remain with the operator. |
| GitHub App installation | An installed app uses an installation token to call the workflow-dispatch API. GitHub attributes installation API requests to the app. | The endpoint supports GitHub Apps. Confirm installation scope and least-privilege Actions permissions, and **test the resulting actor and triggering actor without requesting OIDC** before enabling signing. The subsequent probe result is recorded below. |

These are options, not a requirement to create both an account and an App.
An App can have administrators and linked activity, so it does not guarantee
anonymity. A workflow's built-in `GITHUB_TOKEN` is a separate, short-lived
job credential; it is not the GitHub OIDC signing identity and does not by
itself prove who initiated the run.

## Privacy gate

GitHub says that attestations from public repositories use the public Sigstore
instance and are written to a publicly readable, immutable transparency log.
GitHub's OIDC token includes an initiating actor and actor ID. This does not
by itself establish that those exact fields appear in the transparency entry,
but a provenance statement can link to a publicly visible workflow run and
its triggering account. An irreversible record cannot be sanitized afterward.

The selected approach is a **user-managed non-personal automation identity**.
A bot name alone does not establish that its metadata or linked history is
free of personal information. Before issuing a token or attestation:

1. The operator confirms that the automation identity and its public profile,
   triggering history, commit and tag metadata, repository settings and
   workflow inputs are suitable for public disclosure. Do not send credentials
   to this lab or record them in the repository.
2. The operator supplies the independently approved actor as the repository
   configuration variable `E3_AUTOMATION_ACTOR`. A prospective attesting job
   must fail closed before requesting an OIDC token unless both the workflow
   actor and the triggering actor match that configured identity. Test missing and
   mismatched configuration without issuing a token.
3. Use a manually dispatched, explicitly approved tag and synthetic fixture.
   Do not attest pull requests, automatic branch builds or unreviewed refs.
   Recheck that the tag resolves to the reviewed commit before publication.
4. Review the pinned action, GitHub's documented OIDC claims, organization
   claim customization, workflow event inputs and expected provenance fields.
   Inspect only non-secret metadata. Never print, upload, persist or decode
   an actual OIDC token for inspection. Source inspection cannot guarantee
   exactly what every external service will retain or expose.
5. Proceed only if the residual exposure is acceptable and the non-personal
   identity can actually dispatch the workflow. Otherwise E3 remains blocked;
   a local simulation is not evidence of GitHub-native attestation.

As of this preflight, the repository is public and the organization API
reported zero configured repository custom properties included in OIDC
tokens. This is a point-in-time observation and must be checked again before
signing.

## Preparing the GitHub App route

1. As an organization owner or authorized App manager, open the organization's
   **Settings → Developer settings → GitHub Apps → New GitHub App**. Enter a
   globally unique, non-personal App name and use
   `https://github.com/ai-primitives-attestations/attestation-lab` as the
   homepage. Leave callback and setup URLs blank, do not request user
   authorization, and clear **Webhook → Active**. Under **Repository
   permissions**, set **Actions** to **Read and write**; leave **Metadata**
   at its required read-only default and all other permissions at no access.
   Select **Only on this account** and create the App. Do not grant Contents
   write merely to run the actor probe.
2. In the new App's settings, select **Install App**, choose the
   `ai-primitives-attestations` organization and **Only select repositories**,
   then select `attestation-lab`. Organization policy may require approval.
   On the App settings page, note the App ID and generate a private key. Store
   the downloaded key securely outside the repository; do not share it.
   The App's installation settings URL contains the installation ID. These
   IDs identify the App and installation; they are not the private key.
3. Keep the App private key and installation token in an operator-controlled
   secure environment. Do not paste them into chat, repository files, logs,
   command arguments or workflow inputs. Installation access tokens expire;
   create one as documented by GitHub and limit its repository access and
   permissions where supported.
4. Use the App installation token, **not** an App acting on behalf of a user,
   to send `workflow_dispatch` to
   `repos/ai-primitives-attestations/attestation-lab/actions/workflows/e3-actor-probe.yml/dispatches`.
   The request body must specify `ref` as `main` and `inputs.expected_actor`
   as the App's expected `<app-slug>[bot]` login. Supply authentication
   through the operator's secure client, never through an exposed command
   argument. The App must be installed before obtaining its installation token.
   For example, with the installation token already supplied securely to
   `gh` and HTTP debugging disabled:

   ```sh
   gh api --method POST \
     repos/ai-primitives-attestations/attestation-lab/actions/workflows/e3-actor-probe.yml/dispatches \
     -f ref=main -f 'inputs[expected_actor]=<app-slug>[bot]'
   ```

   Replace the placeholder with the non-personal App bot login. Do not put
   the installation token in this command or the shell history.
5. Inspect the probe's workflow result. It compares both actor fields to the
   expected bot login without printing those fields. It has no repository
   permissions, checks out no code and does not request OIDC or create an
   attestation. If it fails, do not proceed to signing; investigate attribution
   and permissions. A successful probe is evidence of this run's attribution,
   not a guarantee of anonymity or future configuration.
6. After a successful probe and privacy review, configure the approved bot as
   `E3_AUTOMATION_ACTOR` and apply the same check to the future attesting
   workflow. Protect the variable and workflow from unauthorized changes.
   The probe alone does not set the variable or publish anything.

The App installation reports selected-repository access with Actions write and
Metadata read; its full repository selection was not inspected. An installation
token restricted to the lab repository was used to dispatch the
[successful actor probe](https://github.com/ai-primitives-attestations/attestation-lab/actions/runs/51684940334).
Both actor fields matched the expected App bot, and the approved bot is now
configured in `E3_AUTOMATION_ACTOR`. The probe did not request OIDC or create
an attestation. This verifies attribution for that run only; it does not
establish anonymity or authorize later publication.

## Proposed experiment

- Build the existing inert ZIP twice, compare bytes and inventory, and
  authenticate the ZIP and inventory as attestation subjects. A separate
  authenticated inventory is necessary because it is consumed by the
  extractor; its relationship to the ZIP must also be checked.
- Start from the official `actions/attest` v4.2.2 commit
  `1e69f48acb82d1966a394da916b4c1698aa569d6`, subject to source and dependency
  review. The attesting job needs `id-token: write`, `attestations: write`
  and `contents: read`; give other jobs only their required permissions.
  Do not enable artifact-metadata or package write permissions unnecessarily.
- Retain the produced Sigstore bundles, stage a draft, and separately verify
  before publication. A fresh client downloads and verifies again. The
  public-release notes and workflow summary must explain client verification,
  independently provisioned policy, and limitations.
- Test `gh attestation verify` with an independently configured repository,
  exact signer workflow, source commit, source ref, OIDC issuer and
  `https://slsa.dev/provenance/v1` predicate type. Check how the pinned CLI
  actually enforces each field; do not infer enforcement from flag names.
  Require both artifact attestations and run safe inventory extraction.
- Test rejection of changed artifacts, missing or malformed evidence, wrong
  repository, workflow, source commit, ref and predicate, plus signed unsafe
  archives where feasible. Test the actual draft gate, not just a local
  verifier. Keep failed drafts unpublished.
- Capture timings, sizes, evidence, client commands, privacy exposure and
  policy gaps. A GitHub-generated SLSA-format statement is a claim, not by
  itself a separately audited SLSA-level assessment or proof of safe content.
  Predicate data may be influenced by the originating workflow.

The local CLI observed during preflight is `gh` 2.104.0. Its help documents
repository, signer workflow, source digest/ref, predicate, OIDC issuer and
bundle options. Offline bundle verification compares historical repository
names; GitHub recommends separately checking the certificate's immutable
repository ID. Root provisioning, freshness, revocation, actual verifier
behavior and the ability to reproduce builds remain to be tested.
See the [preliminary verifier findings](../results/e3-verifier-feasibility.md)
for limited interoperability and local orchestration results.

The pinned action's source and its lockfile-pinned `@actions/attest` 3.2.0
package were inspected for provenance and signing behavior. The package
archive matched the lockfile integrity value. The predicate generator
includes the repository, ref, workflow, commit and a run URL; the action
also logs the generated certificate. This review did not prove that the
bundled distribution exactly matches the source or identify all data
retained by external services. The [playbook](e3-playbook.md) records the
remaining release and privacy gates.

## References

- [GitHub: artifact attestations and public transparency](https://docs.github.com/en/actions/concepts/security/artifact-attestations)
- [GitHub: OIDC token claims](https://docs.github.com/en/actions/reference/security/oidc)
- [GitHub: authenticating as an App installation](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/authenticating-as-a-github-app-installation)
- [GitHub: registering a GitHub App](https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/registering-a-github-app)
- [GitHub: workflow dispatch API](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event)
- [GitHub: App permissions for API endpoints](https://docs.github.com/en/rest/authentication/permissions-required-for-github-apps)
- [GitHub CLI: attestation verification](https://cli.github.com/manual/gh_attestation_verify)
- [GitHub: offline attestation verification](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/verify-attestations-offline)
- [actions/attest v4.2.2](https://github.com/actions/attest/tree/1e69f48acb82d1966a394da916b4c1698aa569d6)
