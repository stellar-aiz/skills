#!/usr/bin/env python3
"""実行可能な試験で、構成ごとの回答を集めて採点し、実験の記録を残す。Python標準ライブラリのみ。"""
import argparse
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import sys

import evals


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(value, required, optional=()):
    require(isinstance(value, dict), "objectが必要")
    require(set(required) <= value.keys(), f"必須キー不足: {required}")
    require(value.keys() <= set(required) | set(optional), "未知のキー")


def text(value):
    require(isinstance(value, str) and bool(value.strip()), "空でない文字列が必要")


def number(value, minimum=0, integer=False):
    require(type(value) in ((int,) if integer else (int, float)) and
            math.isfinite(value) and value >= minimum, "数値の型または範囲が不正")


def read(path):
    return evals.load_json(path.read_text(encoding="utf-8-sig"))


def lines(path):
    if not path.exists():
        return []
    return [evals.load_json(line) for line in path.read_text(encoding="utf-8-sig").splitlines()
            if line.strip()]


def write(path, value):
    path.write_bytes(encoded(value) + b"\n")


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command_files(command, root):
    # 実行ファイルと第1引数のスクリプトのみ。出力先を入力hashへ混ぜない。
    # キーはsymlinkを辿らない。報告側は保存済みのrootと引数だけからキーを組み立て直す。
    return {os.path.normpath(str(root / arg)): fingerprint(root / arg)
            for arg in (command or [])[:2] if (root / arg).is_file()}


def validate_command(command):
    require(isinstance(command, list) and bool(command), "commandは空でないargv配列")
    for arg in command:
        text(arg)
    require(Path(command[0]).suffix.lower() not in (".bat", ".cmd"),
            "shellを介するbat/cmdは不可。実行ファイルを指定する")


def prepare(exam, config, rescore=False, base=None):
    """configは設定ファイルのパスか生バイト。相対パスと作業ディレクトリの基準はbase（既定は設定の親）。"""
    raw = evals.read_exam(exam)
    spec, all_cases = evals.parse_exam(raw)
    raw[evals.CONFIG] = config if isinstance(config, bytes) else config.read_bytes()
    root = Path(base if base is not None else config.parent).resolve()
    check = evals.validate(spec, all_cases)
    status = spec.get("status") if isinstance(spec, dict) else None
    require(evals.runnable(check, status), "評価仕様が実行可能でない: " + str(
        check.errors + (check.blocking if status != "ready" else check.pending)))
    cases = [c for c in all_cases if c["split"] != "calibration"]
    require(bool(cases), "通常評価用ケースがない")
    config = evals.load_json(raw[evals.CONFIG].decode("utf-8-sig"))
    fields(config, ("format_version", "experiment_id", "trials", "variants", "evaluators", "limits"))
    require(type(config["format_version"]) is int and config["format_version"] == evals.FORMAT_VERSION,
            f"実行形式は整数{evals.FORMAT_VERSION}")
    text(config["experiment_id"])
    number(config["trials"], 1, True)
    limits = config["limits"]
    fields(limits, ("timeout_seconds", "max_attempts", "max_calls", "max_estimated_cost"))
    number(limits["timeout_seconds"], 0.001)
    for key in ("max_attempts", "max_calls"):
        number(limits[key], 1, True)
    number(limits["max_estimated_cost"])
    metrics = {m["metric_id"]: m for m in spec["metrics"]}
    files, imports = {}, {}
    variants = config["variants"]
    require(isinstance(variants, list) and bool(variants), "構成が必要")
    ids = set()
    for variant in variants:
        fields(variant, ("variant_id", "configuration", "command", "import_file", "cost_per_call"))
        vid = variant["variant_id"]
        text(vid)
        require(vid not in ids, "variant_idが重複")
        ids.add(vid)
        settings = variant["configuration"]
        require(isinstance(settings, dict), "configurationはobject")
        for key in ("code_version", "prompt_version", "model", "corpus_version", "endpoint"):
            require(key in settings, f"configurationに{key}が必要（不明ならnull）")
            if settings[key] is not None:
                text(settings[key])
        require(isinstance(settings.get("parameters"), dict), "parametersはobject")
        require((variant["command"] is None) != (variant["import_file"] is None),
                "commandとimport_fileの一方だけ必要")
        if variant["command"] is not None:
            validate_command(variant["command"])
            if not rescore:
                files.update(command_files(variant["command"], root))
        else:
            text(variant["import_file"])
            if rescore:
                continue
            source = root / variant["import_file"]
            files[str(source.resolve())] = fingerprint(source)
            records = {}
            for row in lines(source):
                fields(row, ("case_id", "trial_id", "status", "output", "evidence"))
                text(row["case_id"])
                number(row["trial_id"], 1, True)
                key = (row["case_id"], row["trial_id"])
                require(key not in records, "取込みキーが重複")
                require(row["status"] in ("completed", "error"), "取込みstatusが不正")
                require(isinstance(row["evidence"], dict), "evidenceはobject")
                require(row["status"] != "error" or row["output"] is None, "errorのoutputはnull")
                records[key] = row
            expected = {(c["case_id"], t) for c in cases for t in range(1, config["trials"] + 1)}
            require(records.keys() == expected, "取込みのcase/trialに欠損または余剰")
            require(variant["cost_per_call"] == 0, "取込み単価は0")
            imports[vid] = records
    evaluators = config["evaluators"]
    require(isinstance(evaluators, list), "evaluatorsは配列")
    seen = set()
    for evaluator in evaluators:
        fields(evaluator, ("metric_id", "grader", "version", "command", "cost_per_call"),
               ("judge_sha256",))
        mid = evaluator["metric_id"]
        text(mid)
        require(mid in metrics and mid not in seen, "評価器metric_idが未知または重複")
        seen.add(mid)
        require(evaluator["grader"] == metrics[mid]["grader"], "graderが仕様と不一致")
        text(evaluator["version"])
        if evaluator["grader"] == "human":
            require(evaluator["command"] is None and evaluator["cost_per_call"] == 0,
                    "humanはcommand=null、単価0")
        else:
            validate_command(evaluator["command"])
            files.update(command_files(evaluator["command"], root))
        if evaluator["grader"] == "llm":
            require(evaluator.get("judge_sha256") == digest(metrics[mid]["judge"]),
                    "judge_sha256が仕様と不一致")
    require(seen == metrics.keys(), "評価器の不足")
    for entry in variants + evaluators:
        if entry["cost_per_call"] is not None:
            number(entry["cost_per_call"])
    pins = {"design": evals.exam_pins(raw),
            "execution": hashlib.sha256(raw[evals.CONFIG]).hexdigest(),
            "working_directory": str(root), "files": files}
    return {"spec": spec, "cases": cases, "config": config, "root": root,
            "imports": imports, "pins": pins, "raw_inputs": raw, "pending": check.pending}


