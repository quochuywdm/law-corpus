#!/bin/bash
# Uploads a law set's fetch and build logs and a listing of what was downloaded to the "logs" release as <code>.log.txt, so a failed build can be read without signing in to GitHub.
#   tools/publish_log.sh CODE SRC     (needs GH_TOKEN and GITHUB_REPOSITORY)
set -uo pipefail
code="$1"; src="$2"
file="$(mktemp -d)/$code.log.txt"
{
  echo "== $code, $(date -u +%Y-%m-%dT%H:%MZ), commit ${GITHUB_SHA:-?}"
  echo "== fetch (last 300 lines)"; tail -n 300 fetch.log 2>/dev/null
  echo "== build (last 300 lines)"; tail -n 300 build.log 2>/dev/null
  echo "== downloaded"; du -sh "$src" 2>/dev/null; find "$src" -type f 2>/dev/null | wc -l; ls -la "$src" 2>/dev/null | head -60
} > "$file"
# The release is public and GitHub masks secrets only in its own log view, so any secret value is taken out of the file here.
python3 - "$file" <<'PY'
import os, sys, urllib.parse
from pathlib import Path
path = Path(sys.argv[1])
data = path.read_bytes()
for value in (os.environ.get("NY_API_KEY", "").strip(),):
    if value:
        for form in {value, urllib.parse.quote(value)}:
            data = data.replace(form.encode(), b"***")
path.write_bytes(data)
PY
gh release upload logs "$file" --clobber --repo "$GITHUB_REPOSITORY"
