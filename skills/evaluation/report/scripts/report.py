#!/usr/bin/env python3
"""保存済みv1評価記録を読み、比較用データを生成する。外部呼出しなし。"""
import argparse
from collections import Counter, defaultdict
import hashlib
import itertools
import json
import math
import ntpath
from pathlib import Path, PurePosixPath, PureWindowsPath
import statistics
import posixpath
import sys

from workbook import export_workbook
from formula_tables import provisional_notice
import evals
from evals import NAME_LIMIT


def encoded(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"JSONキー重複: {key}")
        result[key] = value
    return result


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique,
                      parse_constant=lambda v: require(False, f"非有限数: {v}"))


def json_lines(path):
    raw = path.read_bytes()
    require(not raw or raw.endswith(b"\n"), "JSONL最終行が未完了")
    return [json.loads(line, object_pairs_hook=unique,
                       parse_constant=lambda v: require(False, f"非有限数: {v}"))
            for line in raw.decode("utf-8-sig").splitlines() if line.strip()]


def evaluator_identity(snapshot, metric_id):
    metric = next(m for m in snapshot["spec"]["metrics"] if m["metric_id"] == metric_id)
    evaluator = next(e for e in snapshot["config"]["evaluators"] if e["metric_id"] == metric_id)
    pins = snapshot["pins"]
    root = pins["working_directory"]
    cls = PureWindowsPath if PureWindowsPath(root).is_absolute() else PurePosixPath
    files = {}
    for arg in (evaluator["command"] or [])[:2]:
        path_module = ntpath if cls is PureWindowsPath else posixpath
        key = path_module.normpath(str(cls(root) / arg))
        # 保存済み絶対パスだけを使い、元マシンのファイルを再読込みしない。
        if key in pins["files"]:
            files[key] = pins["files"][key]
    return {"grader": evaluator["grader"], "version": evaluator["version"],
            "sha256": digest({"metric": metric, "evaluator": evaluator, "files": files})}


# 実験記録の版ごとの原本名。版1の記録も読めるままにする。
LAYOUTS = {1: {"spec": "eval-spec.json", "cases": "dataset.jsonl", "config": "execution.json"},
           2: {"spec": evals.CRITERIA, "cases": evals.CASES, "config": evals.CONFIG}}


def saved_inputs(raw_dir, snap, version):
    """保存した入力の写しを、記録したハッシュと照合して返す（仕様、全ケース、設定）。"""
    names = LAYOUTS[version]
    if version == 1:
        for name, expected in dict(snap["pins"]["design"], **{names["config"]: snap["pins"]["execution"]}).items():
            require(name in names.values(), "未知入力原本")
            require(hashlib.sha256((raw_dir / name).read_bytes()).hexdigest() == expected, "原入力hash不一致")
        spec, cases = read(raw_dir / names["spec"]), json_lines(raw_dir / names["cases"])
    else:
        raw = evals.read_exam(raw_dir)
        require(evals.exam_pins(raw) == snap["pins"]["design"] and
                hashlib.sha256((raw_dir / names["config"]).read_bytes()).hexdigest() == snap["pins"]["execution"],
                "原入力hash不一致")
        spec, cases = evals.parse_exam(raw)
    return spec, cases, read(raw_dir / names["config"])