def plan(prepared, rescore=False):
    config, cases = prepared["config"], prepared["cases"]
    repeats = config["trials"] * config["limits"]["max_attempts"]
    counts = Counter(mid for case in cases for mid in case["metric_ids"])
    jobs = []
    if not rescore:
        jobs.extend((v, len(cases) * repeats) for v in config["variants"] if v["command"])
    jobs.extend((e, counts[e["metric_id"]] * repeats * len(config["variants"]))
                for e in config["evaluators"] if e["command"])
    calls = sum(count for _, count in jobs)
    cost = sum(entry["cost_per_call"] * count for entry, count in jobs
               if entry["cost_per_call"] is not None)
    unknown = any(entry["cost_per_call"] is None and count for entry, count in jobs)
    return {"run_count": len(cases) * config["trials"] * len(config["variants"]),
            "score_count": sum(counts.values()) * config["trials"] * len(config["variants"]),
            "max_calls": calls, "known_estimated_cost": cost, "unknown_cost": unknown,
            "commands": [entry["command"] for entry, _ in jobs], "pins": prepared["pins"],
            "variants": config["variants"], "limits": config["limits"], "rescore": rescore}


def check_budget(prepared, projection, allow_unknown):
    limits = prepared["config"]["limits"]
    require(projection["max_calls"] <= limits["max_calls"], "最大呼出し数が設定上限を超える")
    require(projection["known_estimated_cost"] <= limits["max_estimated_cost"], "費用見積りが上限超過")
    require(not projection["unknown_cost"] or allow_unknown, "費用不明: --allow-unknown-costが必要")


@contextmanager
def locked(directory):
    directory.mkdir(parents=True, exist_ok=True)
    lock = directory / ".lock"
    try:
        with lock.open("x", encoding="utf-8") as stream:
            stream.write(str(os.getpid()))
    except FileExistsError:
        raise ValueError("他の実行または残存.lock。所有プロセスの終了を確認する") from None
    try:
        yield
    finally:
        lock.unlink()


