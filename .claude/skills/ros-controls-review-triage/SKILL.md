---
name: ros-controls-review-triage
description: Build a meeting agenda from the ros-controls project board (org project 13) items whose Status is "needs discussion" - brief summary per item, split into quick decisions vs. longer discussions, plus action items for unanswered @mentions. Use when the user asks for the ros-controls triage, PMC/maintainer meeting agenda, or /ros-controls-review-triage.
---

# ros-controls triage agenda

Read-only: never comment, label, or change the board. Output is a markdown agenda.

## 1. Fetch board items with Status "needs discussion"

Requires the `read:project` scope (`gh auth refresh -s read:project` if missing - tell the user, don't work around it).

```bash
gh project item-list 13 --owner ros-controls --format json --limit 1000 \
  | jq '[.items[] | select((.status // "") | test("discussion"; "i"))
        | {status, type: .content.type, title: .content.title, url: .content.url,
           repo: .content.repository, number: .content.number}]'
```

If the result is empty, run `gh project field-list 13 --owner ros-controls` and show the user the Status options instead of guessing.

Skip `DraftIssue` items' thread fetch (no URL); list them with their title only.

## 2. Fetch each thread

For each item (`OWNER/REPO` = `.repo`, `N` = `.number`), one query covers issues and PRs, including PR review comments where many questions hide:

```bash
gh api graphql -F owner=ros-controls -F name=REPO -F n=N -f query='
query($owner:String!,$name:String!,$n:Int!){repository(owner:$owner,name:$name){issueOrPullRequest(number:$n){
 ... on Issue{title author{login} createdAt updatedAt body
   comments(last:50){nodes{author{login} createdAt body}}}
 ... on PullRequest{title author{login} createdAt updatedAt body isDraft
   comments(last:50){nodes{author{login} createdAt body}}
   reviews(last:30){nodes{author{login} createdAt state body}}
   reviewThreads(last:50){nodes{isResolved path comments(first:20){nodes{author{login} createdAt body}}}}}}}}'
```

Ignore bot comments (`github-actions`, `dependabot`, `mergify`, `codecov`, ...) for summaries and mentions.

## 3. Find outstanding @mentions

Merge all comments, review bodies and review-thread comments by `createdAt`. A mention `@user` is **outstanding** when `user` has not written anything in that issue/PR after the mention (for review threads: not in that thread, and the thread is not resolved). Also count a direct question to the author with no reply from them (e.g. a reviewer asks the PR author something).

## 4. Classify

- **Quick decision**: a clear yes/no or A/B question, small scope, consensus visible in thread, or just needs someone to approve/close.
- **Longer discussion**: API/architecture/behaviour changes, conflicting opinions in the thread, unclear direction, affects several packages or distros.

When unsure, put it under longer discussion.

## 5. Output

```markdown
# ros-controls triage agenda - <YYYY-MM-DD>

## Decision should be quick
- [repo#N: title](url) (issue|PR, author, last activity YYYY-MM-DD)
  <1-2 sentences: what it is and what needs deciding>

## Probably needs longer discussion
- ... same format, plus the open question(s) in one line

## Action items (unanswered mentions between maintainers)
- [ ] @user - asked by @asker on YYYY-MM-DD in [repo#N](comment or item url): <the question, short>
```

Only list action items where both the asker and the mentioned person are maintainers (bmagyar, christophfroehlich, destogl, saikishor, or the PMC team). Sort action items by the first mentioned username (case-insensitive), with group entries like "maintainers" and "PMC" last. Keep each summary to 1-2 sentences. Say "no items" for empty sections. Save the agenda to `tmp/triage-agenda-<YYYY-MM-DD>.md` in the workspace root (copy it into Google Docs via right-click > "Paste from Markdown"; needs Tools > Preferences > "Enable Markdown").
