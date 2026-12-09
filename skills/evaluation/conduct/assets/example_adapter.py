"""架空のechoと完全一致の接続例。本番評価器ではない。"""
import json
import sys

request = json.loads(sys.stdin.buffer.read().decode("utf-8"))
if request["kind"] == "generate":
    result = {"output": request["input"]["text"], "evidence": {}}
else:
    matches = request["run"]["output"] == request["case"]["reference"]["expected_output"]
    result = {"decision": "pass" if matches else "fail", "value": int(matches),
              "reason": "架空例の完全一致判定", "evidence": {"observed": request["run"]["output"]}}
sys.stdout.buffer.write(json.dumps(result, ensure_ascii=False).encode("utf-8"))
