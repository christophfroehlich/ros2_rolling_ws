# CLAUDE.md

This file describes the expected development workflow and coding standards for this project. Follow these rules for every bug fix and feature addition.

---

## 1. Test-Driven Development

Always write or fix a test **before** implementing a bug fix or feature.

- **Bug fix**: Write a failing test that reproduces the bug first. Then implement the fix and confirm the test passes.
- **New feature**: Write a test that describes the expected behaviour of the feature first. Then implement the feature to make the test pass.
- Tests must be committed alongside the code change — never ship a fix or feature without a corresponding test.
- Workflow

    Write a failing test (or update an existing test to cover the bug/feature)
    ALWAYS Run the tests and confirm the new test fails for the right reason or reproducing the bug
    Implement the fix or feature
    Run the tests and confirm everything passes

---

## 2. Documentation

Every change that adds or modifies a public API must include documentation.

- **New API (functions, classes, methods, endpoints, CLI flags)**: Add a docstring or doc comment explaining what it does, its parameters, return values, and any raised exceptions or error conditions.
- **Modified API**: Update the existing docstring to reflect the new behaviour.
- **Non-obvious logic**: Add inline comments for code that is not self-evident. Prefer explaining *why* over *what*.

Avoid documentation that simply restates the code. Comments should add context that isn't already clear from the code itself.

---

## 3. Keep the README Up to Date

Any behaviour change visible to a user or integrator must be reflected in the README.

- **New feature**: Add a description and, where helpful, a usage example.
- **Changed behaviour**: Update any existing description or example that no longer reflects how the project works.
- **Removed functionality**: Remove or strike through the relevant section and note the change.

The README is the source of truth for how the project behaves. It should never lag behind the actual code.

## 4. Only explore if you are certain of the issue

Any exploration of why things are happening, make sure that you are certain of it atleast 85% before exploring and then provide why it is being explored. Donot hallucinate.

When unsure, stop and notify the user instead of exploring and spending tokens.

## 5. Donot hallucinate

If you are unsure of something, convey earlier before exploring the idea

## 6. Commit Instructions

- Always commit the changes into multiple meaninful minor commits rather than a single commit with huge number of changes.
- If there is a pre-commit configuration in the repo, make sure it passes before you commit the changes.
- Make sure you always commit with single line commit message description.

## 7. Copilot Review Comments

When asked to handle (or check) Copilot review comments on a PR, do the whole loop without asking for confirmation: verify each comment against the code, write failing tests, fix, run tests and pre-commit, and commit locally. Push back in the review thread on comments that are wrong.

- Only ask before pushing.
- After the push, reply to each review thread (naming the fix commit and covering test) and re-request the Copilot review.

## 8. After Opening a PR

After opening a PR in a ros-controls repo, request a Copilot review (`gh pr edit <PR> --add-reviewer "@copilot"`) without asking.

- Copilot never submits an `APPROVED` review, only `COMMENTED`. Treat it as approved when its review has no comments that require a change. Otherwise handle the comments as described in section 7.
- Once Copilot approved and all CI checks pass, add the PR to the org project board "Review triage" (`gh project item-add 13 --owner ros-controls --url <PR URL>`) and set its Status to "Needs 2nd review".
- If CI fails, triage the failure first (known flakes from memory are non-blocking) and report to the user instead of moving the PR on the board.
