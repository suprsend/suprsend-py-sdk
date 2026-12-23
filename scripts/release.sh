#!/usr/bin/env bash
# Release helpers used by .github/workflows/release.yml
#
#   scripts/release.sh gh-release <tag>   create (or update) the GitHub release
#   scripts/release.sh bump-pr    <tag>   open a PR updating RELEASED_VERSION
#
# Requires: gh (GH_TOKEN set), git, python3.
set -euo pipefail

usage() { echo "usage: $0 {gh-release|bump-pr} <vX.Y.Z>" >&2; exit 2; }

[ $# -eq 2 ] || usage
cmd=$1
tag=$2

# Never trust the tag: it comes from the ref name.
[[ $tag =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "error: '$tag' is not vX.Y.Z" >&2; exit 1; }

gh_release() {
  local notes=dist/CHANGELOG.md
  local assets=(
    dist/*.tar.gz
    dist/*.whl
    dist/checksums.txt
    dist/checksums.txt.sig
    dist/public_key.pem
  )
  [ -f "$notes" ] || { echo "error: $notes not found" >&2; exit 1; }

  if gh release view "$tag" >/dev/null 2>&1; then
    # re-run: refresh notes and assets instead of failing
    gh release edit "$tag" --notes-file "$notes"
    gh release upload "$tag" "${assets[@]}" --clobber
  else
    gh release create "$tag" "${assets[@]}" --title "$tag" --notes-file "$notes" --verify-tag
  fi
}

bump_pr() {
  # run from the repo checkout; the branch is cut from origin/main
  local branch="release/released-version-${tag}"
  git config user.name "github-actions[bot]"
  git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
  git fetch origin main
  git checkout -b "$branch" origin/main
  python3 scripts/release_notes.py update "$tag"
  git add RELEASED_VERSION
  git commit -m "chore: set RELEASED_VERSION to ${tag} [skip ci]"
  git push origin "$branch"
  gh pr create --base main --head "$branch" \
    --title "chore: set RELEASED_VERSION to ${tag}" \
    --body "Automated update after releasing ${tag}."
}

case $cmd in
  gh-release) gh_release ;;
  bump-pr)    bump_pr ;;
  *)          usage ;;
esac
