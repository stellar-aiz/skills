#!/usr/bin/env bash
# check-skill-portability.rb が「検出はする・拒否はしない（常に exit 0）」を
# 保つことを fixture で検証する。散文中の Issue 番号は検出し、インライン
# コード span / fenced code block 内の数字列は検出しないことを確認する。
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP_DIR="$(mktemp -d)"
FIXTURE_DIR="${TMP_DIR}/skills/test/fixture/references"
trap 'rm -rf "${TMP_DIR}"' EXIT

mkdir -p "${FIXTURE_DIR}"

run_scanner() {
  local status
  set +e
  OUTPUT="$(SKILL_PORTABILITY_ROOT="${TMP_DIR}/skills" \
    "${REPO_ROOT}/scripts/check-skill-portability.rb")"
  status=$?
  set -e
  if [ "${status}" -ne 0 ]; then
    echo "エラー: check-skill-portability.rb が非 0 exit した（$1）" >&2
    echo "${OUTPUT}" >&2
    exit 1
  fi
}

# ケース1: 散文中の Issue 番号（実害の型）と、インラインコード span の
# 数字列（色コード・書式サンプル。誤検知の型）を同じ行に混在させる。
# → 散文中の #4242 だけが検出される。
cat > "${FIXTURE_DIR}/prose.md" <<'EOF'
# fixture

ログイン後の遷移先が変わり、既存のブックマークが壊れた（#4242）。
色の例: `#000` / インラインコードの例: `#123`
EOF

run_scanner "prose fixture"
if ! grep -q '#4242' <<<"${OUTPUT}"; then
  echo "エラー: 散文中の Issue 番号 #4242 が検出されなかった" >&2
  echo "${OUTPUT}" >&2
  exit 1
fi
if grep -qE '#(000|123)\b' <<<"${OUTPUT}"; then
  echo "エラー: インラインコード span 内の #000 / #123 が誤検知された" >&2
  echo "${OUTPUT}" >&2
  exit 1
fi
echo "PASS: 散文中の Issue 番号は検出し、インラインコード span は誤検知しない"

# ケース2: fenced code block 内の Issue 番号（検出しない）と、fence 内の
# 非公開ホスト URL（検出する。URL は fence の中も見る非対称）。
rm -f "${FIXTURE_DIR}/prose.md"
cat > "${FIXTURE_DIR}/fenced.md" <<'EOF'
# fixture

```markdown
- 過去の実例: #4242
- 参照: https://internal.example-corp.local/wiki
```
EOF

run_scanner "fenced fixture"
if grep -q '#4242' <<<"${OUTPUT}"; then
  echo "エラー: fence 内の Issue 番号 #4242 が誤検知された" >&2
  echo "${OUTPUT}" >&2
  exit 1
fi
if ! grep -q 'internal.example-corp.local' <<<"${OUTPUT}"; then
  echo "エラー: fence 内の非公開ホスト URL が検出されなかった" >&2
  echo "${OUTPUT}" >&2
  exit 1
fi
echo "PASS: fence内のIssue番号は誤検知せず、fence内URLは検出する"

# ケース3: 許可ホストのみ・数字列なし → 警告 0 件
rm -f "${FIXTURE_DIR}/fenced.md"
cat > "${FIXTURE_DIR}/clean.md" <<'EOF'
# fixture

- ローカル確認: http://localhost:3000/health
- 公開 doc: https://github.com/example/example
EOF

run_scanner "clean fixture"
if ! grep -q '警告 0 件' <<<"${OUTPUT}"; then
  echo "エラー: 許可ホストのみの fixture が誤検知された" >&2
  echo "${OUTPUT}" >&2
  exit 1
fi
echo "PASS: 許可ホストのみでは誤検知しない"
