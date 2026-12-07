# AI Usage Policy

Simple AF welcomes contributions from everyone, including contributions created with the help of AI tools such as GitHub Copilot, Cursor, Claude, ChatGPT, and similar assistants. This page describes what we expect from contributors who use these tools.

## Using AI for Code

It's OK to use AI to generate code, draft tests, fix bugs, or help you find your way around `k1/`, `rpi/`, `config/`, `tools/` and `tests/`. AI is a tool, and when it helps you ship a good change, we're happy to have it.

Regardless of whether the code is written by you or by an AI, it still has to meet the project's standards:

- Relevant tests must pass. See [Running Tests](readme.md#running-tests).
- New Python code in `tools/` should come with tests in `tests/`.
- Shell scripts and config macros have no test suite. Check a script with `sh -n` or `bash -n`, matching its first line, and Python with `python3 -m py_compile`. None of these checks a config macro, so read it through and test it on a printer. A syntax check on your computer doesn't prove a script works on the printer's shell either.
- Match the style of the code around your change.

> [!WARNING]
> Simple AF runs on people's printers. Check anything an AI adds that installs a dependency, downloads something, or pipes a download into a shell. New downloads should be pinned to a commit.

## Interacting with Maintainers Should Be Human

When it comes to interacting with the project (PR descriptions, code review replies, issue comments, and discussion threads), we expect to interact with real humans, not AI-generated replies.

Please do not:

- Paste a reviewer's comment back into an AI and post the raw output as your reply.
- Have AI write your PR description.
- Generate issue descriptions wholesale from AI without reading and editing them yourself.
- Use AI to argue with maintainers on your behalf.
- Have AI make the commits for you, or add `Co-Authored-By`, `Signed-off-by` or "Generated with" lines naming an AI.

Maintainer bandwidth is limited, and the conversation around a change (especially around printer models, probes, mounts and Kalico compatibility) is where most of the value of code review lives. If that conversation is between an AI on one side and a human on the other, it stops being useful.

## Disclose When AI Was Used

If AI was used to generate a significant portion of an issue, PR, or the code it contains, please say so in the submission. A short note in the PR description is enough, for example: "The initial implementation was drafted with Claude and then reviewed, tested, and edited by me on a K1C with a Beacon."

Spelling, grammar and formatting help doesn't need to be disclosed.

Issues and pull requests that don't follow this policy, or that show the author hasn't read or tested them, may be closed without review. Contributors who repeatedly ignore this policy may be blocked from contributing.

## Quality Over Quantity

Please resist the temptation to open many pull requests at once, for example by pointing an AI tool at the codebase and submitting whatever it produces.

A stack of simultaneous, similar pull requests from one author takes much longer for us to review than a single, well-tested change, and it's often a sign that the work hasn't been read or tested by a human, or run on a real printer. We would much rather receive one change that you understand and have verified than ten that you haven't.

A good rhythm is to open one pull request, work with us to get it reviewed and merged against `main`, and only then open the next one.

## You Are Responsible for What You Submit

Before you open an issue or a PR, you should:

- **Understand the code.** Read what the AI produced. Be able to explain what each change does and why it's needed, especially anything touching the installer, saved config and overrides, or anything that moves or heats a printer.
- **Verify it works.** Run the tests, and where possible confirm the behaviour on a real printer. Say which printer, probe and mount you tried, and say what you didn't test.
- **Take care with the risky parts.** Flashing MCU firmware, writing printer partitions, factory reset, restoring backups, homing and probe moves, and saved config can brick a printer or lose a user's settings. These need a human who understands the change.
- **Keep secrets out.** Don't paste tokens, `moonraker.secrets` or your overrides repository's GitHub token into an AI tool, and look through a `support.zip` before you share it.
- **Write the PR description yourself.** It should be written by you and accurately describe what the code actually does.
- **Report what really happened.** For a bug report, attach a real `support.zip` and real logs, and say so if you include an AI's analysis of the cause.

You are the author of the contribution. The AI is not.

## AI Agents

This page is for human contributors who are using AI as an assistant. Autonomous AI agents operating directly on this repository follow a separate set of rules. Those rules live in the `AGENTS.md` file.

---

*This policy is adapted from the AFC-Klipper-Add-On AI Usage Policy, which is adapted from the [Actual Budget AI Usage Policy](https://actualbudget.org/docs/contributing/ai-usage-policy/), used here with attribution and modified for Simple AF.*
