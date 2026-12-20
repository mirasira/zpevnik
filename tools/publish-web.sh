#!/bin/sh
# Copy zpevnik.html (as committed in <commit>, default HEAD) into the website
# repo as blog/zpevnik.html, commit just that file there and push it.
#
#   sh tools/publish-web.sh [commit]
#
# Runs automatically from .githooks/pre-push when main is pushed.
# Website checkout: $ZPEVNIK_WEB_REPO, default below.
WEB="${ZPEVNIK_WEB_REPO:-/c/MainFolder/programovani/javascript/project1}"
DEST=blog/zpevnik.html
COMMIT="${1:-HEAD}"

ZP="$(git rev-parse --show-toplevel)" || exit 1
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE  # set when run as a hook; must not leak into the other repo

say() { echo "[web] $*"; }
if [ ! -d "$WEB/.git" ]; then say "website repo not found at $WEB - skipped"; exit 0; fi

cd "$WEB" || exit 0
git() { command git -c core.safecrlf=false "$@"; }
branch="$(git branch --show-current)"
git pull --quiet --rebase --autostash || { say "git pull failed in $WEB - not published"; exit 0; }
git -C "$ZP" show "$COMMIT:zpevnik.html" > "$DEST" || { say "zpevnik.html not in $COMMIT"; exit 0; }
if git diff --quiet -- "$DEST" && git ls-files --error-unmatch "$DEST" >/dev/null 2>&1; then
  say "blog/zpevnik.html already up to date"; exit 0
fi
git add -- "$DEST"
git commit --quiet -m "Update zpěvník ($(git -C "$ZP" rev-parse --short "$COMMIT"))" -- "$DEST" || { say "commit failed"; exit 0; }
git push --quiet origin "$branch" && say "published to $(git remote get-url origin) ($branch)" || say "push failed - run 'git push' in $WEB"