def load_source(source, root, runs=None):
    if "run" in source:
        directory = (Path(runs if runs is not None else root / evals.DEFAULT_ROOT / evals.RUNS) / source["run"]).resolve()
    else:
        directory = (root / source["path"]).resolve()
    require(not (directory / ".lock").exists(), "実行中または未解除の.lockがある")
    manifest = read(directory / "manifest.json")
    version = manifest["format_version"]
    require(type(version) is int and version in LAYOUTS, "未対応の実行形式")
    events = json_lines(directory / "events.jsonl")
    tables = {kind: {} for kind in ("batch", "run", "score", "call_start", "call_end")}
    previous = None
    for event in events:
        require(set(event) == {"kind", "key", "at", "data", "previous", "sha256"}, "イベント形式不正")
        require(event["previous"] == previous and event["sha256"] ==
                digest({k: v for k, v in event.items() if k != "sha256"}), "イベント連鎖不一致")
        kind, key, data = event["kind"], event["key"], event["data"]
        require(kind in tables and isinstance(key, str) and isinstance(data, dict), "イベント型不正")
        require(key not in tables[kind], "イベントキー重複")
        if kind == "call_end":
            require(key in tables["call_start"], "開始なしのcall_end")
        tables[kind][key] = data
        previous = event["sha256"]
    require("initial" in tables["batch"], "初期batchなし")
    initial = tables["batch"]["initial"]
    require(manifest["pins"] == initial["pins"] and manifest["config"] == initial["config"],
            "manifestと初期batch不一致")
    for batch, snap in tables["batch"].items():
        require(read(directory / "inputs" / (digest(batch) + ".json")) == snap, "snapshot不一致")
        raw_spec, raw_cases, raw_config = saved_inputs(directory / "inputs" / digest(batch), snap, version)
        require(raw_spec == snap["spec"] and raw_config == snap["config"], "snapshotと原入力不一致")
        require([c for c in raw_cases if c["split"] != "calibration"] == snap["cases"], "ケースsnapshot不一致")
        config, cases = snap["config"], snap["cases"]
        require(type(config["format_version"]) is int and config["format_version"] == version and
                type(snap["spec"]["format_version"]) is int and snap["spec"]["format_version"] == version,
                "未対応のsnapshot形式")
        require(config["experiment_id"] == manifest["experiment_id"], "experiment_id不一致")
        require(config["variants"] == initial["config"]["variants"] and
                config["trials"] == initial["config"]["trials"], "batch間の構成/試行数不一致")
        require(snap["pins"]["design"][LAYOUTS[version]["cases"]] ==
                initial["pins"]["design"][LAYOUTS[version]["cases"]], "batch間の問題不一致")
        require(type(config["trials"]) is int and config["trials"] > 0, "試行数不正")
        require(len({c["case_id"] for c in cases}) == len(cases), "ケース重複")
        require(len({v["variant_id"] for v in config["variants"]}) == len(config["variants"]), "構成重複")
        metrics = {m["metric_id"]: m for m in snap["spec"]["metrics"]}
        require(len(metrics) == len(snap["spec"]["metrics"]), "指標重複")
        require({e["metric_id"] for e in config["evaluators"]} == metrics.keys(), "評価器集合不一致")
        require(len(config["evaluators"]) == len(metrics), "評価器重複")
        require(all(c["metric_ids"] and len(set(c["metric_ids"])) == len(c["metric_ids"]) and
                    set(c["metric_ids"]) <= metrics.keys() for c in cases), "未知指標/適用指標重複")
    selected = source["batch_id"]
    require(selected in tables["batch"], "指定batchがない")
    snap = tables["batch"][selected]
    require(source["variant_id"] in {v["variant_id"] for v in snap["config"]["variants"]}, "未知構成")
    expected_runs = {}
    for variant, case, trial in itertools.product(initial["config"]["variants"], initial["cases"],
                                                  range(1, initial["config"]["trials"] + 1)):
        keys = {"experiment_id": manifest["experiment_id"], "case_id": case["case_id"],
                "variant_id": variant["variant_id"], "trial_id": trial}
        expected_runs[digest(keys)] = keys
    for key, run in tables["run"].items():
        require(key in expected_runs and run["run_id"] == key and
                all(run[k] == v for k, v in expected_runs[key].items()), "runキー不一致/未知run")
        require(run["status"] in ("completed", "error", "interrupted") and
                isinstance(run["evidence"], dict), "run形式不正")
    case_maps = {batch: {c["case_id"]: c for c in saved["cases"]}
                 for batch, saved in tables["batch"].items()}
    identities = {batch: {m["metric_id"]: evaluator_identity(saved, m["metric_id"])
                         for m in saved["spec"]["metrics"]} for batch, saved in tables["batch"].items()}
    for key, score in tables["score"].items():
        batch, rid, mid = score["batch_id"], score["run_id"], score["metric_id"]
        require(batch in tables["batch"] and rid in tables["run"], "scoreのbatch/run不明")
        case = case_maps[batch].get(score["case_id"])
        require(case is not None and mid in case["metric_ids"] and
                key == digest([batch, rid, mid]) and
                all(score[k] == v for k, v in expected_runs[rid].items()), "scoreキー不一致/未知score")
        require(score["decision"] in ("pass", "fail", "unknown", "not_applicable"), "判定不正")
        require(score["status"] in ("completed", "error", "missing_evidence", "pending_review",
                                    "interrupted", "unavailable"), "採点状態不正")
        require(score["status"] == "completed" or score["decision"] == "unknown", "未完了を確定判定できない")
        require(score["evaluator"] == identities[batch][mid], "評価器hash不一致")
        require(tables["run"][rid]["status"] == "completed" or
                (score["decision"] == "unknown" and score["status"] == "unavailable"), "実行失敗を確定採点できない")
    return {"selection": source, "directory": str(directory), "snapshot": snap, "manifest": manifest,
            "version": version,
            "runs": tables["run"], "scores": tables["score"], "journal_sha256": previous}


