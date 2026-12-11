#!/usr/bin/env bash
# Re-run the daily data job now, wait for it and for Cloudflare's deploy, then print the live counts (DECISIONS 98).
# Usage (Git Bash, repo root): bash scripts/refresh_live.sh        Takes ~5 min (job) + ~5-10 min (deploy).
cd "$(dirname "$0")/.." || exit 1
export PATH="/c/Program Files/nodejs:/c/Program Files/GitHub CLI:$PATH"
SITE=https://mtg-ev.pages.dev
before=$(curl -s "$SITE/status/" | grep -o 'This is the last run: [^,]*' | head -1)
gh workflow run daily.yml --ref main || exit 1
sleep 8
id=$(gh run list --workflow daily.yml -L 1 --json databaseId -q '.[0].databaseId')
echo "daily run $id started; waiting..."
gh run watch "$id" --exit-status --interval 30 >/dev/null 2>&1 || { echo "daily run FAILED:"; gh run view "$id" --json jobs -q '.jobs[].steps[] | select(.conclusion=="failure") | .name'; exit 1; }
sha=$(git ls-remote origin refs/heads/data | cut -c1-7)
echo "daily run OK; data branch at $sha. Waiting for the live site to rebuild..."
for i in $(seq 1 20); do
  now=$(curl -s "$SITE/status/" | grep -o 'This is the last run: [^,]*' | head -1)
  [ -n "$now" ] && [ "$now" != "$before" ] && break
  sleep 60
done
page=$(curl -s "$SITE/status/")
echo "live: $(echo "$page" | grep -o 'This is the last run: [^,]*' | head -1)"
echo "      $(echo "$page" | grep -o 'not used ([0-9]*)' | head -1) prices not used"
echo "      $(curl -s "$SITE/sitemap.xml" | grep -c '<loc>') sitemap URLs"
[ "$now" = "$before" ] && echo "WARNING: /status/ did not change in 20 min (same day re-run, or the deploy is slow/failed)."
exit 0
