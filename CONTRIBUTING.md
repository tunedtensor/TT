# Contributing to TT

Thank you for helping improve TT, the open-source CLI for training, evaluating
and serving small models on hardware you control. You can contribute without
a GPU, a cloud account or an API key.

## Find a way to help

- **Make your first contribution.** Browse the
  [good first issues](https://github.com/tunedtensor/TT/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22good%20first%20issue%22)
  for focused documentation, tests and bug fixes.
- **Help with compatibility.** Browse
  [help wanted](https://github.com/tunedtensor/TT/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22help%20wanted%22)
  for platform, hardware and model checks. A reproducible report is valuable
  even if you cannot provide a patch.
- **Improve examples.** Share a small, synthetic model task or contribute a
  reusable spec to [community-specs](https://github.com/tunedtensor/community-specs).
  Start with the [spec workflow](docs/spec-workflow.md).
- **Report a bug or suggest an improvement.** Search
  [issues](https://github.com/tunedtensor/TT/issues) and
  [open pull requests](https://github.com/tunedtensor/TT/pulls) first.

If you want to work on a starter issue, comment with your intended approach
and check that someone else is not already working on it. Discuss substantial
changes in an issue before implementing them. In particular, coordinate changes
to training and evaluation semantics, permissions, dependency policy or release
tooling with maintainers. Use [private reporting](SECURITY.md#report-a-security-concern)
for security concerns.

## Set up a development checkout

Read [AGENTS.md](AGENTS.md) for repository conventions. Install
[Node.js 22.19 or later](https://nodejs.org/) and
[uv](https://docs.astral.sh/uv/) for the locked Python environments.
The full test gate also needs the platform tools documented in
[Testing](docs/testing.md). No Docker, GPU or provider credentials are needed
for the standard deterministic tests.

Fork the repository, clone your fork and create a branch from its current main
branch. From the checkout:

```sh
npm ci --no-audit --no-fund
npm run build
node dist/index.js --help
npm run test:workflows
```

The first dependency installation may download packages. Use an isolated
checkout and synthetic fixtures; do not use an existing private project or
configure a real provider just to run tests.

## Run the tests

Every major change must add or update automated tests in the same pull request.
This includes new behaviour, interfaces, storage formats, permissions,
dependencies that change runtime behaviour and release tooling. Test the
expected result and a failure or boundary case.

| Change | Suggested focused check |
| --- | --- |
| Terminal rendering | `npm run test:cli -- src/__tests__/terminal-markdown.test.ts` |
| Commands and help | `npm run test:cli -- src/__tests__/cli.test.ts src/__tests__/agent-commands.test.ts` |
| Agent permissions | `npm run test:cli -- src/__tests__/agent-approval.test.ts src/__tests__/agent-command-action.test.ts` |
| Training, evaluation and serving workflows | `npm run test:workflows` |
| Python engines | `npm run test:adapter`, `npm run test:decision` or `npm run test:foundation` |
| Native Windows CLI | `npm run test:windows` |
| Full change gate | `npm run check` |
| Built package on Linux/macOS | `npm run test:package` (after building) |

For a code change, run the focused tests and `npm run check` before opening a
ready pull request. For documentation-only changes, review the rendered
Markdown, check links and verify any changed commands. Report checks you
could not run rather than claiming they passed. Follow
[Testing](docs/testing.md) for platform coverage and real model evaluation,
and the [security and release policy](docs/security-policy.md) for required
security checks.

The deterministic workflow tests exercise product contracts with controlled
model/process responses. They are not evidence of learned model quality,
real cloud behaviour or GPU compatibility. Live provider tests and training
are optional, may have costs and are not needed for most starter issues.

## Find the relevant code

| Area | Start here |
| --- | --- |
| CLI and command discovery | [CLI](src/cli.ts), [command tree](src/command-tree.ts), [local runtime CLI definitions](src/local-runtime/cli-definitions.ts) |
| Terminal interaction | [shell](src/shell.ts), [Markdown renderer](src/terminal-markdown.ts), [terminal tests](src/__tests__/terminal-markdown.test.ts) |
| Agent and approvals | [agent tools](src/agent-tools.ts), [approval handling](src/agent-approval.ts), [command policy](src/agent-command-action.ts) |
| Specs and training pipeline | [pipeline](src/pipeline.ts), [orchestrator](src/local-runtime/orchestrator.ts), [training backends](src/local-runtime/training-backends.ts) |
| Datasets and evaluation | [dataset splitting](src/local-runtime/dataset-split.ts), [evaluation](src/local-runtime/evaluation.ts), [benchmarks](src/local-runtime/benchmark-runner.ts) |
| Hardware and remote execution | [hardware](src/local-runtime/hardware.ts), [GPU executor](src/local-runtime/gpu-executor.ts), [Windows guidance](docs/windows.md) |
| Python implementations | [adapter](training/adapter), [decision](training/decision), [foundation](training/foundation), [serving](training/serving) |
| Tests and examples | [CLI tests](src/__tests__), [workflow tests](src/__tests__/workflows), [example specs](examples/single-spec) |

Keep the change scoped to the agreed problem. Preserve TT's local-first
operation, existing spec and permission boundaries, and reproducible evaluation.
Do not weaken a test or security gate to make CI green.

## Report compatibility results

For hardware, operating-system or model compatibility reports, include:

- TT version or commit, OS and architecture, Node and uv versions, and
  relevant CPU, GPU and memory information.
- The command and a public synthetic spec or minimal reproducible fixture.
- Expected and observed results, including whether you ran a preview, actual
  training, evaluation or serving. Include failures and skipped checks.
- If reporting performance or quality, include the sample count, configuration,
  measurement method and comparable baseline. Do not claim a speedup or model
  quality gain from unmatched runs.

Never publish credentials, private datasets, raw private logs, model weights
you cannot redistribute, or identifying local/cloud paths. For security
reports use the private channel in [SECURITY.md](SECURITY.md).

## Open a pull request

Open your PR against `main`. Drafts are welcome if you want early feedback.
In the description:

- Link the issue, explain the user-visible problem and what changed.
- Include reproduction steps, tests and results, with platform or hardware gaps.
- Flag changes to network access, data handling, persistence, permissions,
  model behaviour, dependencies or release tooling.
- For CLI interaction changes, include a short before/after transcript using
  synthetic data. Cover important failure and recovery states.

Respond to reviewer feedback and resolve failing required checks before merge.
A maintainer makes the merge decision; automated review advice is not
independent human approval.

## Contribution terms

TT is licensed under the [Apache License 2.0](LICENSE). Under section 5,
contributions intentionally submitted for inclusion are under those terms
unless you explicitly state otherwise or a separate agreement applies.
Submit only material you have the right to contribute. For third-party code,
data or models, document their source, licence and any required notices.
