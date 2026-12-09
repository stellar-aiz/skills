#!/usr/bin/env bash
# Sync contracts/*.md into each consumer skill's references/.
#
# A skill can rely only on its own directory at runtime, so shared reference
# files must physically live inside each skill. This script keeps the duplicates
# in sync from the single source of truth under skills/development/contracts/.
#
# Per-file consumer map (each contract goes only to skills that actually read it):
#   env-contract.md                -> tackle, uat, tidy, bootstrap, sweep
#   interaction-contract.md        -> issue, grill, tackle, uat, tidy, bootstrap, dispatch, yolo,
#                                     triage, fleet, sweep
#   fleet-manifest-contract.md     -> triage, fleet, sweep, tidy
#   codex-lane.md                  -> tackle, dispatch
#   codex-plan.schema.json         -> tackle, dispatch
#   codex-completion.schema.json   -> tackle, dispatch
#   schemas/{provisioner-interface,provision-response,list-response}.schema.json
#                                  -> tackle, uat, tidy, bootstrap, sweep（env-contract のリンク先）
#
# schema は runtime で `codex exec --output-schema <path>` に実ファイルとして
# 渡すため、md と同じく各 skill の references/ へ物理コピーする。
#
# 出力フォーマットは sync しない: 各駅の出力仕様は references/ の自駅 template
# （issue-body.{ja,en}.md / grill-augment.{ja,en}.md / pr-body.{ja,en}.md /
# uat-comment.{ja,en}.md / triage-report.{ja,en}.md / fleet-report.{ja,en}.md /
# dispatch-report.{ja,en}.md / fleet-worker-prompt.md）が自己完結で持つ。triage/fleet/
# dispatch のレポートは Artifact（HTML）として publish し、PR カード部品の正本は fleet-report
# が持つ（dispatch は参照）。出力言語は consumer の project_common_language で解決する
# （既定 ja）。駅間の整合は contracts/rail.md（保守契約）と development-contract-check が見る。
#
# Usage:
#   skills/development/scripts/sync-contract.sh            # copy source -> each skill
#   skills/development/scripts/sync-contract.sh --check    # exit 1 if any skill drifted
set -euo pipefail

# FAMILY_ROOT = skills/development/ (the script lives in skills/development/scripts/)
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

  mkdir -p "$(dirname "${dst}")"

  if [[ "${MODE}" == "--check" ]]; then
    if ! cmp -s "${src}" "${dst}" 2>/dev/null; then
      echo "drift: skills/development/${skill}/references/${fname}"
      return 1
    fi
  else
    # 注: set -e は `sync_one ... || STATUS=1` の AND-OR 文脈で suppress されるため、
    # cp 失敗を return 1 で明示的に伝播させる必要がある（黙殺すると STATUS が立たない）
    if ! cp "${src}" "${dst}"; then
      echo "ERROR: cp failed: ${src} -> ${dst}" >&2
      return 1
    fi
    echo "synced: skills/development/${skill}/references/${fname}"
  fi
  return 0
}

# env-contract: skills that run against a provisioner, plus /tidy (which calls teardown)
for skill in tackle uat tidy bootstrap sweep; do
  sync_one env-contract.md "${skill}" || STATUS=1
done

# env-contract が相対リンクする schemas/ も同じ駅へ（配布先でリンクを解決させる。
# 実ファイルとして配る）
for skill in tackle uat tidy bootstrap sweep; do
  for schema in provisioner-interface provision-response list-response; do
    sync_one "schemas/${schema}.schema.json" "${skill}" || STATUS=1
  done
done

# interaction-contract: all skills that surface BLOCKED / approval gates (excludes /support)
for skill in issue grill tackle uat tidy bootstrap dispatch yolo triage fleet sweep; do
  sync_one interaction-contract.md "${skill}" || STATUS=1
done

# fleet-manifest-contract: batch lifecycle stations, plus /tidy (closed manifest GC)
for skill in triage fleet sweep tidy; do
  sync_one fleet-manifest-contract.md "${skill}" || STATUS=1
done

