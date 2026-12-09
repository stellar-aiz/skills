#!/usr/bin/env bash
# env_provisioner の self-test（env-contract「結果として守ること」を実行して確かめる）
# 生成元: /bootstrap (development/bootstrap)。bootstrap が consumer の scripts/env-provision-selftest
# にそのままコピーする。同じ dir の env-provision を叩く。jq と curl が必要。
# 終了コード: 0=PASS / 1=FAIL。どの経路で抜けても、立てた env は teardown する。
#
# 確かめること:
#   1. provision が制限時間内に返る（返った時点で出力を握ったプロセスを残さない）
#   2. 出力の形（id が渡した値と同じ / ready が真偽値 / endpoints がオブジェクト）
#   3. endpoints が応答する（4xx も可。5xx と接続不能は未応答）
#   4. provision を 2 回呼んでも同じ endpoints を返す
#   5. 別の <id> の env と応答先が重ならず、片方を teardown してももう片方は応答する
#   6. teardown の後、その <id> の endpoints は応答しない
#   7. list が、立てた <id> を含み、teardown した <id> を含まない
#
# 制限時間（秒）は SELFTEST_TIMEOUT で変える（既定 300。初回の image build などに合わせる）。
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROV="$HERE/env-provision"
LIMIT="${SELFTEST_TIMEOUT:-300}"
GONE_WAIT="${SELFTEST_GONE_WAIT:-10}" # teardown の後、応答しなくなるまで待つ秒数
ID_A="selftest-$$-a"
ID_B="selftest-$$-b"
WORK=$(mktemp -d)
STARTED=()

cleanup() {
  local rc=$? id
  trap - EXIT
  for id in ${STARTED[@]+"${STARTED[@]}"}; do
    run_limited "$WORK/cleanup" teardown "$id" || echo "SELFTEST WARN: teardown $id が成功しなかった（env が残った可能性）" >&2
  done
  rm -rf "$WORK"
  exit "$rc"
}
trap cleanup EXIT

fail() { echo "SELFTEST FAIL: $*" >&2; exit 1; }

# run_limited <prefix> <verb> <id> : プロビジョナを制限時間つきで呼ぶ。
# stdout は <prefix>.out に入り、プロビジョナの終了コードを返す。時間切れは 124 を返す。
# 呼び出し側が `out=$(provision ...)` と書いたのと同じ条件にするため、stdout は名前付きパイプで
# 受ける。プロビジョナが終了しても、立てたプロセスが出力を握っている間は読み手が終わらない。
run_limited() {
  local prefix="$1" i prov reader rc=0
  shift
  rm -f "$prefix.out" "$prefix.fifo"
  mkfifo "$prefix.fifo"
  cat "$prefix.fifo" >"$prefix.out" &
  reader=$!
  "$PROV" "$@" </dev/null >"$prefix.fifo" &
  prov=$!
  for ((i = 0; i < LIMIT * 5; i++)); do
    if ! kill -0 "$prov" 2>/dev/null && ! kill -0 "$reader" 2>/dev/null; then
      wait "$prov" || rc=$?
      return "$rc"
    fi
    sleep 0.2
  done
  # 時間切れ: 走ったままのプロビジョナと読み手を止める（この後の teardown と競合させない）
  kill "$prov" "$reader" 2>/dev/null || true
  wait "$prov" "$reader" 2>/dev/null || true
  return 124
}

# responds <url> : HTTP の応答が返れば 0（1xx〜4xx）。5xx と接続不能は 1（env-contract §3.1）
responds() {
  local code
  code=$(curl -sS -o /dev/null --max-time 10 -w '%{http_code}' "$1" 2>/dev/null) || return 1
  [[ "$code" =~ ^[1-4][0-9][0-9]$ ]]
}

# gone <url> : 応答しなくなるまで少し待つ（止まるまでの数秒を許す）。応答し続ければ 1
gone() {
  local i
  for ((i = 0; i < GONE_WAIT; i++)); do
    responds "$1" || return 0
    sleep 1
  done
  responds "$1" || return 0
  return 1
}