class Journal:
    def __init__(self, directory):
        self.directory = directory
        self.path = directory / "events.jsonl"
        if self.path.exists():
            raw = self.path.read_bytes()
            require(not raw or raw.endswith(b"\n"), "イベント最終行が未完了")
        self.events = lines(self.path)
        self.last_hash = None
        self.runs, self.scores, self.batches, self.starts, self.ends = {}, {}, {}, {}, {}
        self.call_counts = Counter()
        for event in self.events:
            self.index(event)

    def index(self, event):
        fields(event, ("kind", "key", "at", "data", "previous", "sha256"))
        require(event["previous"] == self.last_hash and
                event["sha256"] == digest({k: v for k, v in event.items() if k != "sha256"}),
                "イベントのハッシュ連鎖が不一致")
        kind, key, data = event["kind"], event["key"], event["data"]
        text(key)
        text(event["at"])
        require(isinstance(data, dict), "イベントdataはobject")
        tables = {"run": self.runs, "score": self.scores, "batch": self.batches,
                  "call_start": self.starts, "call_end": self.ends}
        require(kind in tables, "未知イベント")
        table = tables[kind]
        require(key not in table, "イベントキー重複")
        if kind == "call_end":
            require(key in self.starts, "開始なしの応答")
        if kind == "call_start":
            text(data.get("batch_id"))
            self.call_counts[data["batch_id"]] += 1
        table[key] = data
        self.last_hash = event["sha256"]

    def append(self, kind, key, data):
        event = {"kind": kind, "key": key, "at": now(), "data": data, "previous": self.last_hash}
        event["sha256"] = digest(event)
        self.index(event)
        with self.path.open("ab") as stream:
            stream.write(encoded(event) + b"\n")
            stream.flush()
            os.fsync(stream.fileno())
        self.events.append(event)

    def project(self):
        for kind, filename in (("run", "answers.jsonl"), ("score", "scores.jsonl")):
            temporary = self.directory / (filename + ".tmp")
            temporary.write_bytes(b"".join(encoded(e["data"]) + b"\n"
                                           for e in self.events if e["kind"] == kind))
            temporary.replace(self.directory / filename)


def response(kind, value, metric=None):
    if kind == "generate":
        fields(value, ("output", "evidence"))
    else:
        fields(value, ("decision", "value", "reason", "evidence"))
        require(value["decision"] in ("pass", "fail", "unknown", "not_applicable"), "判定値が不正")
        text(value["reason"])
        if metric and "reporting" in metric and value["decision"] in ("pass", "fail"):
            require(type(value["value"]) in (int, float) and math.isfinite(value["value"]),
                    "数値集計指標の確定判定には有限数のvalueが必要")
    require(isinstance(value["evidence"], dict), "応答evidenceはobject")
    encoded(value)  # 非有限数も拒否。
    return value


def invoke(journal, prepared, batch, key, command, request):
    limits = prepared["config"]["limits"]
    for attempt in range(1, limits["max_attempts"] + 1):
        call_key = digest([batch, key, attempt])
        if call_key in journal.starts and call_key not in journal.ends:
            return "interrupted", None, "応答記録のないintent。自動再送しない"
        if call_key in journal.ends:
            result = journal.ends[call_key]
        else:
            require(journal.call_counts[batch] < limits["max_calls"],
                    "実呼出し上限に到達")
            payload = dict(request, attempt=attempt, idempotency_key=digest([batch, key]))
            journal.append("call_start", call_key, {"batch_id": batch, "request": payload})
            try:
                process = subprocess.run(command, input=encoded(payload), stdout=subprocess.PIPE,
                                         stderr=subprocess.DEVNULL, cwd=prepared["root"],
                                         timeout=limits["timeout_seconds"], shell=False)
                if process.returncode != 0:
                    raise ValueError(f"adapter exit {process.returncode}")
                value = response(request["kind"], evals.load_json(process.stdout.decode("utf-8-sig")), request.get("metric"))
                result = {"status": "completed", "value": value, "reason": "応答取得"}
            except subprocess.TimeoutExpired:
                result = {"status": "interrupted", "value": None, "reason": "timeout。外部処理の完了不明"}
            except (OSError, ValueError, UnicodeError, RecursionError) as error:
                # パスや生の応答を障害メッセージから漏らさない。
                result = {"status": "error", "value": None,
                          "reason": str(error) if str(error).startswith("adapter exit ")
                          else f"adapter応答/起動エラー: {type(error).__name__}"}
            journal.append("call_end", call_key, result)
        if result["status"] != "error":
            return result["status"], result["value"], result["reason"]
    return "error", None, result["reason"]


