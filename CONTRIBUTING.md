# Contributing to Saegim

Saegim is incubating. You can help by reviewing the edge requirement notes, testing a board against DORAN's Python PoC, or proposing a component. [Project overview](README.md)

Madang's organization rules, including roles and how decisions are made, are in the [roadmap repository](https://github.com/madang-io/roadmap/blob/main/GOVERNANCE.md). This guide adds Saegim's own workflow.

## License and contributions

Saegim licenses its code, HDL and documentation under the Apache License, Version 2.0 (`Apache-2.0`). Under section 5, contributions you intentionally submit for inclusion are licensed under Apache 2.0 unless you explicitly state otherwise. [Full license text](LICENSE)

## What belongs here

Saegim holds the hardware side of a DORAN node: transport drivers, board support, capability adapters, inference engines and their HDL. Code that parses, validates or matches DORAN messages belongs in the [DORAN repository](https://github.com/madang-io/doran), so that every implementation follows the same specification. If a constrained device needs something from the protocol, open an issue in DORAN and link it from your Saegim PR.

## Branches and reviews

`develop` integrates work for the next release. `main` holds released versions. Direct pushes to either branch are blocked.

1. **Start from the latest `develop`.** External contributors push their work branch to a fork. Members with write access can push it to this repository.
2. **Open a PR into `develop`.** PRs from contributors need one approval from the maintainer or a co-owner. Co-owners are Madang organization members. The maintainer may merge their own PRs without a second approval. Every merge into `develop` is a squash merge that uses the PR title as the commit title.
3. **Release from `develop` to `main`.** The maintainer opens a release PR from `develop` to `main`. It needs one approval from another member and is merged with a merge commit, so the history of both branches stays aligned.

New commits on a PR dismiss earlier approvals, and every review conversation must be resolved before merging.

| Prefix | Purpose | Example |
| --- | --- | --- |
| `feature/*` | New functionality | `feature/uart-transport` |
| `fix/*` | Bug fix | `fix/uart-frame-overrun` |
| `hotfix/*` | Urgent fix for a released version | `hotfix/board-clock-config` |
| `docs/*` | Documentation and design notes | `docs/edge-requirement-notes` |
| `release/*` | Release preparation | `release/prepare-0.1` |

Write the description in lowercase English and separate words with hyphens.

## Commit and pull request titles

Write titles in English using [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/), the same format DORAN uses.

```text
type(scope): summary
```

| Scope | Area |
| --- | --- |
| `transport` | Drivers that carry DORAN messages over UART, SPI, BLE and other links |
| `board` | Board support and node firmware for a specific target |
| `adapter` | Code that answers DORAN tasks by calling an inference engine |
| `engine` | Inference engines and their models |
| `hdl` | Hardware description, simulation and FPGA builds |
| `pcb` | Schematics, circuit board layouts and fabrication settings |
| `docs` | Design notes and guides |

Start the summary with an imperative verb, as in `feat(transport): add a UART transport`. Mark a change that breaks compatibility for users of the library with `!` before the colon and a `BREAKING CHANGE:` footer that explains what they must change.

Until Madang decides on a disclosure rule, do not add AI co-author trailers. [Governance](https://github.com/madang-io/roadmap/blob/main/GOVERNANCE.md#language-and-ai-assisted-contributions)

## Prepare a pull request

Use the PR body to answer three questions.

- What problem does this solve? Link the issue, design note or DORAN section it relates to.
- What changes for users of the library? If existing code needs an update, explain how to migrate.
- How did you check it? Name the tests you ran and their result. For a board or transport, include a run against DORAN's Python PoC. For HDL, include the simulation you ran and the target device's resource use.

Keep each commit small enough to review and revert on its own.
