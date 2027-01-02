# TT security review

30 December 2026 · CLI 0.38.0 and release workflow · [OpenSSF Baseline Level 2](https://baseline.openssf.org/versions/2026-08-28.html#level-2)

## Who can change a release?

[@weijianzhg](https://github.com/weijianzhg) administers the GitHub repository, reviews merges, manages release credentials and coordinates [private reports](../SECURITY.md). Contributors propose changes through the [guide](guide.md#contributing). Include only material you have the right to license under [Apache 2.0](../LICENSE). The [GitHub contribution terms](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service#6-contributions-under-repository-license) apply when adding content.

Check repository roles, organisation owners and npm package maintainers before delegating access. Update this list when responsibilities change. Record any manual exception to a failed optional check on the PR, with the reason and alternative verification. Required checks must pass.

## Dependencies and build

Prefer a maintained upstream with a compatible licence, a clear source and support for the target hardware. Explain why an existing library cannot meet the need. Review new install scripts, native code, transitive updates and security advisories before merging. Change manifests and their locks together.

- The [CLI](../package.json) uses npm and [package-lock.json](../package-lock.json). On Linux with Node 22, Bash, uv, rsync, GNU coreutils and util-linux, run `npm ci` and `npm run check`. The build uses tsup to emit `dist/index.js`. Run `npm run test:package` to check the consumer installation. See [test prerequisites and platform coverage](testing.md).
- Each [Python project](../training) declares packages and indexes in `pyproject.toml` and resolves them in `uv.lock`. Review the lock diff in the affected project and test with frozen resolution. Test GPU-specific changes on the target backend. Verify model revisions, licences and tokenizer compatibility separately from library versions.
- [Windows packaging](../.github/workflows/windows.yml) verifies the Inno Setup download by digest and uses the tested npm archive. [Dependabot](../.github/dependabot.yml) proposes weekly GitHub Actions updates. Check the pinned commit against the upstream release before accepting.

## Interfaces and risk assessment

The assessment prioritises routine handling of untrusted inputs and the reach of a single mistake. Revisit it when changing an interface, trust boundary or release path.

| Actor and interface | Most important risk | Controls and remaining exposure |
| --- | --- | --- |
| Operator → [CLI and workspace](spec-workflow.md) → [Python workers](local-runtime/architecture.md) | High. A shared spec, dataset or evaluation script can affect files and compute under the operator's account. | Inspect the spec, paths and scripts, then preview with `tt pipeline run --dry-run`. The preview cannot make arbitrary code safe. Isolate untrusted work and protect run logs, caches and weights. |
| [Agent](agent.md) ↔ configured provider → approved local actions | High. Model suggestions may disclose inputs or trigger an unintended command. | Inspect arguments and destinations before approval. Keep secrets out of conversations. The external provider controls retention. Test approval and cancellation with the [security checks](../SECURITY.md#review-the-controls). |
| Operator ↔ [AWS training host](local-runtime/aws-gpu.md) via AWS tools, SSH and rsync | High. A wrong host or retained volume can expose training records. | Verify the host key and transfer scope, limit access and remove remote copies. Check the instance separately after a timeout. |
| CLI ↔ registries and model sources → [serving process](local-runtime/serving.md) ↔ HTTP clients | High on shared networks. Imported code and model files run locally. A listening server can expose prompts and consume GPU time. | Use trusted model sources, check dependency advisories for the separate serving environment and bind to loopback. Secure any remote access separately. |
| Maintainer → [release workflow](../.github/workflows/publish.yml) → npm and GitHub downloads | High impact across installations. Altered packages could run on every user's machine. | A release tag must match the package version. Separate jobs attest Windows files, publish the prepared npm archive with provenance and upload the same Windows files. Verify each download against its tag. A compromised maintainer or build input still requires investigation. |

Use a fresh version for every release. Summarise functional and security changes, affected versions, mitigations and upgrade instructions in the release notes. Confirm [verification](../SECURITY.md#verify-a-package) on the published bytes before citing a release as signed.

## Threat model for the CLI and release pipeline

The operator controls the workspace and approved actions. Treat imported model
files, datasets, generated commands, provider responses and network clients as
untrusted. The host OS, chosen execution environment, release workflow and any
remote host given plaintext training data are in the trusted base.

| Boundary and critical path | Threat and impact | Required defence and verification |
| --- | --- | --- |
| Provider → tool proposal → local execution | A stale approval authorises a different command or workspace. High impact. | Bind consent to the reviewed action and reject changes or replay. Run [approval](../src/__tests__/agent-approval.test.ts) and [command](../src/__tests__/agent-command-action.test.ts) tests. |
| Project input → Python worker → local artifacts | Untrusted scripts, model code or paths modify files or disclose training data. High impact. | Inspect provenance, isolate external code, limit inputs and test [artifact handling](../test/local-runtime/artifacts.test.ts). A dry run does not sandbox code. |
| Operator → SSH transfer → GPU host | A wrong destination or incomplete teardown exposes the dataset or consumes budget. High impact. | Verify host identity and transfer scope. Run [GPU executor tests](../src/__tests__/gpu-executor.test.ts) and independently confirm instance shutdown and storage deletion. Local tests cannot verify cloud state. |
| Network client → inference service | Unauthorised remote inference discloses prompts or exhausts GPU memory. High impact. | Bind to loopback by default, review the [serving configuration](local-runtime/serving.md) and confirm the listening address before exposing a model. A shared host remains a trust boundary. |
| Dependency registries → package → installer | Runtime dependency resolution diverges from the build lock or an installer is substituted. High impact. | Inspect the installed Windows tree, include the private Node runtime version, verify the exact archive and installer hashes, check signed provenance and exercise the Windows installation tests. Review differences from the lock before release. |

The maintainer must revisit affected rows for major changes to specs, approvals,
providers, transport or packaging. Record residual exposure and test evidence on
the PR. Pause publication on any failure of the approval or isolation boundary.