def base_key(config, case, variant, trial):
    return {"experiment_id": config["experiment_id"], "case_id": case["case_id"],
            "variant_id": variant["variant_id"], "trial_id": trial}


def record_run(journal, prepared, case, variant, trial):
    config = prepared["config"]
    common = base_key(config, case, variant, trial)
    rid = digest(common)
    if rid in journal.runs:
        return journal.runs[rid]
    session = digest([rid, "session"])
    if variant["command"]:
        request = dict(common, kind="generate", run_id=rid, session_id=session,
                       input=case["input"], configuration=variant["configuration"])
        status, value, reason = invoke(journal, prepared, "initial", rid, variant["command"], request)
        source = "command"
    else:
        row = prepared["imports"][variant["variant_id"]][(case["case_id"], trial)]
        status, value, reason = row["status"], row, "収集済み回答の取込み"
        source = "import"
    output = value["output"] if status == "completed" else None
    evidence = dict(value["evidence"]) if value is not None else {}
    evidence["answer"] = output
    run = dict(common, run_id=rid, session_id=session, status=status, output=output,
               evidence=evidence, reason=reason, source=source, recorded_at=now())
    journal.append("run", rid, run)
    return run


def record_scores(journal, prepared, batch, case, run):
    evaluators = {e["metric_id"]: e for e in prepared["config"]["evaluators"]}
    metrics = {m["metric_id"]: m for m in prepared["spec"]["metrics"]}
    for mid in case["metric_ids"]:
        sid = digest([batch, run["run_id"], mid])
        if sid in journal.scores:
            continue
        metric, evaluator = metrics[mid], evaluators[mid]
        missing = [name for name in metric["evidence"] if run["evidence"].get(name) is None]
        status, reason, value = "completed", "", None
        if run["status"] != "completed":
            status, reason = "unavailable", "回答の実行が完了していない"
        elif missing:
            status, reason = "missing_evidence", "必須証拠不足: " + ", ".join(missing)
        elif evaluator["grader"] == "human":
            status, reason = "pending_review", "人の判定待ち"
        else:
            request = {k: run[k] for k in ("experiment_id", "run_id", "case_id", "variant_id", "trial_id")}
            request.update(kind="grade", batch_id=batch, metric_id=mid, case=case,
                           metric=metric, run=run)
            status, value, reason = invoke(journal, prepared, batch, sid, evaluator["command"], request)
        score = {k: run[k] for k in ("experiment_id", "run_id", "case_id", "variant_id", "trial_id")}
        score.update(batch_id=batch, metric_id=mid, status=status,
                     decision=value["decision"] if value else "unknown",
                     value=value["value"] if value else None,
                     reason=value["reason"] if value else reason,
                     evidence=value["evidence"] if value else {},
                     evaluator={"grader": evaluator["grader"], "version": evaluator["version"],
                                "sha256": digest({"metric": metric, "evaluator": evaluator,
                                                  "files": command_files(evaluator["command"], prepared["root"])})},
                     recorded_at=now())
        journal.append("score", sid, score)


def snapshot(prepared):
    return {"pins": prepared["pins"], "config": prepared["config"], "spec": prepared["spec"],
            "cases": prepared["cases"]}


def verify_inputs(raw_dir, pins):
    """保存した入力の写しが、記録したハッシュと一致するか。"""
    raw = evals.read_exam(raw_dir)
    require(evals.exam_pins(raw) == pins["design"] and
            fingerprint(raw_dir / evals.CONFIG) == pins["execution"], "入力原本の欠損または不一致")


