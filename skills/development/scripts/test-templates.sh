#!/usr/bin/env bash
# bootstrap が consumer に配る selftest
# （skills/development/bootstrap/references/templates/env-provision-selftest.sh）の検証ハーネス。
# make verify と pre-commit から呼ばれる（保守実行ファイル）。
#
# 方針:
#   - プロビジョナのテンプレートは持たない（bootstrap は契約を読んで書き下ろす）。
#     出荷する bash は selftest だけなので、検証するのも selftest だけ
#   - selftest に shellcheck
#   - 偽のプロビジョナに selftest を実行し、通すべきものを通し、落とすべきものを落とすか確かめる
#   - shellcheck / python3 / jq が無い環境では当該ステップを警告 skip し全体は落とさない
#     （CI 無し・pre-commit が唯一の gate・ツール未導入環境で commit をブリックさせない）
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
SELFTEST="$REPO_ROOT/skills/development/bootstrap/references/templates/env-provision-selftest.sh"
STATUS=0
ok()   { echo "  [ok]   $*"; }
skip() { echo "  [skip] $*" >&2; }
bad()  { echo "  [FAIL] $*" >&2; STATUS=1; }

echo "== shellcheck (selftest) =="
if command -v shellcheck >/dev/null 2>&1; then
  if shellcheck -x "$SELFTEST" >/dev/null 2>&1; then
    ok "shellcheck env-provision-selftest.sh"
  else
    bad "shellcheck env-provision-selftest.sh"
    shellcheck -x "$SELFTEST" >&2 || true
  fi
else
  skip "shellcheck 未導入 — 構文検査を skip（shellcheck がある環境では検査される）"
fi

echo "== プロビジョナのテンプレート・見本を置いていない =="
extra=$(find "$REPO_ROOT/skills/development/bootstrap/references/templates" -type f ! -name 'env-provision-selftest.sh' | sed "s|$REPO_ROOT/||")
[[ -z "$extra" ]] && ok "references/templates/ は selftest だけ" || bad "references/templates/ に selftest 以外がある: $extra"

echo "== selftest: 偽のプロビジョナで PASS / FAIL を確かめる =="
if ! command -v python3 >/dev/null 2>&1 || ! command -v jq >/dev/null 2>&1 || ! command -v curl >/dev/null 2>&1; then
  skip "python3 / jq / curl のいずれかが未導入 — selftest の実行を skip"
