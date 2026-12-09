"""評価ランナー検証用のローカルfixture。実LLMは呼ばない。"""
import json
from pathlib import Path
import sys
import time

request = json.loads(sys.stdin.buffer.read().decode("utf-8"))
mode = sys.argv[1]
if len(sys.argv) > 2:
    with Path(sys.argv[2]).open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(request, ensure_ascii=False) + "\n")
if mode == "timeout":
    time.sleep(3)
if mode == "error" or mode == "retry" and request["attempt"] == 1:
    raise SystemExit(7)
if mode == "malformed":
    print('{"bad":true}')
    raise SystemExit(0)
if request["kind"] == "generate":
    assert "reference" not in request and "case" not in request and "metric" not in request
    result = {"output": request["input"]["text"], "evidence": {"context": []}}
else:
    reference = request["case"]["reference"] or {}  # 正解不要の指標はreference=null。
    matches = request["run"]["output"] == reference.get("expected_output", request["case"]["input"]["text"])
    result = {"decision": "not_applicable" if mode == "na" else "pass" if matches else "fail",
              "value": int(matches), "reason": "fixtureの完全一致/適用外", "evidence": {"test": True}}
sys.stdout.buffer.write(json.dumps(result, ensure_ascii=False).encode("utf-8"))
