#!/usr/bin/env bash
# Sync contracts/*.md into each consumer skill's references/.
#
# A skill can rely only on its own directory at runtime, so shared reference
# files must physically live inside each skill. This script keeps the duplicates
# in sync from the single source of truth under skills/knowledge/contracts/.
#
# Per-file consumer map (each contract goes only to skills that actually read it):
#   knowledge-contract.md -> ingest, wikify
#
# Usage:
#   skills/knowledge/scripts/sync-contract.sh            # copy source -> each skill
#   skills/knowledge/scripts/sync-contract.sh --check    # exit 1 if any skill drifted
set -euo pipefail

# FAMILY_ROOT = skills/knowledge/ (the script lives in skills/knowledge/scripts/)
FAMILY_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC_DIR="${FAMILY_ROOT}/contracts"

MODE="${1:-copy}"
STATUS=0

sync_one() {
  local fname="$1"
  local skill="$2"
  local src="${SRC_DIR}/${fname}"
  local dst_dir="${FAMILY_ROOT}/${skill}/references"
  local dst="${dst_dir}/${fname}"

  mkdir -p "${dst_dir}"

  if [[ "${MODE}" == "--check" ]]; then
    if ! cmp -s "${src}" "${dst}" 2>/dev/null; then
      echo "drift: skills/knowledge/${skill}/references/${fname}"
      return 1
    fi
  else
    # 注: set -e は `sync_one ... || STATUS=1` の AND-OR 文脈で suppress されるため、
    # cp 失敗を return 1 で明示的に伝播させる必要がある（黙殺すると STATUS が立たない）
    if ! cp "${src}" "${dst}"; then
      echo "ERROR: cp failed: ${src} -> ${dst}" >&2
      return 1
    fi
    echo "synced: skills/knowledge/${skill}/references/${fname}"
  fi
  return 0
}

# knowledge-contract: both consumer skills
for skill in ingest wikify; do
  sync_one knowledge-contract.md "${skill}" || STATUS=1
done

if [[ "${MODE}" == "--check" && ${STATUS} -ne 0 ]]; then
  echo
  echo "Contract drift detected. Run: make sync" >&2
fi

exit ${STATUS}
