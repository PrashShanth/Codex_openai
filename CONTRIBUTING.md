# Contributing

Thanks for helping improve Entire. This guide covers the usual workflow for
changes to the CLI. If a repository-specific instruction or maintainer request
conflicts with this guide, follow the more specific instruction.

## Before you start

- For a bug, search the existing issues and open one if you need to discuss the
  problem or a proposed fix.
- For a larger change, open an issue or discussion first so the approach can be
  agreed on before you invest in implementation.
- Keep changes focused. Include or update documentation when behavior,
  commands, configuration, or setup instructions change.

## Set up the development environment

The project uses [mise](https://mise.jdx.dev/) for its toolchain and tasks.
Install mise, then run these commands from the repository root:

```sh
mise install
mise trust
mise run build
```

The first `mise trust` may ask you to trust the repository's mise configuration.
The packaged CLI does not require Go to run; Go is needed when building from
source. See the README for the current Go version requirement and platform
details.

## Make and check your change

Create a branch for your work and keep each change scoped to its purpose. Before
opening a pull request, run the checks that match the affected code:

```sh
mise run fmt
mise run test
mise run lint
```

For integration-sensitive changes, also run the relevant broader checks:

```sh
mise run test:integration
mise run test:ci
```

If a check cannot run in your environment, mention that and why in the pull
request. Add tests for bug fixes and new behavior where practical, and update
existing tests when behavior changes.

## Open a pull request

- Describe the problem and the behavior your change introduces or fixes.
- Link related issues and explain any meaningful tradeoffs or limitations.
- Include the commands you ran and their results.
- Add documentation or examples when they help users understand the change.
- Keep the pull request focused and respond to review feedback with follow-up
  commits.

## Protect credentials and session data

Never include passwords, tokens, private keys, or real user data in code,
examples, issues, or pull requests. Review generated output before sharing it.

Entire can record agent prompts and transcripts in checkpoint refs. Secret
redaction is best effort, and checkpoint data may be visible to people who can
access the configured checkpoint repository. Review the checkpoint and its
destination before pushing session data, especially when contributing to a
public repository. See the README's **Security & Privacy** section for details.