else
  sb=$(mktemp -d)
  # shellcheck disable=SC2317  # trap から呼ばれる
  cleanup() {
    local p
    for p in "$sb"/state/*/pid; do
      [[ -f "$p" ]] && kill "$(cat "$p")" 2>/dev/null
    done
    rm -rf "$sb"
  }
  trap cleanup EXIT
  cp "$SELFTEST" "$sb/env-provision-selftest"

  # 偽のプロビジョナ。FAKE_MODE で壊し方を切り替える:
  #   ok            正しい（<id> ごとに別の port、止める、何度呼んでも同じ）
  #   hold-stdout   立てたプロセスに stdout を握らせる（provision が返らない）
  #   no-stop       teardown でプロセスを止めない
  #   not-ready     ready:false を返す
  #   wrong-id      渡した値と違う id を返す
  #   same-endpoint どの <id> にも同じ応答先を返す
  #   new-port      呼ぶたびに別の port で立て直す（2 回呼ぶと endpoints が変わる）
  #   no-list       list を持たない
  #   stale-list    teardown した <id> を list に残す
  #   empty-list    list が常に空を返す
  cat >"$sb/env-provision" <<'FAKE'
#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODE="${FAKE_MODE:-ok}"
verb="${1:-}"; id="${2:-}"
key="$id"; [[ "$MODE" == same-endpoint ]] && key=shared
dir="$HERE/state/$key"
free_port() { python3 -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1])'; }
alive() { [[ -f "$dir/pid" ]] && kill -0 "$(cat "$dir/pid")" 2>/dev/null; }
stop() { alive && kill "$(cat "$dir/pid")" 2>/dev/null; rm -rf "$dir"; return 0; }
case "$verb" in
  provision)
    if [[ "$MODE" == not-ready ]]; then
      printf '{"ready":false,"id":"%s","endpoints":{},"diagnostics":[{"check":"impl","status":"fail","detail":"偽: 準備できない","remediation":"なし"}]}\n' "$id"
      exit 0
    fi
    [[ "$MODE" == new-port ]] && stop
    if ! alive; then
      mkdir -p "$dir/www"
      port=$(free_port); echo "$port" >"$dir/port"
      if [[ "$MODE" == hold-stdout ]]; then
        python3 -m http.server "$port" --bind 127.0.0.1 --directory "$dir/www" 2>/dev/null &
      else
        python3 -m http.server "$port" --bind 127.0.0.1 --directory "$dir/www" </dev/null >/dev/null 2>&1 &
      fi
      echo $! >"$dir/pid"
      for _ in $(seq 1 50); do curl -sS -o /dev/null "http://127.0.0.1:$port" 2>/dev/null && break; sleep 0.1; done
    fi
    out_id="$id"; [[ "$MODE" == wrong-id ]] && out_id="other"
    cat <<JSON
{
  "ready": true,
  "id": "$out_id",
  "endpoints": { "app": "http://127.0.0.1:$(cat "$dir/port")" },
  "notes": "参考 http://127.0.0.1:1/unreachable（これは叩かれない）",
  "diagnostics": []
}
JSON
    ;;
  teardown)
    [[ "$MODE" == no-stop ]] && exit 0
    stop
    [[ "$MODE" == stale-list ]] && mkdir -p "$HERE/state/$key"
    exit 0
    ;;
  list)
    [[ "$MODE" == no-list ]] && exit 2
    [[ "$MODE" == empty-list ]] && { echo '{"ids":[]}'; exit 0; }
    if [[ -d "$HERE/state" ]]; then
      find "$HERE/state" -mindepth 1 -maxdepth 1 -type d -exec basename {} \; | jq -R . | jq -cs '{ids: .}'
    else
      echo '{"ids":[]}'
    fi
    ;;
  *) exit 2 ;;
esac
FAKE
  chmod +x "$sb/env-provision" "$sb/env-provision-selftest"

  # run_case <mode> <期待する終了コード> <stderr に含まれるはずの語> <説明>
  run_case() {
    local mode="$1" want="$2" needle="$3" label="$4" rc=0 err p
    err=$(FAKE_MODE="$mode" SELFTEST_TIMEOUT="${5:-20}" SELFTEST_GONE_WAIT=2 bash "$sb/env-provision-selftest" 2>&1 >/dev/null) || rc=$?
    if [[ $rc -eq $want ]] && { [[ -z "$needle" ]] || grep -q -- "$needle" <<<"$err"; }; then
      ok "$label"
    else
      bad "$label: rc=${rc}（期待 ${want}）stderr=${err}"
    fi
    LEFT=$( (find "$sb/state" -name pid 2>/dev/null || true) | wc -l | tr -d ' ')
    # 落とすべき偽物が残したプロセスを片付ける（次のケースに持ち越さない）
    for p in "$sb"/state/*/pid; do
      [[ -f "$p" ]] && kill "$(cat "$p")" 2>/dev/null
    done
    rm -rf "$sb/state"
    return 0
  }

  run_case ok 0 "" "正しいプロビジョナ -> PASS（整形 JSON・notes の URL は叩かない）"
  [[ "$LEFT" -eq 0 ]] && ok "PASS の後に env が残らない" || bad "PASS の後に env が残っている（${LEFT} 件）"
  start=$SECONDS
  run_case hold-stdout 1 "返らない" "出力を握るプロビジョナ -> 制限時間で FAIL" 3
  [[ $((SECONDS - start)) -lt 30 ]] && ok "出力を握られても止まったままにならない（$((SECONDS - start)) 秒）" || bad "出力を握るケースが $((SECONDS - start)) 秒かかった"
  run_case no-stop 1 "応答し続けている" "teardown で止めないプロビジョナ -> FAIL"
  run_case not-ready 1 "ready:false" "準備完了を返さないプロビジョナ -> diagnostics を出して FAIL（exit 2 ではない）"
  run_case wrong-id 1 "id が渡した値" "id が違うプロビジョナ -> FAIL"
  run_case same-endpoint 1 "応答先が重なっている" "2 つの <id> で同じ応答先を返すプロビジョナ -> FAIL"
  run_case new-port 1 "endpoints が変わる" "呼ぶたびに立て直すプロビジョナ -> FAIL"
  run_case no-list 1 "list が非0 exit" "list を持たないプロビジョナ -> FAIL"
  run_case stale-list 1 "list に残っている" "teardown した <id> を list に残すプロビジョナ -> FAIL"
  run_case empty-list 1 "list に無い" "list が常に空のプロビジョナ -> FAIL"
  trap - EXIT
  cleanup
fi

if [[ $STATUS -eq 0 ]]; then
  echo "test-templates: OK"
else
  echo "test-templates: FAIL" >&2
fi
exit $STATUS
