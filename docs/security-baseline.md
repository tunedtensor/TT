# TT security evidence

This checklist follows [OpenSSF OSPS Baseline v2026.08.28, Level 1](https://baseline.openssf.org/versions/2026-08-28.html). It describes what a reviewer can inspect. A badge requires a separate self-assessment. An independent audit would have a different scope.

TT’s CLI, local training runners, packaging scripts and release workflows live in [one repository](https://github.com/tunedtensor/TT). Optional model providers, community specs and upstream dependencies have their own maintainers.

| Level 1 controls | How to check |
| --- | --- |
| AC-01.01, AC-02.01 | Maintainers must verify MFA and default collaborator access in GitHub’s organisation settings. Public commit history cannot establish either. |
| AC-03.01, AC-03.02 | Check [rules for main](https://github.com/tunedtensor/TT/rules?ref=refs%2Fheads%2Fmain) for an active pull request requirement, deletion restrictions and bypasses. Verify the rule actually targets the default branch. |
| BR-01.01, BR-01.03 | Inspect [CI](../.github/workflows/ci.yml), [Windows](../.github/workflows/windows.yml) and [publishing](../.github/workflows/publish.yml). Pull requests use read-only repository permissions. The release job passes the tag via the environment. Only the release workflow’s Windows attestation and npm publication jobs can request identity tokens. |
| BR-03.01, BR-03.02 | Official channels use HTTPS for [source and releases](https://github.com/tunedtensor/TT/releases) and [npm](https://www.npmjs.com/package/@tuned-tensor/cli). Check [package provenance](../SECURITY.md#verify-a-package). |
| BR-07.01 | Inspect [ignored credential files](../.gitignore). Confirm GitHub secret scanning and push protection remain enabled. Patterns cannot catch every secret. Use synthetic fixtures. |
| DO-01.01, DO-02.01, GV-02.01, GV-03.01 | See the [guide](guide.md), [bug reporting instructions](../SECURITY.md#report-an-ordinary-bug), [issue tracker](https://github.com/tunedtensor/TT/issues) and [contribution process](guide.md#contributing). |
| LE-02.01, LE-02.02, LE-03.01, LE-03.02 | Compare the [Apache 2.0 license](../LICENSE) with [npm metadata](../package.json). Confirm `package/LICENSE` in the npm archive and see the [Windows packaging step](../scripts/build-windows.ps1). |
| QA-01.01, QA-01.02, QA-04.01 | Inspect the public [history](https://github.com/tunedtensor/TT/commits/main/) and repository scope above. |
| QA-02.01 | Check [Node dependencies](../package.json) and [lockfile](../package-lock.json). Each [training runner](../training) carries its own pyproject.toml and uv.lock. |
| QA-05.01, QA-05.02 | Review tracked files with `git ls-files`. Keep build outputs out of Git. Inspect the compressed calibration data with `gzip -dc training/adapter/src/benchmark_calibration.json.gz \| python3 -m json.tool`. |
| VM-02.01 | Follow the [private reporting instructions](../SECURITY.md#report-a-security-concern). |

See also the [Level 2 security review](security-review.md). Before each assessment, check the current settings, latest release and test results. Keep private access lists and security reports out of the public record.
