#!/bin/bash
# Publishes a state's fetch and build logs, a listing of what was downloaded and a few sample files to logs/us-<code>, so a failed build can be read without signing in to GitHub.
#   tools/publish_log.sh CODE SRC     (needs GITHUB_TOKEN and GITHUB_REPOSITORY)
set -uo pipefail
code="$1"; src="$2"
dir="$(mktemp -d)"
tail -n 400 fetch.log > "$dir/fetch.log" 2>/dev/null || true
tail -n 400 build.log > "$dir/build.log" 2>/dev/null || true
{ du -sh "$src"; find "$src" -type f | wc -l; ls -la "$src" | head -80; } > "$dir/listing.txt" 2>&1
mkdir -p "$dir/samples"
find "$src" -type f -size -600k 2>/dev/null | sort | head -3 | while read -r f; do cp "$f" "$dir/samples/"; done
cd "$dir"
git init -q -b "logs/$code"
git config user.name "law-corpus build"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add -A
git commit -q -m "Log of $(date -u +%Y-%m-%dT%H:%MZ)"
git push -q --force "https://x-access-token:${GITHUB_TOKEN}@github.com/${GITHUB_REPOSITORY}.git" "HEAD:refs/heads/logs/$code"
