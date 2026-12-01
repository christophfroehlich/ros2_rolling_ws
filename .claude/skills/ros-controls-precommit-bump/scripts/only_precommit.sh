#!/usr/bin/env bash
# Keep only the pre-commit workflow on a PR head commit.
# Usage: only_precommit.sh <owner/repo> <sha> approve|cancel
#   approve: approve the waiting "*pre-commit*" run (any case) (bot-opened PRs, runs wait in action_required)
#   cancel:  leave the pre-commit run running, cancel every other queued/in-progress pull_request run
# Prints the pre-commit run id as the last line: "PRECOMMIT <id>" (or "PRECOMMIT none").
set -uo pipefail
R=$1 SHA=$2 MODE=$3
pc=none
while IFS=$'\t' read -r id ev st wf; do
  # only pull_request runs; pull_request_target runs (Reviewer lottery) are cheap and not ours to cancel
  [ "$ev" = pull_request ] || continue
  # case-insensitive: "Rolling - Pre-Commit", "Pre-commit" (ros2_control_ci); gz_ros2_control names it "Format"
  if [[ "${wf,,}" == *pre-commit* || "$wf" == Format ]]; then
    pc=$id
    if [ "$MODE" = approve ] && [ "$st" = completed/action_required ]; then
      gh api -X POST "repos/$R/actions/runs/$id/approve" >/dev/null && echo "approved $id $wf" || { echo "APPROVE-FAILED $id $wf"; exit 1; }
    fi
  elif [[ "$st" != completed/* ]]; then
    gh run cancel "$id" -R "$R" >/dev/null 2>&1 && echo "cancelled $id $wf" || echo "cancel-failed $id $wf"
  fi
done < <(gh run list -R "$R" --commit "$SHA" --limit 100 \
  --json databaseId,workflowName,status,conclusion,event \
  -q '.[]|"\(.databaseId)\t\(.event)\t\(.status)/\(.conclusion)\t\(.workflowName)"')
echo "PRECOMMIT $pc"
