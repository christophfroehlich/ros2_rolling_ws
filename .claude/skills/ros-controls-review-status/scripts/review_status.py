#!/usr/bin/env python3
"""Sync review status of PRs on the ros-controls project board (org project 13).

Ready for review  + >=1 maintainer approval   -> move to Needs 2nd review
Needs 2nd review  +   0 maintainer approvals  -> move back to Ready for review
Needs 2nd review  + enough approvals          -> list as ready to merge (no move)
"Enough" = 2 maintainer approvals, or 1 if the author is a maintainer.
Maintainer = write/maintain/admin permission on the PR's repo.
Also lists PRs in both columns the gh user has not reviewed at all, unless a maintainer's change request
is still unaddressed (no non-merge commit since that review).
Before applying the rules, the gh user's approvals that were dismissed while the PR's own diff stayed the
same (e.g. by merging master) are re-approved and counted.

For those, Copilot review is requested when the PR is mergeable and Copilot hasn't reviewed its current changes.

Usage: review_status.py [--dry-run]              (needs gh with the `project` scope)
       review_status.py --wait-copilot URL...    (poll until Copilot reviewed each PR's head, then print it)
"""
import json
import re
import subprocess
import sys
import time

OWNER, PROJECT = "ros-controls", "13"
READY, SECOND = "Ready for review", "Needs 2nd review"


def gh(*args):
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout


_perm = {}


def is_maintainer(repo, user):
    if (repo, user) not in _perm:
        try:
            p = gh("api", f"repos/{repo}/collaborators/{user}/permission", "--jq", ".permission").strip()
        except subprocess.CalledProcessError:  # 404 for non-collaborators / deleted users
            p = "none"
        _perm[(repo, user)] = p in ("admin", "maintain", "write")
    return _perm[(repo, user)]


def classify(status, author_is_maintainer, approvers):
    """Return (new_status or None, ready_to_merge) for one PR.

    approvers: maintainers other than the author whose latest review is APPROVED.
    """
    n = len(approvers)
    needed = 1 if author_is_maintainer else 2
    if status == READY:
        return (SECOND if n >= 1 else None), n >= needed
    if status == SECOND:
        return (READY if n == 0 else None), n >= needed
    return None, False


def unaddressed_change_requests(reviews, commits):
    """Maintainers whose latest review requests changes and who got no new commit since.

    reviews: [(login, state, submittedAt)], commits: [(committedDate, parent_count)], ISO-8601 UTC strings.
    Merge commits (e.g. master merged in) don't address anything, so only single-parent commits count.
    """
    last_fix = max((d for d, parents in commits if parents == 1), default="")
    return [u for u, s, t in reviews if s == "CHANGES_REQUESTED" and last_fix <= t]


def fetch_pr(url, me):
    _, _, _, owner, repo, _, num = url.split("/")[:7]
    q = """query($o:String!,$r:String!,$n:Int!,$me:String!){repository(owner:$o,name:$r){pullRequest(number:$n){
      title state isDraft author{login} number baseRefName headRefOid
      additions deletions changedFiles mergeable updatedAt
      latestOpinionatedReviews(first:50){nodes{author{login} state submittedAt}}
      allReviews: reviews(last:50){nodes{author{login} commit{oid}}}
      reviewRequests(first:20){nodes{requestedReviewer{... on Bot{login} ... on User{login}}}}
      commits(last:100){nodes{commit{committedDate parents{totalCount} statusCheckRollup{state}}}}
      reviews(last:20, author:$me){nodes{state}}
      timelineItems(last:50, itemTypes:[REVIEW_DISMISSED_EVENT]){nodes{... on ReviewDismissedEvent{
        previousReviewState review{author{login} commit{oid}}}}}}}}"""
    data = json.loads(gh("api", "graphql", "-f", f"query={q}", "-f", f"o={owner}", "-f", f"r={repo}",
                         "-F", f"n={num}", "-f", f"me={me}"))
    return f"{owner}/{repo}", data["data"]["repository"]["pullRequest"]


def pr_changes(files):
    """Normalize compare-API files to what the PR itself changes.

    Only added/removed lines count: hunk headers and context lines shift when master changes nearby.
    A missing patch (binary/too large) stays None, so it never compares equal to a real change by accident.
    """
    return sorted((f["filename"], f["status"], None if f.get("patch") is None else
                   "\n".join(l for l in f["patch"].splitlines() if l[:1] in "+-")) for f in files)


