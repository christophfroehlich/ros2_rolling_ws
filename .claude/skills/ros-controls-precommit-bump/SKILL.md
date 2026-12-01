---
name: ros-controls-precommit-bump
description: Land the monthly "Bump version of pre-commit hooks" PRs that github-actions opens as drafts in every ros-controls repo - approve and run only the pre-commit workflow (skip the expensive build workflows), add the backport-jazzy label, mark ready, approve and squash-merge when pre-commit passes, then do the same pre-commit-only check and merge for the mergify jazzy backport PRs. When pre-commit fails, push a fix and leave the PR for manual review instead of merging. Use when the user asks to handle/merge the pre-commit bump or auto-update PRs, the monthly pre-commit update, or /ros-controls-precommit-bump, optionally with a repo or PR URL.
---

# ros-controls pre-commit bump

These PRs only change `.pre-commit-config.yaml`, so the build workflows add nothing but CI cost. Only the pre-commit workflow decides whether a PR is merged.

This skill approves, pushes, merges and cancels on live repos. Before the first merge, show the user the list of PRs you found and wait for their go-ahead. After that, work through everything without asking again.

Argument: a repo or PR URL limits the run to that repo; with no argument, do every repo.

## 1. Find the PRs

```bash
gh search prs --owner ros-controls --state open --author app/github-actions "Bump version of pre-commit hooks" \
  --json repository,number,isDraft,createdAt -q '.[]|"\(.repository.nameWithOwner) \(.number) draft=\(.isDraft) \(.createdAt)"'
```

The bot opens a new batch on the 1st of each month. Process only the drafts from the current batch. List older or non-draft ones as "skipped, check manually": someone probably left them open on purpose.

## 2. Run only pre-commit on each PR

The PRs are opened with the bot's token, so every workflow run on them waits in `action_required` until a maintainer approves it. Approving a single run starts only that run, so approve only pre-commit. The others stay unapproved and never use CI time.

```bash
R=ros-controls/<repo>; N=<pr>
SHA=$(gh pr view $N -R $R --json headRefOid -q .headRefOid)
.claude/skills/ros-controls-precommit-bump/scripts/only_precommit.sh $R $SHA approve
```

The script approves the `pull_request` run whose workflow name contains `pre-commit` in any case (for example `Rolling - Pre-Commit`, `Pre-Commit - Rolling` or `Pre-commit` in ros2_control_ci), or is exactly `Format` (gz_ros2_control). It cancels any other run that was somehow started, and prints `PRECOMMIT <run id>` as its last line. `PRECOMMIT none` means the repo has no such workflow. `APPROVE-FAILED` means the approval was refused. In both cases, skip the repo and report it. Don't approve the other runs to work around it.

## 3. Add the backport label (gz_ros2_control: the backport command)

Mergify (`.github/mergify.yml`) opens a backport PR for each `backport-<distro>` label when the PR is merged. Pre-commit bumps go to jazzy only. Don't backport them to humble anymore, even though the label and mergify rule still exist. Add `backport-jazzy` only if the repo has a `jazzy` branch:

```bash
gh api repos/$R/branches/jazzy >/dev/null 2>&1 && gh pr edit $N -R $R --add-label backport-jazzy
```

If the label doesn't exist in the repo, report it rather than create it.

**gz_ros2_control** has no backport labels and no `mergify.yml`. Instead, comment the Mergify command on the PR. Mergify runs the backport once the PR is merged, opening one PR for each of jazzy, kilted and lyrical:

```bash
gh pr comment $N -R ros-controls/gz_ros2_control --body "@mergifyio backport jazzy kilted lyrical"
```

In step 5, handle all three backport PRs (`mergify/bp/{jazzy,kilted,lyrical}/pr-$N`) the same way.

## 4. Wait for pre-commit, then merge

Do steps 2–3 for every PR first, then wait, so all runs go in parallel:

```bash
gh run watch <precommit_run_id> -R $R --exit-status >/dev/null && echo OK || echo FAIL
```

If it passed:

```bash
gh pr ready $N -R $R
gh pr review $N -R $R --approve
gh pr merge $N -R $R --squash --admin
```

Use `--admin` because the branches need 2 approvals and the bot PR has only yours. Squash is the only merge method allowed.

If it failed, fix it as described in [Fixing a failed pre-commit](#fixing-a-failed-pre-commit) and don't merge. The jazzy backport is then created when a reviewer merges the PR later.

## 5. Backport PRs

Mergify opens `mergify/bp/jazzy/pr-<N>` within about a minute of the merge. Poll for it for up to 5 minutes:

```bash
gh pr list -R $R --state open --head mergify/bp/jazzy/pr-$N --json number,headRefOid -q '.[]'
```

These PRs come from the mergify app, so their workflows start right away. Cancel everything except pre-commit:

```bash
.claude/skills/ros-controls-precommit-bump/scripts/only_precommit.sh $R <bp_head_sha> cancel
```

Some build runs may already be `skipped` without any help; that's fine. Watch the printed pre-commit run. If it passes, merge with `gh pr merge <bp> -R $R --squash --admin`. If it fails, fix it as described below and don't merge.

Mergify doesn't always flag a conflicting backport: it can open a non-draft PR that GitHub reports as `MERGEABLE`, with `<<<<<<<` markers committed in `.pre-commit-config.yaml`. This happens when the target branch pins a different `rev` for a hook. Pre-commit then fails with `InvalidConfigError ... could not find expected ':'`.

## Fixing a failed pre-commit

Look at the failure first (`gh run view <id> -R $R --log-failed`). Usually a newer hook either rewrites files (a formatter) or reports new findings.

Check out the PR branch in a fresh clone in the scratchpad, and run the hooks there:

```bash
W=<scratchpad>/<repo>-pr$N; rm -rf $W
gh repo clone $R $W -- -q --depth 50 --branch <pr head branch>
cd $W && pre-commit run --all-files; pre-commit run --all-files
```

- **Conflict markers** in `.pre-commit-config.yaml`: resolve them by keeping the bumped `rev` from the PR, then run the hooks.
- **Files rewritten by hooks**: the second run should pass. Keep those changes.
- **Findings the hooks can't fix** (for example flake8, cppcheck or codespell): make the smallest fix by hand. If the right fix isn't obvious, or it would change behaviour, don't push anything; report the failure instead.

Commit with a single-line message (for example `Apply pre-commit fixes` or `Resolve backport conflict`), then push:

```bash
git commit -am "<message>" && git push origin HEAD
```

Your push starts every workflow on the new commit, so trim them again with `only_precommit.sh $R <new sha> cancel` and watch pre-commit to confirm that the fix works. Then mark the PR ready for review (`gh pr ready`), but don't approve or merge it: the user wants someone to look at the fix before it goes in. Delete the clone afterwards.

## 6. Report

Write one table row per repo with: the main PR, its pre-commit result, its status, the jazzy backport PR, and that backport's status. Status is one of: merged; fixed and waiting for review (link the fix commit); or failed and not fixed. Below the table, list everything that needs the user: PRs waiting for review with what was fixed, failures you couldn't fix, approve calls that failed, and skipped PRs.