def execute(prepared, directory, batch="initial", rescore=False, allow_unknown=False):
    text(batch)
    require(not rescore or batch != "initial", "再採点には新しいbatch_idが必要")
    projection = plan(prepared, rescore)
    check_budget(prepared, projection, allow_unknown)
    with locked(directory):
        manifest_path = directory / "manifest.json"
        config = prepared["config"]
        if manifest_path.exists():
            manifest = read(manifest_path)
            require(manifest["experiment_id"] == config["experiment_id"], "experiment_id不一致")
            if rescore:
                require(manifest["pins"]["design"][evals.CASES] ==
                        prepared["pins"]["design"][evals.CASES], "問題（cases/）が実行時と不一致")
                require(manifest["config"]["variants"] == config["variants"] and
                        manifest["config"]["trials"] == config["trials"], "構成または試行数が不一致")
                require(manifest["pins"]["design"][evals.CRITERIA] ==
                        prepared["pins"]["design"][evals.CRITERIA] or
                        manifest["spec_version"] != prepared["spec"]["spec_version"],
                        "仕様改定時はspec_versionを更新する")
            else:
                require(manifest["pins"] == prepared["pins"],
                        "再開の入力（試験・設定）またはcommandファイルが変化。試験と設定を開始時の内容に"
                        "戻す（開始時の原本はinputs/にある）か、新しい実行フォルダで実行する")
        else:
            require(not rescore, "再採点元がない")
            require(set(p.name for p in directory.iterdir()) <= {".lock", evals.CONFIG},
                    "実行フォルダに設定以外のファイルがある。新しい実行フォルダで実行する")
            manifest = {"format_version": evals.FORMAT_VERSION, "experiment_id": config["experiment_id"],
                        "created_at": now(), "environment": {"python": sys.version, "os": platform.platform()},
                        "pins": prepared["pins"], "config": config,
                        "spec_version": prepared["spec"]["spec_version"],
                        "dataset_version": prepared["spec"]["dataset_version"], "plan": projection}
            write(manifest_path, manifest)
        journal = Journal(directory)
        require(bool(journal.events) or not (directory / "inputs").exists(),
                "入力snapshotがあるのにイベントがない。自動再実行しない")
        require(not journal.events or "initial" in journal.batches, "初期batchの記録がない")
        for saved_batch, saved in journal.batches.items():
            path = directory / "inputs" / (digest(saved_batch) + ".json")
            require(read(path) == saved, "入力スナップショットの欠損または不一致")
            verify_inputs(directory / "inputs" / digest(saved_batch), saved["pins"])
        if "initial" in journal.batches:
            initial = journal.batches["initial"]
            require(manifest["pins"] == initial["pins"] and manifest["config"] == initial["config"],
                    "manifestと初期batchの記録が不一致")
        snap = snapshot(prepared)
        if batch in journal.batches:
            require(journal.batches[batch] == snap, "既存batchの入力変更")
        else:
            if rescore:
                require(len(journal.runs) == projection["run_count"], "生成結果が未完了。先にrunで再開する")
            inputs = directory / "inputs"
            inputs.mkdir(exist_ok=True)
            write(inputs / (digest(batch) + ".json"), snap)
            raw_dir = inputs / digest(batch)
            raw_dir.mkdir(exist_ok=True)
            for name, data in prepared["raw_inputs"].items():
                (raw_dir / name).parent.mkdir(parents=True, exist_ok=True)
                (raw_dir / name).write_bytes(data)
            journal.append("batch", batch, snap)
        for variant in config["variants"]:
            for case in prepared["cases"]:
                for trial in range(1, config["trials"] + 1):
                    if rescore:
                        run = journal.runs[digest(base_key(config, case, variant, trial))]
                    else:
                        run = record_run(journal, prepared, case, variant, trial)
                    record_scores(journal, prepared, batch, case, run)
        journal.project()
        selected = [s for s in journal.scores.values() if s["batch_id"] == batch]
        result = {"batch_id": batch, "run_count": len(journal.runs), "score_count": len(selected),
                  "run_status": dict(Counter(r["status"] for r in journal.runs.values())),
                  "score_status": dict(Counter(s["status"] for s in selected)),
                  "decisions": dict(Counter(s["decision"] for s in selected))}
        result["complete"] = all(r["status"] == "completed" for r in journal.runs.values()) and all(
            s["status"] == "completed" for s in selected)
        return result


PROJECT_KEYS = ("format_version", "trials", "variants", "evaluators", "limits")


def project_config(root):
    """評価のルートの config.json（候補・採点係・試行数・上限）。プロジェクトに1つ。"""
    config = read(root / evals.CONFIG)
    fields(config, PROJECT_KEYS)
    return config