def approval_only_dismissed_by_merge(repo, pr, me):
    """True if `me`'s latest review is an approval that got dismissed while the PR's own diff stayed the same
    (typically a merge of master with "dismiss stale approvals" enabled)."""
    mine = [r["state"] for r in pr["reviews"]["nodes"] if r["state"] in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED")]
    if not mine or mine[-1] != "DISMISSED":
        return False
    ev = [e for e in pr["timelineItems"]["nodes"]
          if e.get("review") and e["review"]["author"] and e["review"]["author"]["login"] == me]
    if not ev or ev[-1]["previousReviewState"] != "APPROVED":
        return False

    return same_changes(repo, pr, ev[-1]["review"]["commit"]["oid"])


def same_changes(repo, pr, oid):
    """True if the PR's own changes at commit `oid` equal those at its head (merges from the base ignored)."""
    def changes(ref):  # three-dot compare = the PR's changes relative to its merge base with the base branch
        return pr_changes(json.loads(gh("api", f"repos/{repo}/compare/{pr['baseRefName']}...{ref}", "--jq", ".files")))
    return changes(oid) == changes(pr["headRefOid"])


def is_copilot(login):
    return "copilot" in (login or "").lower()


def needs_copilot(mergeable, pending, reviewed_oid, head_oid, unchanged_since):
    """Whether to request a Copilot review.

    reviewed_oid: commit of Copilot's latest review (None if never). unchanged_since(oid) is only called when
    needed, as it costs two API calls. UNKNOWN mergeability counts as not mergeable: GitHub computes it lazily.
    """
    if mergeable != "MERGEABLE" or pending:
        return False
    if reviewed_oid is None:
        return True
    return reviewed_oid != head_oid and not unchanged_since(reviewed_oid)


def copilot_summary(body, max_lines=25):
    """Plain-text version of a Copilot review body: verdict, overview and open issues with severity.

    The body is HTML-heavy (severity badges as <picture>, discussion links), unreadable in a terminal as-is.
    """
    s = re.sub(r'<picture>.*?alt="(\w+) severity".*?</picture>', r"[\1]", body, flags=re.S)
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)  # markdown links -> text
    s = re.sub(r"<[^>]+>", "", s).replace(" · New", "")  # remaining tags and HTML comments
    lines = [l.strip().lstrip("#").strip() for l in s.splitlines()]
    return "\n".join([l for l in lines if l][:max_lines])


def wait_copilot(urls, timeout=1800, interval=60):
    """Poll until Copilot reviewed each PR's head commit, print each review as it arrives."""
    q = """query($o:String!,$r:String!,$n:Int!){repository(owner:$o,name:$r){pullRequest(number:$n){headRefOid
      reviews(last:50){nodes{author{login} commit{oid} body comments{totalCount}}}
      reviewRequests(first:20){nodes{requestedReviewer{... on Bot{login} ... on User{login}}}}}}}"""
    todo, end = list(urls), time.time() + timeout
    while todo and time.time() < end:
        for url in list(todo):
            _, _, _, o, r, _, n = url.split("/")[:7]
            pr = json.loads(gh("api", "graphql", "-f", f"query={q}", "-f", f"o={o}", "-f", f"r={r}", "-F", f"n={n}"))[
                "data"]["repository"]["pullRequest"]
            done = [x for x in pr["reviews"]["nodes"] if x["author"] and is_copilot(x["author"]["login"])
                    and x["commit"] and x["commit"]["oid"] == pr["headRefOid"]]
            pending = any(is_copilot((x["requestedReviewer"] or {}).get("login")) for x in pr["reviewRequests"]["nodes"])
            if done:
                print(f"## {url}\n{done[-1]['comments']['totalCount']} inline comments\n"
                      f"{copilot_summary(done[-1]['body'])}\n", flush=True)
                todo.remove(url)
            elif not pending:
                print(f"## {url}\nCopilot request is gone without a review of the head commit (new push?)\n", flush=True)
                todo.remove(url)
        if todo:
            time.sleep(interval)
    for url in todo:
        print(f"## {url}\nno Copilot review after {timeout // 60} min\n")