# codex-lane: stations that accept --codex (labor delegated to `codex exec`)
for skill in tackle dispatch; do
  sync_one codex-lane.md "${skill}"                 || STATUS=1
  sync_one codex-plan.schema.json "${skill}"        || STATUS=1
  sync_one codex-completion.schema.json "${skill}"  || STATUS=1
done

# template 存在 gate: 各駅の出力仕様（自己完結）が欠けていないか。
# 各 template は自己完結なので内容は問わない（runtime で rail を参照しない）。
# 意味的整合（rail と食い違っていないか）は local skill development-contract-check に委ねる。
check_template_exists() {
  local rel="$1"
  if [[ ! -s "${FAMILY_ROOT}/${rel}" ]]; then
    echo "template-missing: skills/development/${rel} が無い、または空"
    return 1
  fi
  return 0
}

# 配線 gate: 各駅の SKILL.md が自駅 template を参照しているか。
# 参照が無い template は runtime で誰にも読まれない「孤児」になる。
check_skill_references_template() {
  local skill="$1"
  local template="$2"
  if ! grep -q "${template}" "${FAMILY_ROOT}/${skill}/SKILL.md"; then
    echo "template-orphaned: skills/development/${skill}/SKILL.md が references/${template} を参照していない"
    return 1
  fi
  return 0
}

if [[ "${MODE}" == "--check" ]]; then
  check_template_exists issue/references/issue-body.ja.md          || STATUS=1
  check_template_exists grill/references/grill-augment.ja.md       || STATUS=1
  check_template_exists tackle/references/pr-body.ja.md            || STATUS=1
  check_template_exists uat/references/uat-comment.ja.md           || STATUS=1
  check_template_exists dispatch/references/dispatch-report.ja.md  || STATUS=1
  check_template_exists triage/references/triage-report.ja.md      || STATUS=1
  check_template_exists fleet/references/fleet-report.ja.md        || STATUS=1
  check_template_exists fleet/references/fleet-worker-prompt.md    || STATUS=1

  # en variant（Artifact を出す駅すべて。triage/fleet/dispatch レポートも artifact 化で
  # project_common_language 追従になったため ja 固定の根拠は失効した）
  check_template_exists issue/references/issue-body.en.md          || STATUS=1
  check_template_exists grill/references/grill-augment.en.md       || STATUS=1
  check_template_exists tackle/references/pr-body.en.md            || STATUS=1
  check_template_exists uat/references/uat-comment.en.md           || STATUS=1
  check_template_exists triage/references/triage-report.en.md      || STATUS=1
  check_template_exists dispatch/references/dispatch-report.en.md  || STATUS=1
  check_template_exists fleet/references/fleet-report.en.md        || STATUS=1

  check_skill_references_template issue    issue-body.ja.md        || STATUS=1
  check_skill_references_template grill    grill-augment.ja.md     || STATUS=1
  check_skill_references_template tackle   pr-body.ja.md           || STATUS=1
  check_skill_references_template uat      uat-comment.ja.md       || STATUS=1
  check_skill_references_template dispatch dispatch-report.ja.md   || STATUS=1
  check_skill_references_template triage   triage-report.ja.md     || STATUS=1
  check_skill_references_template fleet    fleet-report.ja.md      || STATUS=1
  check_skill_references_template fleet    fleet-worker-prompt.md  || STATUS=1

  check_skill_references_template issue    issue-body.en.md        || STATUS=1
  check_skill_references_template grill    grill-augment.en.md     || STATUS=1
  check_skill_references_template tackle   pr-body.en.md           || STATUS=1
  check_skill_references_template uat      uat-comment.en.md       || STATUS=1
  check_skill_references_template triage   triage-report.en.md     || STATUS=1
  check_skill_references_template dispatch dispatch-report.en.md   || STATUS=1
  check_skill_references_template fleet    fleet-report.en.md      || STATUS=1
fi

if [[ "${MODE}" == "--check" && ${STATUS} -ne 0 ]]; then
  echo
  echo "Contract drift detected. Run: make sync" >&2
fi

exit ${STATUS}