def rate(numerator, denominator):
    return numerator / denominator if denominator else None


def distribution(rows):
    counts = Counter(r["decision"] for r in rows)
    expected = len(rows)
    applicable = expected - counts["not_applicable"]
    judged = counts["pass"] + counts["fail"]
    return {"expected": expected, **{key: counts[key] for key in
            ("pass", "fail", "unknown", "not_applicable")},
            "applicable": applicable, "judged": judged,
            "conservative_pass_rate": rate(counts["pass"], applicable),
            "judged_pass_rate": rate(counts["pass"], judged),
            "judge_coverage": rate(judged, applicable),
            "score_status": dict(sorted(Counter(r["score_status"] for r in rows).items()))}


def numeric_statistics(rows, metric):
    """平均を認めた指標だけ集計。未確定・NA・非数値を0点へ変換しない。"""
    config = metric.get("reporting")
    if config is None:
        return None
    require(set(config) == {"label", "unit", "direction", "aggregation", "review_threshold"} and
            config["direction"] in ("higher", "lower") and config["aggregation"] == "mean" and
            all(isinstance(config[k], str) and config[k].strip() for k in ("label", "unit")), "数値集計定義不正")
    threshold = config["review_threshold"]
    require(threshold is None or type(threshold) in (int, float) and math.isfinite(threshold), "要確認閾値不正")
    values = [r["value"] for r in rows if r["run_status"] == r["score_status"] == "completed" and
              r["decision"] in ("pass", "fail") and type(r["value"]) in (int, float) and math.isfinite(r["value"])]
    applicable = sum(not (r["run_status"] == r["score_status"] == "completed" and r["decision"] == "not_applicable") for r in rows)
    return {**config, "observed": len(values), "applicable": applicable, "missing": applicable-len(values),
            "mean": statistics.mean(values) if values and len(values) == applicable else None,
            "stddev_population": statistics.pstdev(values) if len(values) >= 2 else None,
            "review_count": sum((v < threshold if config["direction"] == "higher" else v > threshold)
                                for v in values) if threshold is not None else None}


def rows_for(source):
    snap, selection = source["snapshot"], source["selection"]
    metrics = {m["metric_id"]: m for m in snap["spec"]["metrics"]}
    rows = []
    for case, trial in itertools.product(snap["cases"], range(1, snap["config"]["trials"] + 1)):
        keys = {"experiment_id": snap["config"]["experiment_id"], "case_id": case["case_id"],
                "variant_id": selection["variant_id"], "trial_id": trial}
        rid = digest(keys)
        run = source["runs"].get(rid)
        for mid in case["metric_ids"]:
            score = source["scores"].get(digest([selection["batch_id"], rid, mid]))
            rows.append({**keys, "source": selection["label"], "batch_id": selection["batch_id"],
                         "run_id": rid, "metric_id": mid, "task_type": case["task_type"],
                         "split": case["split"], "critical": metrics[mid]["critical"],
                         "run_status": run["status"] if run else "not_run",
                         "score_status": score["status"] if score else "not_scored",
                         "decision": score["decision"] if score else "unknown",
                         "value": score["value"] if score else None,
                         "reason": score["reason"] if score else "採点記録なし",
                         "input": case["input"], "reference": case["reference"],
                         "output": run["output"] if run else None,
                         "run_evidence": run["evidence"] if run else {},
                         "score_evidence": score["evidence"] if score else {},
                         "evaluator": score["evaluator"] if score else evaluator_identity(snap, mid)})
    return rows


