"""Self-check for the status rules: python3 test_review_status.py"""
from review_status import READY, SECOND, classify, needs_copilot, pr_changes, unaddressed_change_requests


def boom(_):
    raise AssertionError("must not compare diffs here")


assert needs_copilot("MERGEABLE", False, None, "h", boom)  # never reviewed by Copilot
assert not needs_copilot("CONFLICTING", False, None, "h", boom)
assert not needs_copilot("UNKNOWN", False, None, "h", boom)  # GitHub hasn't computed it yet: don't guess
assert not needs_copilot("MERGEABLE", True, None, "h", boom)  # already requested, still pending
assert not needs_copilot("MERGEABLE", False, "h", "h", boom)  # reviewed the head commit
assert not needs_copilot("MERGEABLE", False, "old", "h", lambda oid: True)  # only master merged in since
assert needs_copilot("MERGEABLE", False, "old", "h", lambda oid: False)  # real changes since

reviews = [("a", "CHANGES_REQUESTED", "2026-10-02T00:00:00Z"), ("b", "APPROVED", "2026-10-01T00:00:00Z")]
assert unaddressed_change_requests(reviews, [("2026-10-01T00:00:00Z", 1)]) == ["a"]  # nothing pushed since
assert unaddressed_change_requests(reviews, [("2026-10-03T00:00:00Z", 1)]) == []  # author pushed a fix
assert unaddressed_change_requests(reviews, [("2026-10-01T00:00:00Z", 1), ("2026-10-03T00:00:00Z", 2)]) == ["a"]  # merge only
assert unaddressed_change_requests(reviews, []) == ["a"]

# master merged next to the PR's change: context and hunk header move, the PR's own +/- lines don't
before = [{"filename": "a.rst", "status": "modified", "patch": "@@ -1,3 +1,4 @@\n ctx\n+new\n old"}]
after = [{"filename": "a.rst", "status": "modified", "patch": "@@ -5,4 +5,5 @@\n ctx\n other\n+new\n old"}]
assert pr_changes(before) == pr_changes(after)
assert pr_changes(before) != pr_changes([{**before[0], "patch": "@@ -1 +1 @@\n+changed"}])
assert pr_changes(before) != pr_changes([{**before[0], "patch": None}])  # truncated patch is never "same"

assert classify(READY, False, []) == (None, False)
assert classify(READY, False, ["a"]) == (SECOND, False)
assert classify(READY, True, ["a"]) == (SECOND, True)  # maintainer author: one other approval is enough
assert classify(SECOND, False, []) == (READY, False)
assert classify(SECOND, True, []) == (READY, False)
assert classify(SECOND, False, ["a"]) == (None, False)
assert classify(SECOND, False, ["a", "b"]) == (None, True)
assert classify(SECOND, True, ["a"]) == (None, True)
assert classify("WIP", True, ["a", "b"]) == (None, False)

from review_status import copilot_summary  # noqa: E402

body = """<!-- ccr-overview-v2 -->
### 🟡 Changes recommended
Limiter discards limits.
<details open>
<summary><strong>2 open issues</strong></summary>
- <picture><source srcset="x.svg"><img src="x.png" alt="High severity" width="62"></picture> [Fix it](https://x/pull/1#discussion_r1) · New
</details>"""
assert copilot_summary(body) == "🟡 Changes recommended\nLimiter discards limits.\n2 open issues\n- [High] Fix it", copilot_summary(body)
print("ok")
