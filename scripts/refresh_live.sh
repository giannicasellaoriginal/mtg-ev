#!/usr/bin/env bash
# Re-run the daily data job now, wait for it and for Cloudflare's deploy, then print the live counts (DECISIONS 98).
# Usage (Git Bash, repo root): bash scripts/refresh_live.sh        Takes ~5 min (job) + ~5-10 min (deploy).
cd "$(dirname "$0")/.." || exit 1
export PATH="/c/Program Files/nodejs:/c/Program Files/GitHub CLI:$PATH"
SITE=https://mtg-ev.pages.dev
# A run already going would push its data to main first and make ours fail: wait for it (at most 20 min).
for i in $(seq 1 40); do
  [ "$(gh run list --workflow daily.yml -L 5 --json status -q '[.[] | select(.status != "completed")] | length')" = 0 ] && break
  [ "$i" = 40 ] && { echo "another daily run is still going (or GitHub is unreachable); try later"; exit 1; }
  [ "$i" = 1 ] && echo "another daily run is going; waiting for it..."
  sleep 30
done
gh workflow run daily.yml --ref main || exit 1
sleep 8
id=$(gh run list --workflow daily.yml -L 1 --json databaseId -q '.[0].databaseId')
echo "daily run $id started; waiting..."
gh run watch "$id" --exit-status --interval 30 >/dev/null 2>&1 || { echo "daily run FAILED:"; gh run view "$id" --json jobs -q '.jobs[].steps[] | select(.conclusion=="failure") | .name'; exit 1; }
sha=$(git ls-remote origin refs/heads/data | cut -c1-7)
git fetch -q origin main
main=$(git rev-parse origin/main)
echo "daily run OK; data branch at $sha; main at ${main:0:7}. Waiting for Cloudflare's deploy of that commit..."
cf=""
for i in $(seq 1 30); do
  cf=$(gh api "repos/{owner}/{repo}/commits/$main/check-runs" -q '.check_runs[] | select(.name=="Cloudflare Pages") | "\(.status) \(.conclusion)"' 2>/dev/null)
  case "$cf" in "completed "*) break;; esac
  sleep 30
done
echo "Cloudflare: ${cf:-no check found}"
page=$(curl -s "$SITE/status/")
echo "live: $(echo "$page" | grep -o 'This is the last run: [^,]*' | head -1)"
echo "      $(echo "$page" | grep -o 'not used ([0-9]*)' | head -1) prices not used"
echo "      $(curl -s "$SITE/sitemap.xml" | grep -c '<loc>') sitemap URLs"
[ "$cf" = "completed success" ] || echo "WARNING: Cloudflare deploy not confirmed (${cf:-no check}); the live site may be stale."
exit 0