def conditions(source):
    snap, names = source["snapshot"], LAYOUTS[source["version"]]
    # 版が違えば原本のハッシュも違うので、版1と版2の実験は比較不可になる。
    return {"spec_sha256": snap["pins"]["design"][names["spec"]],
            "dataset_sha256": snap["pins"]["design"][names["cases"]],
            "cases": [{k: c[k] for k in ("case_id", "input", "reference", "metric_ids")}
                      for c in snap["cases"]], "trials": snap["config"]["trials"],
            "metrics": snap["spec"]["metrics"], "evaluators": snap["config"]["evaluators"],
            "evaluator_hashes": {m["metric_id"]: evaluator_identity(snap, m["metric_id"])["sha256"]
                                 for m in snap["spec"]["metrics"]}}


def operations(source):
    """指標数で二重計上せず、runごとの明示的な実測だけ集計する。"""
    buckets = defaultdict(list)
    counts = Counter()
    expected = len(source["snapshot"]["cases"]) * source["snapshot"]["config"]["trials"]
    for run in source["runs"].values():
        if run["variant_id"] != source["selection"]["variant_id"]:
            continue
        measurements = run["evidence"].get("operations", {})
        for kind in ("latency", "cost"):
            value = measurements.get(kind) if isinstance(measurements, dict) else None
            valid = (run["status"] == "completed" and isinstance(value, dict) and
                     type(value.get("value")) in (int, float) and math.isfinite(value["value"]) and
                     value["value"] >= 0 and all(isinstance(value.get(k), str) and value[k].strip()
                                                for k in ("unit", "scope")))
            if not valid:
                continue
            buckets[kind, value["unit"], value["scope"]].append(value["value"])
            counts[kind] += 1
    return {kind: {"expected": expected, "observed": counts[kind], "missing": expected - counts[kind],
                   "groups": [{"unit": unit, "scope": scope, "count": len(values),
                               "mean": statistics.mean(values), "sum": sum(values)}
                              for (k, unit, scope), values in sorted(buckets.items()) if k == kind]}
            for kind in ("latency", "cost")}


def check_metric_names(names, sources):
    """保存済み仕様に表示名がない指標へ、報告時だけ使う名前。採点・集計には使わない。"""
    known = {m["metric_id"] for s in sources for m in s["snapshot"]["spec"]["metrics"]}
    require(isinstance(names, dict) and set(names) <= known, "metric_namesは保存済み仕様のmetric_idを指定する")
    require(all(isinstance(v, str) and v.strip() and len(v) <= NAME_LIMIT and "\n" not in v and "\r" not in v
                for v in names.values()), f"metric_namesは改行なし{NAME_LIMIT}文字以内の空でない文字列")


