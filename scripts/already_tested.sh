#!/bin/sh
# passed=true when this merge holds exactly its pull request's files, and the
# Tests workflow passed on them there. For tests.yml, after a merge into main.
# Needs GH_TOKEN and GITHUB_REPOSITORY; prints one line for $GITHUB_OUTPUT, and
# why on stderr. Anything missing or unclear: passed=false, so the tests run.
pr=$(git rev-parse -q --verify "HEAD^2") || { echo "not a merge: tested" >&2; echo "passed=false"; exit 0; }
if [ "$(git rev-parse "HEAD^{tree}")" != "$(git rev-parse "$pr^{tree}")" ]; then
    echo "the merge changed the files: tested" >&2; echo "passed=false"; exit 0
fi
n=$(gh api "repos/$GITHUB_REPOSITORY/actions/workflows/tests.yml/runs?head_sha=$pr&event=pull_request&status=success&per_page=1" --jq .total_count) || n=0
if [ "${n:-0}" -ge 1 ] 2>/dev/null; then
    echo "$pr passed on its pull request, the same files: not tested again" >&2; echo "passed=true"
else
    echo "$pr hasn't passed on its pull request: tested" >&2; echo "passed=false"
fi
