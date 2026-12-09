#!/usr/bin/env bash
# description上限の境界値をpre-commit経由で検証する。
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP_DIR="$(mktemp -d)"
FIXTURE_DIR="${TMP_DIR}/skills/test/fixture"
FIXTURE_PATH="${FIXTURE_DIR}/SKILL.md"
trap 'rm -rf "${TMP_DIR}"' EXIT

mkdir -p "${FIXTURE_DIR}"

write_fixture() {
  local bytes="$1"
  local description
  description="$(printf '%*s' "${bytes}" '' | tr ' ' a)"
  printf '%s\n' '---' 'name: fixture' "description: ${description}" '---' \
    > "${FIXTURE_PATH}"
}

write_fixture 161
if SKILL_DESCRIPTION_ROOT="${TMP_DIR}/skills" \
  "${REPO_ROOT}/scripts/git-hooks/pre-commit" >/dev/null 2>&1; then
  echo "エラー: 161 bytesのdescriptionをpre-commitが許可しました" >&2
  exit 1
fi
echo "PASS: pre-commitは161 bytesのdescriptionを拒否"

write_fixture 160
SKILL_DESCRIPTION_ROOT="${TMP_DIR}/skills" \
  "${REPO_ROOT}/scripts/git-hooks/pre-commit" >/dev/null
echo "PASS: pre-commitは160 bytesのdescriptionを許可"
