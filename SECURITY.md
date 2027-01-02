# TT security policy

## Report a security concern

[Contact the TT maintainers privately on GitHub](https://github.com/tunedtensor/TT/security/advisories/new). Use this channel if you are unsure whether a defect affects security. Keep details out of public issues, discussions and pull requests until we have coordinated disclosure.

Include the TT version, install method, operating system, affected command, expected and observed behaviour, and potential impact. Use a minimal synthetic example. Remove credentials, prompts, records, model weights, cloud identifiers, local paths and private logs. If a credential has been exposed, revoke or rotate it with the issuer.

We support the latest stable release until its successor ships. Older versions
then stop receiving security updates. We welcome reports about all versions.
See the [support, access and remediation policy](docs/security-policy.md) and
[threat model](docs/security-review.md).

## Coordinated disclosure

We aim to acknowledge private reports within five working days. The maintainer checks which versions and configurations are affected, agrees on a private update schedule with the reporter and coordinates a fix or mitigation with affected upstream projects. We aim to publish when a fix is available. If users face immediate harm, we may publish protective steps sooner. We will discuss delays and credit with the reporter before publication.

We publish confirmed vulnerabilities in [GitHub Security Advisories](https://github.com/tunedtensor/TT/security/advisories) and link them in the [release notes](https://github.com/tunedtensor/TT/releases). Each notice should identify affected versions, how to check exposure, impact, workarounds, fixed versions and any CVE. We omit private reports and identifying details unless the reporter agrees.

## Report an ordinary bug

Search [existing issues](https://github.com/tunedtensor/TT/issues) first. If none match, [open an issue](https://github.com/tunedtensor/TT/issues/new) with the version, platform, reproduction steps using sample data and expected and actual results. Use issues to discuss proposed changes or ask for help. See [Contributing](docs/guide.md#contributing) for the review process.

## Know where your data goes

- **Local training.** Protect the workspace, datasets, checkpoints, logs and `~/.tuned-tensor` directory. Review downloaded specs, models and scripts before use. Inspect a plan with `tt pipeline run --dry-run`. That preview does not isolate code you decide to run.
- **Optional agent.** Your model provider receives conversation content and may see filenames and command summaries. Keep secrets out of these fields. Review arguments and destinations before each [approval](docs/agent.md#executing-commands-with-approval). Direct CLI commands run with your own permissions.
- **Remote training.** When you configure [an AWS GPU](docs/local-runtime/aws-gpu.md), training inputs can leave your laptop. Verify the SSH host key independently. Protect remote storage and remove sensitive copies when finished. Keep model servers on loopback unless you have secured access separately.

## Verify a package

Start from [the official npm package](https://www.npmjs.com/package/@tuned-tensor/cli). Check the exact version’s provenance link against [tunedtensor/TT](https://github.com/tunedtensor/TT) and [the release workflow](.github/workflows/publish.yml). The Windows installer has a separate checksum on [GitHub Releases](https://github.com/tunedtensor/TT/releases).

In a disposable directory, set `VERSION` to the version you want to inspect and use a current npm CLI.

```sh
npm init -y
npm install --ignore-scripts --save-exact "@tuned-tensor/cli@${VERSION:?Set VERSION first}"
npm audit signatures
npm audit --omit=dev --audit-level=high
```

Check any failures before using the package. Provenance identifies the source and build process. A clean dependency audit covers known advisories in the audited dependency tree only.

### Verify Windows downloads

For releases with GitHub attestations, use a current GitHub CLI before running the installer. Set `$tag` to the exact published tag and `$file` to the path of the downloaded asset in PowerShell. Repeat for the checksum and any WinGet archive.

```powershell
gh attestation verify "$file" --repo tunedtensor/TT --signer-workflow tunedtensor/TT/.github/workflows/publish.yml --source-ref "refs/tags/$tag"
```

If verification fails, stop and check the repository, tag and file. Older downloads may lack attestations. This check links the bytes to the release workflow. It does not provide an Authenticode signature.

## Review the controls

See the [security assessment](docs/security-review.md) and [OpenSSF Level 1 evidence](docs/security-baseline.md). To exercise approval, workspace and SSH safeguards locally after [development setup](docs/testing.md), run the following tests.

```sh
npm run test:cli -- src/__tests__/agent-approval.test.ts src/__tests__/agent-command-action.test.ts src/__tests__/gpu-executor.test.ts
```

These tests use fixtures. They do not verify your provider, cloud account or deployed host.

Maintainers must scope the npm publishing token to this package and expose it only to the publish step. Prefer trusted publishing when configured. Review GitHub organisation and npm owners together.
