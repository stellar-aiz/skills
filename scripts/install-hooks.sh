#!/usr/bin/env bash
# Install repository git hooks as symlinks under .git/hooks.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HOOKS_SRC="${REPO_ROOT}/scripts/git-hooks"
HOOKS_DST="${REPO_ROOT}/.git/hooks"

if [[ ! -d "${HOOKS_DST}" ]]; then
  echo "Error: ${HOOKS_DST} not found (is this a git repo?)" >&2
  exit 1
fi

for hook in "${HOOKS_SRC}"/*; do
  name="$(basename "${hook}")"
  ln -sf "${hook}" "${HOOKS_DST}/${name}"
  echo "installed: .git/hooks/${name} -> ${hook}"
done