def build(config, root, runs=None):
    """root は source の path の基準、runs は source の run（実行フォルダ名）を探す場所。"""
    runs = Path(runs) if runs is not None else root / evals.DEFAULT_ROOT / evals.RUNS
    require(set(config) - {"metric_names"} == {"format_version", "baseline", "sources"} and
            type(config["format_version"]) is int and config["format_version"] == evals.FORMAT_VERSION,
            f"報告設定形式不正（format_versionは{evals.FORMAT_VERSION}）")
    require(isinstance(config["sources"], list) and bool(config["sources"]), "sourceが必要")
    labels = set()
    for source in config["sources"]:
        require(set(source) in ({"label", "run", "batch_id", "variant_id"},
                                {"label", "path", "batch_id", "variant_id"}) and
                all(isinstance(v, str) and v.strip() for v in source.values()), "source形式不正（runかpathの一方）")
        require("run" not in source or evals.safe_name(source["run"]), "runは runs/ の下のフォルダ名")
        require(source["label"] not in labels, "sourceラベル重複")
        labels.add(source["label"])
    require(config["baseline"] in labels, "baselineを明示する")
    sources = [load_source(s, root, runs) for s in config["sources"]]
    check_metric_names(config.get("metric_names", {}), sources)
    base = next(s for s in sources if s["selection"]["label"] == config["baseline"])
    baseline_conditions = conditions(base)
    summaries, all_rows, aggregates, cases, review = [], [], [], [], []
    base_case_rows = defaultdict(list)
    for row in rows_for(base):
        base_case_rows[row["case_id"], row["metric_id"]].append(row)
    for source in sources:
        label, snap = source["selection"]["label"], source["snapshot"]
        metric_map = {m["metric_id"]: m for m in snap["spec"]["metrics"]}
        rows = rows_for(source)
        all_rows.extend(rows)
        differences = [key for key, value in conditions(source).items() if value != baseline_conditions[key]]
        per_run = {r["run_id"]: r for r in rows}
        run_counts = dict(sorted(Counter(r["run_status"] for r in per_run.values()).items()))
        totals = distribution(rows)
        critical_fail = sum(r["critical"] and r["decision"] == "fail" for r in rows)
        summary = {"source": label, "comparable": not differences, "mismatches": differences,
                   "decision": "判断保留", "critical_failures": critical_fail,
                   "provisional": snap["spec"]["status"] != "ready",
                   "run_expected": len(per_run), "run_status": run_counts,
                   "run_completion_rate": rate(run_counts.get("completed", 0), len(per_run)),
                   "totals": totals, "operations": operations(source),
                   "release_policy": snap["spec"]["release_policy"],
                   "reason": "、".join((["比較条件不一致"] if differences else []) +
                                        ([f"重大失敗{critical_fail}件"] if critical_fail else []) +
                                        ([f"判定不能{totals['unknown']}件"] if totals["unknown"] else []) +
                                        ["事前方針の人による確認が必要"])}
        summaries.append(summary)
        groups = defaultdict(list)
        case_groups = defaultdict(list)
        for row in rows:
            for scope, value in (("all", "all"), ("task_type", row["task_type"]), ("split", row["split"]),
                                 ("critical", str(row["critical"]).lower())):
                groups[scope, value, row["metric_id"]].append(row)
            case_groups[row["case_id"], row["metric_id"]].append(row)
            if row["decision"] in ("fail", "unknown") or row["run_status"] != "completed":
                review.append({k: row[k] for k in ("source", "case_id", "metric_id", "trial_id", "run_id",
                                                   "decision", "critical", "run_status", "score_status", "reason")})
        for (scope, value, mid), group in sorted(groups.items()):
            aggregates.append({"source": label, "scope": scope, "slice": value,
                               "metric_id": mid, **distribution(group), "numeric": numeric_statistics(group, metric_map[mid])})
        for (cid, mid), group in sorted(case_groups.items()):
            current, original = distribution(group), distribution(base_case_rows[cid, mid])
            complete = current["judged"] == current["expected"] and original["judged"] == original["expected"]
            delta = (current["judged_pass_rate"] - original["judged_pass_rate"]
                     if not differences and complete else None)
            change = ("比較不可" if differences else "判断保留" if delta is None else
                      "改善" if delta > 0 else "悪化" if delta < 0 else "変化なし")
            numeric = numeric_statistics(group, metric_map[mid])
            original_numeric = numeric_statistics(base_case_rows[cid, mid], metric_map[mid])
            delta_score = None
            if numeric is not None:
                delta_score = numeric["mean"] - original_numeric["mean"] if not differences and numeric["mean"] is not None and original_numeric["mean"] is not None else None
                signed = delta_score * (1 if numeric["direction"] == "higher" else -1) if delta_score is not None else None
                change = "比較不可" if differences else "判断保留" if signed is None else "改善" if signed > 0 else "悪化" if signed < 0 else "変化なし"
            binary = [int(r["decision"] == "pass") for r in group if r["decision"] in ("pass", "fail")]
            cases.append({"source": label, "case_id": cid, "metric_id": mid,
                          "critical": group[0]["critical"], **current,
                          "pass_stddev_population": statistics.pstdev(binary) if len(binary) >= 2 else None,
                          "baseline": config["baseline"], "baseline_pass": original["pass"],
                          "baseline_fail": original["fail"], "delta_pass_rate": delta, "change": change,
                          "numeric": numeric, "delta_score": delta_score,
                          "trial_decisions": [r["decision"] for r in group],
                          "baseline_trial_decisions": [r["decision"] for r in base_case_rows[cid, mid]],
                          "baseline_outputs": [r["output"] for r in base_case_rows[cid, mid]],
                          "outputs": [r["output"] for r in group], "input": group[0]["input"],
                          "reference": group[0]["reference"], "reasons": [r["reason"] for r in group],
                          "run_ids": [r["run_id"] for r in group]})
    provenance = [{"label": s["selection"]["label"], "selection": s["selection"],
                   "journal_sha256": s["journal_sha256"], "conditions": conditions(s),
                   "spec_version": s["snapshot"]["spec"]["spec_version"],
                   "dataset_version": s["snapshot"]["spec"]["dataset_version"],
                   "configuration": next(v["configuration"] for v in s["snapshot"]["config"]["variants"]
                                         if v["variant_id"] == s["selection"]["variant_id"]),
                   "environment": s["manifest"]["environment"]} for s in sources]
    return {"format_version": 1, "baseline": config["baseline"], "summaries": summaries,
            "aggregates": aggregates, "cases": cases, "review": review, "records": all_rows,
            "sources": provenance}