# provision_checked <id> <prefix> : provision を呼び、形と応答を確かめる。endpoints の URL を <prefix>.urls に出す
provision_checked() {
  local id="$1" prefix="$2" rc=0 out u
  STARTED+=("$id")
  run_limited "$prefix" provision "$id" || rc=$?
  [[ $rc -eq 124 ]] && fail "provision $id が ${LIMIT} 秒で返らない。provision 自体が終わっていないか、立てたプロセスが provision の出力（stdout）を握ったままの可能性がある"
  [[ $rc -eq 0 ]] || fail "provision $id が非0 exit（${rc}）"
  out=$(cat "$prefix.out")
  printf '%s' "$out" | jq -e . >/dev/null 2>&1 || fail "provision $id の出力が JSON でない: $out"
  printf '%s' "$out" | jq -e '(.ready | type) == "boolean"' >/dev/null || fail "ready が真偽値でない: $out"
  if ! printf '%s' "$out" | jq -e '.ready == true' >/dev/null; then
    echo "SELFTEST FAIL: provision $id が ready:false を返した。diagnostics:" >&2
    printf '%s' "$out" | jq '.diagnostics // []' >&2
    exit 1
  fi
  printf '%s' "$out" | jq -e --arg id "$id" '.id == $id' >/dev/null || fail "id が渡した値（${id}）と違う: $(printf '%s' "$out" | jq -c '.id')"
  printf '%s' "$out" | jq -e '(.endpoints | type) == "object" and (.endpoints | length) > 0' >/dev/null \
    || fail "ready:true だが endpoints が空、またはオブジェクトでない"
  # 叩くのは endpoints の値だけ（notes / accounts 等の URL は対象外）
  printf '%s' "$out" | jq -r '.endpoints | .[]' | sort >"$prefix.urls"
  while IFS= read -r u; do
    responds "$u" || fail "ready:true だが endpoint が応答しない: $u"
  done <"$prefix.urls"
}

# teardown_checked <id> <prefix> : teardown を呼び、その env の endpoints が応答しなくなったことを確かめる
teardown_checked() {
  local id="$1" prefix="$2" rc=0 u
  run_limited "$prefix.td" teardown "$id" || rc=$?
  [[ $rc -eq 124 ]] && fail "teardown $id が ${LIMIT} 秒で返らない"
  [[ $rc -eq 0 ]] || fail "teardown $id が非0 exit（${rc}）"
  while IFS= read -r u; do
    gone "$u" || fail "teardown $id の後も endpoint が応答し続けている: ${u}。立てたプロセスやコンテナが止まっていない可能性がある"
  done <"$prefix.urls"
}

# list_checked <prefix> : list を呼び、形を確かめる。<id> を 1 行ずつ <prefix>.ids に出す
list_checked() {
  local prefix="$1" rc=0 out
  run_limited "$prefix" list || rc=$?
  [[ $rc -eq 124 ]] && fail "list が ${LIMIT} 秒で返らない"
  [[ $rc -eq 0 ]] || fail "list が非0 exit（${rc}）。list は必須の verb（env-contract §2）。残っている env の <id> を {\"ids\":[...]} で返す"
  out=$(cat "$prefix.out")
  printf '%s' "$out" | jq -e '(.ids | type) == "array" and all(.ids[]; type == "string")' >/dev/null 2>&1 \
    || fail "list の出力が {\"ids\":[文字列...]} の形でない: $out"
  printf '%s' "$out" | jq -r '.ids[]' >"$prefix.ids"
}

# listed <prefix> <id> : <prefix>.ids に <id> があれば 0
listed() { grep -qxF -- "$2" "$1.ids"; }

command -v jq >/dev/null 2>&1 || fail "jq が必要（macOS は標準、他は package manager で導入）"
command -v curl >/dev/null 2>&1 || fail "curl が必要"
[[ -x "$PROV" ]] || fail "$PROV が無い、または実行できない"

# 1〜3: 立てて、形と応答を確かめる
provision_checked "$ID_A" "$WORK/a1"

# 4: もう一度呼んでも同じ env を返す
provision_checked "$ID_A" "$WORK/a2"
cmp -s "$WORK/a1.urls" "$WORK/a2.urls" || fail "provision を 2 回呼ぶと endpoints が変わる（1 回目: $(tr '\n' ' ' <"$WORK/a1.urls") / 2 回目: $(tr '\n' ' ' <"$WORK/a2.urls")）"

# 5: 別の <id> と互いに壊さない
provision_checked "$ID_B" "$WORK/b1"
shared=$(comm -12 "$WORK/a1.urls" "$WORK/b1.urls")
[[ -z "$shared" ]] || fail "別の <id> の env と応答先が重なっている: ${shared}。port や名前に <id> を含めていない可能性がある"
list_checked "$WORK/l1"
listed "$WORK/l1" "$ID_A" || fail "provision した $ID_A が list に無い"
listed "$WORK/l1" "$ID_B" || fail "provision した $ID_B が list に無い"
teardown_checked "$ID_B" "$WORK/b1"
while IFS= read -r u; do
  responds "$u" || fail "$ID_B を teardown したら $ID_A の endpoint も応答しなくなった: $u"
done <"$WORK/a1.urls"

list_checked "$WORK/l2"
listed "$WORK/l2" "$ID_A" || fail "$ID_B を teardown したら $ID_A も list から消えた"
listed "$WORK/l2" "$ID_B" && fail "teardown した $ID_B が list に残っている"

# 6: 片付けた後は応答しない
teardown_checked "$ID_A" "$WORK/a1"
STARTED=()

# 7: 片付けた後は list に出ない
list_checked "$WORK/l3"
listed "$WORK/l3" "$ID_A" && fail "teardown した $ID_A が list に残っている"
echo "SELFTEST PASS: 時間内に返る + 出力の形 + 応答 + 2 回呼んで同じ + 別 <id> と独立 + teardown 後に応答しない + list が一致"
