---
name: ros-controls-review-status
description: Sync the review columns of the ros-controls project board (org project 13) with the actual PR approvals - move "Ready for review" PRs with one maintainer approval to "Needs 2nd review", move "Needs 2nd review" PRs without any maintainer approval back to "Ready for review", and list the "Needs 2nd review" PRs that are ready to merge (2 maintainer approvals, or 1 if the author is a maintainer). Use when the user asks to go through / update / clean up the ready-for-review or needs-2nd-review columns, which PRs have enough reviews or can be merged, or /ros-controls-review-status.
---

# ros-controls review status

Moves board items and restores dismissed approvals without asking (the user wants this automatic), then reports. Never merges PRs, comments only through the re-approval below.

## Rules

- **Maintainer** = `write`, `maintain` or `admin` permission on the PR's repo (checked via the collaborators permission API). Org membership alone does not count: some org members only have read access.
- **Approval** = a maintainer other than the PR author whose *latest* opinionated review is `APPROVED`. Comment-only reviews and non-maintainer approvals don't count.
- **Dismissed approval** = the gh user's own latest review is an approval that got dismissed (usually "dismiss stale approvals" firing on a merge from master). If the PR's own changes are identical to when it was approved (same files, same added/removed lines; shifted context and hunk headers ignored), the script re-approves with a short note and counts it. Any real change in between leaves it dismissed.
- **Ready to merge** = 2 approvals, or 1 if the author is a maintainer. A maintainer's open "changes requested" does not block the listing but is flagged with ⚠.

| Column | Maintainer approvals | Action |
|---|---|---|
| Ready for review | ≥ 1 | move to Needs 2nd review |
| Needs 2nd review | 0 | move back to Ready for review |
| Needs 2nd review | enough | list as ready to merge, don't move |

**Needs your review** (read-only list, both columns): PRs the gh user didn't author and hasn't reviewed at all (not even a comment), minus those where a maintainer's latest review requests changes that are **unaddressed** = no non-merge commit since that review. A change request followed by fix commits stays in the list (still flagged ⚠), because it waits for re-review.

**Copilot review** (for the needs-your-review PRs): requested with `gh pr edit --add-reviewer @copilot` when the PR is `MERGEABLE` (conflicting or not yet computed: skip), no Copilot request is pending, and Copilot's latest review is not of the current changes. "Current" uses the same diff comparison as the dismissed approval, so a master merge alone doesn't trigger a new request.

Issues, draft issues and closed/merged PRs in these columns are listed under "Skipped" and left alone.

## Run

Needs the `project` scope on the gh token. If `gh` says the scope is missing, ask the user to run `! gh auth refresh -s project` and stop, don't work around it.

```bash
python3 .claude/skills/ros-controls-review-status/scripts/review_status.py            # moves items
python3 .claude/skills/ros-controls-review-status/scripts/review_status.py --dry-run  # only reports
```

Use `--dry-run` when the user only asks which PRs are ready, or says not to touch the board.

If Copilot reviews were requested, wait for them in the background (Bash `run_in_background`, you get notified when it exits) and report them when they arrive. It polls every minute for up to 30 min:

```bash
python3 .claude/skills/ros-controls-review-status/scripts/review_status.py --wait-copilot URL [URL...]
```

## Report

Relay the script's sections to the user as-is (re-approved, moved to Needs 2nd review, moved back to Ready for review, ready to merge, needs your review, skipped) with the PR links. Say "none" for empty sections and don't list the unchanged items one by one.

For "Needs your review", add a 1-2 sentence summary per PR of what it changes and why, from its description (`gh pr view N -R OWNER/REPO --json body`). Put "Needs 2nd review" items first, because one more approval can make them mergeable. Say that CI failures were not checked for being flaky or unrelated.

When the Copilot reviews arrive, give per PR the number of inline comments and one line on what Copilot flagged (read the inline comments with `gh api repos/OWNER/REPO/pulls/N/comments` if the review body doesn't say).