def markdown(report):
    notice = provisional_notice(report)
    rows = ["# LLM評価レポート", "", "最終判断：判断保留。事前の採用方針とケースの人による確認が必要。", "",
            *([notice, ""] if notice else []),
            "|構成|重大失敗|unknown|比較条件|", "|---|---:|---:|---|"]
    for item in report["summaries"]:
        label = item["source"].replace("|", "\\|").replace("\n", " ")
        rows.append(f"|{label}|{item['critical_failures']}|{item['totals']['unknown']}|"
                    + ("一致" if item["comparable"] else ", ".join(item["mismatches"])) + "|")
    rows.extend(["", "詳細：report.xlsx / report.json。集計は指標間の優劣や統計的優位を示さない。",
                 "hashは破損検出用であり、外部モデルの実体や承認の真正性は証明しない。", ""])
    return "\n".join(rows)


def source_spec(text):
    """[ラベル=]variant_id@実行フォルダ[#batch_id] を報告設定のsourceにする。

    実行フォルダは runs/ の下の名前。`/` を含めばパス（今いる場所から解決）として扱う。
    """
    label, _, rest = text.rpartition("=") if "=" in text else ("", "", text)
    variant, at, target = rest.partition("@")
    require(at and variant and target, f"比べる対象は variant_id@実行フォルダ[#batch_id] で書く: {text}")
    target, _, batch = target.partition("#")
    source = {"label": label or rest, "batch_id": batch or "initial", "variant_id": variant}
    if "/" in target or "\\" in target:
        source["path"] = str(Path(target).absolute())
    else:
        source["run"] = target
    return source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("build",))
    parser.add_argument("--root", type=Path, default=evals.DEFAULT_ROOT, help="評価のルート")
    parser.add_argument("--label", help="レポートフォルダ名に付けるラベル")
    parser.add_argument("--baseline", required=True, help="基準: [ラベル=]variant_id@実行フォルダ[#batch_id]")
    parser.add_argument("--with", dest="others", action="append", default=[], help="並べる対象（繰り返し可）")
    parser.add_argument("--metric-name", action="append", default=[], help="表示名のない指標の名前: metric_id=名前")
    args = parser.parse_args()
    try:
        sources = [source_spec(t) for t in [args.baseline, *args.others]]
        config = {"format_version": evals.FORMAT_VERSION, "baseline": sources[0]["label"], "sources": sources}
        if args.metric_name:
            pairs = [t.partition("=") for t in args.metric_name]
            require(all(sep and key for key, sep, _ in pairs), "--metric-name は metric_id=名前 で書く")
            config["metric_names"] = {key: value for key, _, value in pairs}
        report = build(config, Path.cwd(), args.root / evals.RUNS)
        output = evals.new_folder(args.root, evals.REPORTS, args.label)
        (output / evals.CONFIG).write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (output / "report.json").write_bytes(encoded(report) + b"\n")
        (output / "report.md").write_text(markdown(report), encoding="utf-8")
        export_workbook(report, output / "report.xlsx", config.get("metric_names", {}))
        print(json.dumps({"output": str(output), "sources": len(report["sources"]),
                          "records": len(report["records"]), "decision": "判断保留"}, ensure_ascii=False))
        return 0
    except (ValueError, KeyError, TypeError, StopIteration, OSError) as error:
        print(f"報告を生成できません: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
