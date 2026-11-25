---
name: ros-controls-release-summary
description: Summarize which ros-controls repositories in this workspace need a new release for a ROS distro (default kilted) - look up each repo's source branch and released version in rosdistro, list the commits since that release tag, list open backport PRs to that branch, and recommend release / optional / no release per repo. Read-only. Use when the user asks which ros-controls repos should be released, what changed since the last release on a distro, or /ros-controls-release-summary, optionally with a distro name.
---

# ros-controls release summary

Read-only: fetches and queries only, never tags, bumps or bloom-releases.

Distro = the argument, else `kilted`.

## 1. Find the repos

Use the git repos in this workspace whose `origin` is a `ros-controls` repo (mostly in `src/`):

```bash
cd /workspaces/ros2_rolling_ws
for d in $(find . -maxdepth 4 -name .git -type d -not -path './.git' | xargs -n1 dirname); do
  git -C $d remote get-url origin 2>/dev/null | grep -q ros-controls && echo $d
done
```

## 2. Get the source branch and released version from rosdistro

Do not guess the branch. Some repos build every distro from `master`/`main`, and some build a distro from another distro's branch (for example, kilted's `ros2_control_cmake` builds from `jazzy`).

```bash
S=<scratchpad>; curl -sfL -o $S/$DISTRO.yaml https://raw.githubusercontent.com/ros/rosdistro/master/$DISTRO/distribution.yaml
python3 -I -c "
import yaml,sys
d=yaml.safe_load(open(sys.argv[1]))['repositories']
for n in sys.argv[2:]:
  r=d.get(n)
  if r: print(n, r.get('source',{}).get('version'), r.get('release',{}).get('version','-').split('-')[0])
  else: print(n, 'NOT_IN_DISTRO')
" $S/$DISTRO.yaml <repo names>
```

Leave out repos that are not in the distro (for example ros2_control_demos and website repos), and say that you left them out.

## 3. Commits since the release

```bash
git -C src/<repo> fetch -q --tags origin
git -C src/<repo> log --oneline --no-merges <version>..origin/<branch>
```

Release tags are bare versions (`5.20.0`). If the tag is missing, say so and do not guess.

## 4. Open backport PRs to that branch

Only for repos that have a dedicated distro branch:

```bash
gh pr list -R ros-controls/<repo> --base <branch> --state open --json number,title -q '.[]|"\(.number) \(.title)"'
```

## 5. Report

Write a table with one row per repo that has commits: branch, last release, number of commits, what changed, and a verdict:

- **Release**: any change to package code or behaviour (fixes, features, performance).
- **Optional**: only minor code changes (logging, comments) mixed with CI changes.
- **No release**: only CI, pre-commit, workflow, README or test-message changes, or no commits at all.

Then:
- List the repos with no commits or CI-only commits in one line each.
- List the open backport PRs that should be merged before releasing.
- Point out repos whose branch is `master`/`main`, because releasing them also releases rolling and every other distro that builds from that branch.
- If origin has `remove-*` branches or the distro is near its end of life, say that this may be the last release.
