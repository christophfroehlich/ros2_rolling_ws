---
name: ros-controls-ci-triage
description: Triage the auto-created "CI build job <distro>/<stage> failed!" issues opened by github-actions in ros-controls repos - read the failed run logs, comment the root cause excerpt, find the matching existing issue (any ros-controls repo), link it there to keep it from going stale, then close the auto-created issue (or track it on the releases board when only a release/sync fixes it, and check whether pending releases/syncs have landed). Use when the user asks to triage/handle CI failure issues, auto-created issues, or /ros-controls-ci-triage, optionally with an issue URL.
---

# ros-controls CI failure triage

Each auto issue body is `An automated scheduled build failed on <branch>: <run URL>`, label `CI`, author `github-actions[bot]`.

**Outward-facing:** draft all comments/closes first, show them to the user as one plan, and only post after they confirm.

## 0. Check pending releases/syncs on the releases board

Skip this step if the user gave a single issue URL. Otherwise list the open items of the "ros-controls releases" board (https://github.com/orgs/ros-controls/projects/9/views/1):

```bash
gh project item-list 9 --owner ros-controls --limit 500 --format json \
  -q '.items[]|select(.status=="Release" or .status=="Sync")|"\(.status) | \(.release) | \(.content.url) | \(.content.title)"'
```

For each item, work out the distro from the issue (auto issue title `<distro>/<stage>`, or the issue body; for a PR its base branch) and check whether the needed version (`Release` field, `<package> <version>`) is in the binaries yet. A `<distro>: ` prefix in the `Release` field overrides that distro: e.g. a jazzy backport PR with `rolling: ros2_controllers 6.10.0` waits until 6.10.0 is in rolling, to get feedback before backporting. Once that is available, don't close or merge anything; just report that the backport is unblocked. `Release` means the **testing** repo, `Sync` means the **main** repo. The Debian package name is `ros-<distro>-<package with _ replaced by ->`.

| Ubuntu | distros |
|---|---|
| resolute | lyrical, rolling |
| noble | jazzy, kilted |
| jammy | humble |

```bash
# <repo> = ros2-testing (Release) or ros2 (Sync)
curl -fsSL http://packages.ros.org/<repo>/ubuntu/dists/<codename>/main/binary-amd64/Packages \
  | awk -v p=ros-<distro>-<pkg-dashed> '$1=="Package:"{n=$2} $1=="Version:" && n==p {print n, $2}'
# RHEL 9 (rpm listing, e.g. ros-jazzy-controller-manager-4.50.0-1.el9...rpm)
curl -fsSL http://packages.ros.org/<repo>/rhel/9/x86_64/Packages/r/ | grep -o 'ros-<distro>-<pkg-dashed>-[0-9][^"<]*\.rpm' | sort -u
```

A package missing from an index (e.g. not built for RHEL) means "not applicable", not "not released". Put each item in the plan as available or still pending, with the version found. Once it is available, propose (and run only after confirmation): set the board Status to `Done` (option id `98236657`), comment the version found on the issue, and close the auto issue if the last scheduled run of that job is green. Ask the user about closing the other, non-auto issues.

## 1. Collect the open auto issues

If the user gave an issue URL, use only that one. Otherwise:

```bash
gh search issues --owner ros-controls --state open --author app/github-actions \
  'failed!' in:title --limit 100 --json url,title,repository,number,createdAt,body
```

## 2. Find the root cause per issue

Analyze **every** open auto issue, also those that already have comments: earlier root-cause comments may be obsolete. Read the existing comments, then compare them with what the run shows.

Analyze exactly the run linked in the issue body, not the newest scheduled run of that workflow: a later green or differently-failing run would hide flakiness. Newer runs are only context (e.g. "green since <date>" when proposing to close).

Extract the run id from the body URL (`.../actions/runs/<id>`), then:

```bash
gh run view <id> -R ros-controls/<repo> --log-failed > <scratchpad>/<repo>-<n>.log   # session scratchpad dir, not the repo
```

If the log is gone (expired), say so and skip that issue. Search the saved log with grep, don't dump it. Useful patterns: `FAIL`, `Error`, `\*\*\*Timeout`, `Segmentation fault`, `Assertion`, `Aborted`, `process has died`, `Failed   <<<`, `error:`, `CMake Error`, `Could not resolve`, `E: Unable to`.

Pick the **first** real failure, not the follow-up noise (e.g. `test_exit_codes ... FAIL` is usually a consequence of a crash earlier in the same test). Classify it: build error, test failure, crash (segfault/assert/abort), timeout, or infrastructure (apt/network/runner). The failing package may live in another repo than the auto issue (e.g. a demos failure caused by `joint_trajectory_controller` from ros2_controllers, or by an upstream rclpy/rmw package).

Comment draft: the relevant log excerpt in a fenced block, trimmed of timestamps, ~5-30 lines (stack trace top frames, assert message, timeout line). Add one sentence of interpretation only if you are confident; otherwise just the excerpt. Skip the comment only if an existing comment already shows this same failure from this run; if the failure differs from an existing comment, draft a new one.

`--log-failed` returns every failed job of the run, and a single run can cover several auto issues (e.g. `lyrical main` and `lyrical testing` jobs). Use the job name (first tab-separated column) to attribute each failure to the right issue.

## 3. Find the existing issue

Search open issues for a key distinctive string (test name, assert text, crashing function, error message), across the org first, then the repo that owns the failing package:

```bash
gh search issues --owner ros-controls --state open '<key string>' --limit 20 --json url,title,repository,author
```

Exclude other auto issues (author `github-actions[bot]`) from candidates - but if several open auto issues share the same root cause, handle them together. Also try `--state closed` to spot regressions of a fixed issue. If the cause is upstream (ros2/*), search there too: `gh search issues --owner ros2 ...`.

Only treat an issue as a match if the failure signature really matches (same test + same symptom). If unsure, list the candidates to the user instead of picking one.

## 4. Present the plan, then act on confirmation

Show a table per auto issue: auto issue | root cause (one line) | matching issue (or "none found") | planned actions. Then, after the user confirms:

```bash
# root cause excerpt on the auto issue
gh issue comment <n> -R ros-controls/<repo> --body-file <draft>
# activity + backlink on the existing issue keeps it from going stale
gh issue comment <m> -R <owner>/<repo2> --body "Happened again: <auto issue URL>"
gh issue close <n> -R ros-controls/<repo>
```

If the matching issue will only be fixed by a binary release (failure on a `testing` job) or a distro sync (failure on a `main` job), add both the matching issue and the auto issue to org project 9 "ros-controls releases" (skip any already there), and **do not close the auto issue**: while it is open, the next failing scheduled run doesn't open a duplicate. Still post the root-cause comment and the "Happened again" backlink. Set Status to `Release` or `Sync`, and put the package and the version it needs in the `Release` text field (e.g. `mujoco_ros2_control 0.1.4`). Include this in the plan table.

```bash
gh project item-list 9 --owner ros-controls --limit 500 --format json -q '.items[]|select(.status!="Done")|"\(.status) | \(.release) | \(.content.url)"'  # already on the board?
item=$(gh project item-add 9 --owner ros-controls --url <matching issue URL> --format json -q .id)
P=PVT_kwDOAEmpm84A0aKD
gh project item-edit --project-id $P --id $item --field-id PVTSSF_lADOAEmpm84A0aKDzgqC7wY --single-select-option-id f75ad846  # Release; Sync = 47fc9ee4
gh project item-edit --project-id $P --id $item --field-id PVTF_lADOAEmpm84A0aKDzgqC8yE --text "<package> <version>"
```

If no existing issue matches: do not close the auto issue and do not open a new one on your own; report it and ask the user whether to open one (and where) or leave the auto issue open.

## 5. Report

End with: issues handled (links), issues left open and why, logs that had expired.