def main():
    if sys.argv[1:2] == ["--wait-copilot"]:
        return wait_copilot(sys.argv[2:])
    dry = "--dry-run" in sys.argv
    me = gh("api", "user", "--jq", ".login").strip()
    project_id = json.loads(gh("project", "view", PROJECT, "--owner", OWNER, "--format", "json"))["id"]
    field = next(f for f in json.loads(gh("project", "field-list", PROJECT, "--owner", OWNER, "--format", "json"))["fields"]
                 if f["name"] == "Status")
    option = {o["name"]: o["id"] for o in field["options"]}
    items = json.loads(gh("project", "item-list", PROJECT, "--owner", OWNER, "--limit", "2000", "--format", "json"))["items"]

    moved, merge, skipped, kept = {READY: [], SECOND: []}, [], [], {READY: 0, SECOND: 0}
    reapproved, todo, copilot = [], [], []
    for it in items:
        status = it.get("status")
        if status not in (READY, SECOND):
            continue
        c = it.get("content", {})
        if c.get("type") != "PullRequest":
            skipped.append(f"- {status}: {c.get('url') or c.get('title')} ({c.get('type')}, not a PR)")
            continue
        repo, pr = fetch_pr(c["url"], me)
        author = pr["author"]["login"] if pr["author"] else "ghost"
        line = f"[{repo.split('/')[1]}#{pr['number']}]({c['url']}) {pr['title']} (@{author})"
        if pr["state"] != "OPEN":
            skipped.append(f"- {status}: {line} is {pr['state']}, not touched")
            continue
        reviews = [(r["author"]["login"], r["state"], r["submittedAt"]) for r in pr["latestOpinionatedReviews"]["nodes"]
                   if r["author"] and r["author"]["login"] != author and is_maintainer(repo, r["author"]["login"])]
        if me != author and is_maintainer(repo, me) and approval_only_dismissed_by_merge(repo, pr, me):
            if not dry:
                gh("pr", "review", str(pr["number"]), "-R", repo, "--approve", "--body",
                   "Re-approving: my approval was only dismissed by a merge from the base branch, "
                   "the PR's own changes are unchanged.")
            reviews.append((me, "APPROVED", ""))  # latestOpinionatedReviews skips dismissed reviews
            reapproved.append("- " + line)
        approvers = [u for u, s, _ in reviews if s == "APPROVED"]
        blockers = [u for u, s, _ in reviews if s == "CHANGES_REQUESTED"]
        new, ready = classify(status, is_maintainer(repo, author), approvers)
        detail = line + (f", approved by {', '.join('@' + u for u in approvers)}" if approvers else "") \
            + (f", ⚠ changes requested by {', '.join('@' + u for u in blockers)}" if blockers else "") \
            + (", draft" if pr["isDraft"] else "")
        if new:
            if not dry:
                gh("project", "item-edit", "--project-id", project_id, "--id", it["id"],
                   "--field-id", field["id"], "--single-select-option-id", option[new])
            moved[new].append("- " + detail)
        else:
            kept[status] += 1
        if ready:
            merge.append("- " + detail)
        commits = [n["commit"] for n in pr["commits"]["nodes"]]
        if me != author and not pr["reviews"]["nodes"] and not unaddressed_change_requests(
                reviews, [(c["committedDate"], c["parents"]["totalCount"]) for c in commits]):
            ci = (commits[-1]["statusCheckRollup"] or {}).get("state", "none") if commits else "none"
            todo.append(f"- {new or status}: {detail}, +{pr['additions']}/-{pr['deletions']} in {pr['changedFiles']} files, "
                        f"CI {ci.lower()}" + (", merge conflicts" if pr["mergeable"] == "CONFLICTING" else "")
                        + f", updated {pr['updatedAt'][:10]}")
            reviewed = [x["commit"]["oid"] for x in pr["allReviews"]["nodes"]
                        if x["author"] and is_copilot(x["author"]["login"]) and x["commit"]]
            pending = any(is_copilot((x["requestedReviewer"] or {}).get("login")) for x in pr["reviewRequests"]["nodes"])
            if needs_copilot(pr["mergeable"], pending, reviewed[-1] if reviewed else None, pr["headRefOid"],
                             lambda oid: same_changes(repo, pr, oid)):
                if not dry:
                    gh("pr", "edit", str(pr["number"]), "-R", repo, "--add-reviewer", "@copilot")
                copilot.append(f"- {c['url']}")

    verb = "Would move" if dry else "Moved"
    for title, rows in ((f"{'Would re-approve' if dry else 'Re-approved'} (approval dismissed only by a merge)", reapproved),
                        (f"{verb} to {SECOND}", moved[SECOND]), (f"{verb} back to {READY}", moved[READY]),
                        ("Ready to merge (enough maintainer approvals)", merge),
                        (f"Needs your review (@{me} has not reviewed, no unaddressed change requests)", todo),
                        (f"{'Would request' if dry else 'Requested'} Copilot review (needs-your-review PRs, mergeable, "
                         "current changes not reviewed by Copilot)", copilot),
                        ("Skipped", skipped)):
        print(f"## {title}\n" + ("\n".join(rows) if rows else "none") + "\n")
    print(f"Unchanged: {kept[READY]} in {READY}, {kept[SECOND]} in {SECOND}")


if __name__ == "__main__":
    main()
