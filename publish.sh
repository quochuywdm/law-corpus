#!/bin/bash
# Publishes a built folder as the only commit of a data branch, force-pushed, so the repository does not grow with every weekly build.
#   publish.sh BRANCH DIR      (needs GITHUB_TOKEN and GITHUB_REPOSITORY, as GitHub Actions sets them)
set -euo pipefail
branch="$1"
dir="$2"
cd "$dir"
rm -rf .git
git init -q -b "$branch"
git config user.name "law-corpus build"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add -A
git commit -q -m "Build of $(date -u +%Y-%m-%d) from $(jq -r .source manifest.json 2>/dev/null || echo source)"
git push -q --force "https://x-access-token:${GITHUB_TOKEN}@github.com/${GITHUB_REPOSITORY}.git" "HEAD:refs/heads/${branch}"
echo "published ${branch}: $(jq -r '.sections' manifest.json) sections"