def encoded_config(config):
    return (json.dumps(config, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")


def run_config(project, experiment_id, variants=None):
    """この実験で使う設定。選んだ候補だけを残し、実行フォルダ名を実験IDにする。"""
    chosen = project["variants"]
    if variants:
        names = [v.strip() for v in variants.split(",") if v.strip()]
        known = {v.get("variant_id") for v in chosen if isinstance(v, dict)}
        require(names and set(names) <= known and len(names) == len(set(names)),
                f"--variantsは config.json の variant_id から重複なく選ぶ: {sorted(known)}")
        chosen = [v for v in chosen if v["variant_id"] in names]
    return dict(project, experiment_id=experiment_id, variants=chosen)


def provisional(result, prepared):
    if prepared["spec"]["status"] != "ready":
        # manifestへは保存しない。暫定かどうかは保存済み仕様のstatusで分かる。
        result["provisional"] = "仕様確定前の暫定結果。採用判断に使わない"
        result["unresolved"] = prepared["pending"] + ["spec.status: ready宣言が必要（自動昇格しない）"]
    return result


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("plan", "run", "resume", "rescore"))
    parser.add_argument("run_dir", type=Path, nargs="?", help="実行フォルダ（runs/<日時>/）。resume / rescore と再採点のplanで使う")
    parser.add_argument("batch_id", nargs="?")
    parser.add_argument("--root", type=Path, default=evals.DEFAULT_ROOT, help="評価のルート（plan / run）")
    parser.add_argument("--variants", help="今回走らせる候補（カンマ区切り。既定は全部）")
    parser.add_argument("--label", help="実行フォルダ名に付けるラベル")
    parser.add_argument("--allow-unknown-cost", action="store_true")
    parser.add_argument("--rescore-plan", action="store_true", help="planで生成を除いた再採点件数を表示")
    args = parser.parse_args()
    try:
        fresh = args.mode == "run" or (args.mode == "plan" and not args.rescore_plan)
        require(fresh == (args.run_dir is None),
                "run / plan は実行フォルダを取らない。resume / rescore / plan --rescore-plan は取る")
        require(fresh or (args.variants is None and args.label is None and args.root == evals.DEFAULT_ROOT),
                "--root / --variants / --label は run / plan 専用")
        require((args.mode == "rescore") == (args.batch_id is not None), "batch_idはrescoreだけに必要")
        if fresh:
            root = args.root
            draft = run_config(project_config(root), "planned", args.variants)
            prepared = prepare(root / evals.EXAM, encoded_config(draft), base=root)
            if args.mode == "plan":
                return finish(plan(prepared), prepared, plan_mode=True)
            projection = plan(prepared)
            check_budget(prepared, projection, args.allow_unknown_cost)
            folder = evals.new_folder(root, evals.RUNS, args.label)
            (folder / evals.CONFIG).write_bytes(encoded_config(run_config(draft, folder.name)))
            prepared = prepare(root / evals.EXAM, folder / evals.CONFIG, base=root)
            result = execute(prepared, folder, allow_unknown=args.allow_unknown_cost)
            result["run_dir"] = str(folder)
            return finish(result, prepared)
        root = args.run_dir.resolve().parent.parent
        saved = args.run_dir / evals.CONFIG
        if args.mode == "resume":
            prepared = prepare(root / evals.EXAM, saved, base=root)
            return finish(execute(prepared, args.run_dir, allow_unknown=args.allow_unknown_cost), prepared)
        # 再採点：候補と試行数は実行時のまま、採点係と上限はプロジェクトの今の設定を使う。
        current = project_config(root)
        revised = dict(read(saved), evaluators=current["evaluators"], limits=current["limits"])
        prepared = prepare(root / evals.EXAM, encoded_config(revised), rescore=True, base=root)
        if args.mode == "plan":
            return finish(plan(prepared, True), prepared, plan_mode=True)
        return finish(execute(prepared, args.run_dir, args.batch_id, True, args.allow_unknown_cost), prepared)
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False))
        return 1


def finish(result, prepared, plan_mode=False):
    if plan_mode:
        limits = prepared["config"]["limits"]
        result["within_known_limits"] = (result["max_calls"] <= limits["max_calls"]
                                         and result["known_estimated_cost"] <= limits["max_estimated_cost"])
    print(json.dumps(provisional(result, prepared), ensure_ascii=False, indent=2, allow_nan=False))
    return 0 if plan_mode or result["complete"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
