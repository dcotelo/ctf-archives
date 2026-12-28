#!/usr/bin/env bash
# Checks every non-merge commit in a range against the rules in CONTRIBUTING.md.
#   .github/scripts/check-commits.sh origin/main HEAD
set -euo pipefail
base="$1" head="$2" bad=0
ai='claude|anthropic|copilot|chatgpt|openai|codex|gemini|cursor|devin'
fail() { echo "FAIL ${sha:0:8}: $1"; bad=1; }

commits="$(git rev-list --no-merges "$base..$head")"
for sha in $commits; do
  subject="$(git log -1 --format=%s "$sha")"
  body="$(git log -1 --format=%B "$sha")"
  email="$(git log -1 --format=%ae "$sha")"
  if ! grep -qE '^(feat|fix|docs|test|chore|ci|refactor|build|perf|style|revert)(\([^)]+\))?!?: .+' <<<"$subject"; then
    fail "subject is not a Conventional Commit: $subject"
  fi
  signoffs="$(grep -E '^Signed-off-by: .+ <.+>$' <<<"$body" || true)"
  if ! grep -qiF "<$email>" <<<"$signoffs"; then
    fail "no Signed-off-by line for the commit's author; use git commit -s"
  fi
  if grep -qiE "^co-authored-by:.*($ai)|generated (with|by) .*($ai)" <<<"$body"; then
    fail "AI attribution in the message"
  fi
done
if [ "$bad" -eq 0 ]; then echo "all commits follow the rules"; fi
exit "$bad"
