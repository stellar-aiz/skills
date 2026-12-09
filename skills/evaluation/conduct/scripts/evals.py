#!/usr/bin/env python3
"""評価の形式（版2）の置き場所と読み込みを定め、試験の構造・参照整合・実行可否・確定前提を検査する。

examify / conduct / report が共有する契約。外部呼出しなし、Python標準ライブラリのみ。
"""

import argparse
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import sys

FORMAT_VERSION = 2
DEFAULT_ROOT = Path("docs/evals")
EXAM, RUNS, REPORTS = "exam", "runs", "reports"
CRITERIA, CASES, CONFIG = "criteria.json", "cases", "config.json"


class Check:
    def __init__(self):
        self.errors = []
        self.pending = []
        # 実行前に埋める未確定事項。人の確認・外部作業(carry)は実行後へ持ち越せる。
        self.blocking = []

    def error(self, path, message):
        self.errors.append(f"{path}: {message}")

    def wait(self, path, message, carry=False):
        self.pending.append(f"{path}: {message}")
        if not carry:
            self.blocking.append(self.pending[-1])

    def obj(self, value, path, keys, optional=()):
        if not isinstance(value, dict):
            self.error(path, "objectが必要")
            return False
        missing = set(keys) - value.keys()
        extra = value.keys() - set(keys) - set(optional)
        if missing:
            self.error(path, f"必須キー不足: {', '.join(sorted(missing))}")
        if extra:
            self.error(path, f"未知のキー: {', '.join(sorted(extra))}")
        if "metadata" in value and not isinstance(value["metadata"], dict):
            self.error(path + ".metadata", "objectが必要")
        return not missing

    def text(self, value, path, nullable=False, carry=False):
        if value is None and nullable:
            self.wait(path, "未確定", carry)
        elif not isinstance(value, str) or not value.strip():
            self.error(path, "空でない文字列が必要")

    def texts(self, value, path, minimum=0):
        if not isinstance(value, list):
            self.error(path, "文字列配列が必要")
            return []
        if len(value) < minimum:
            self.error(path, f"{minimum}件以上必要")
        for i, item in enumerate(value):
            self.text(item, f"{path}[{i}]")
        strings = [x for x in value if isinstance(x, str)]
        if len(set(strings)) != len(strings):
            self.error(path, "値が重複")
        return strings

    def enum(self, value, path, values):
        if not isinstance(value, str) or value not in values:
            self.error(path, f"許容値: {' / '.join(values)}")

    def review(self, value, path):
        if not self.obj(value, path, ("status", "by", "evidence")):
            return
        self.enum(value["status"], path + ".status", ("pending", "approved"))
        if value["status"] != "approved":
            self.wait(path, "人の承認待ち", carry=True)
        for key in ("by", "evidence"):
            self.text(value[key], path + "." + key, nullable=True, carry=True)

    def calibration(self, value, path):
        if value is None:
            self.wait(path, "校正未実施", carry=True)
            return
        if not self.obj(value, path, ("labels", "min_class_agreement", "samples", "review")):
            return
        labels = self.texts(value["labels"], path + ".labels", minimum=2)
        threshold = value["min_class_agreement"]
        threshold_ok = (type(threshold) in (int, float) and math.isfinite(threshold)
                        and 0 < threshold <= 1)
        if not threshold_ok:
            self.error(path + ".min_class_agreement", "0より大きく1以下の数値が必要")
        self.review(value["review"], path + ".review")
        samples = value["samples"]
        if not isinstance(samples, list):
            self.error(path + ".samples", "配列が必要")
            return
        counts = {label: [0, 0] for label in labels}
        ids = set()
        for i, sample in enumerate(samples):
            sp = f"{path}.samples[{i}]"
            if not self.obj(sample, sp, ("example_id", "human_label", "judge_label")):
                continue
            self.text(sample["example_id"], sp + ".example_id")
            sid = sample["example_id"]
            if isinstance(sid, str):
                if sid in ids:
                    self.error(sp, "example_idが重複")
                ids.add(sid)
            for key in ("human_label", "judge_label"):
                self.enum(sample[key], sp + "." + key, labels)
            human = sample["human_label"]
            if isinstance(human, str) and human in counts:
                counts[human][0] += 1
                counts[human][1] += human == sample["judge_label"]
        for label, (total, correct) in counts.items():
            if total == 0:
                self.wait(path, f"校正クラス{label}の検証例がない", carry=True)
            elif threshold_ok and correct / total < threshold:
                self.wait(path, f"校正クラス{label}の一致率{correct}/{total}が基準未達", carry=True)


NAME_LIMIT = 20


def unique_id(value, seen, path, check):
    check.text(value, path)
    if isinstance(value, str):
        if value in seen:
            check.error(path, "IDが重複")
        seen.add(value)


def display_name(value, seen, path, check):
    """表やサマリーの見出しに使う短い名前。省略時は報告側がmetric_idを出す。"""
    check.text(value, path)
    if not isinstance(value, str):
        return
    if len(value) > NAME_LIMIT:
        check.error(path, f"{NAME_LIMIT}文字以内が必要")
    if "\n" in value or "\r" in value:
        check.error(path, "改行を含めない")
    if value in seen:
        check.error(path, "表示名が重複")
    seen.add(value)


def validate(spec, cases):
    """構造エラーと、draftに残せる未確定事項を別々に返す。"""
    check = Check()
    keys = ("format_version", "spec_version", "dataset_version", "status", "objective",
            "review", "metrics", "release_policy")
    if not check.obj(spec, "spec", keys, ("metadata",)):
        return check
    if type(spec["format_version"]) is not int or spec["format_version"] != FORMAT_VERSION:
        check.error("spec.format_version", f"対応形式は整数{FORMAT_VERSION}")
    for key in ("spec_version", "dataset_version"):
        check.text(spec[key], "spec." + key)
    check.enum(spec["status"], "spec.status", ("draft", "ready"))
    for key, fields in (("objective", ("task", "decision", "owner")),
                        ("release_policy", ("rule", "unknown_handling", "pending_handling"))):
        if check.obj(spec[key], "spec." + key, fields):
            for field in fields:
                check.text(spec[key][field], f"spec.{key}.{field}", nullable=True,
                           carry=(key, field) == ("objective", "owner"))
    check.review(spec["review"], "spec.review")
    metrics = spec["metrics"]
    if not isinstance(metrics, list) or not metrics:
        check.error("spec.metrics", "1件以上の指標配列が必要")
        metrics = []
    metric_ids, metric_map, names = set(), {}, set()
    metric_keys = ("metric_id", "purpose", "target", "grader", "evidence", "requires_reference",
                   "rubric", "scale", "pass_condition", "critical", "applicability",
                   "unknown_policy", "not_applicable_policy", "judge")
    for i, metric in enumerate(metrics):
        mp = f"spec.metrics[{i}]"
        if not check.obj(metric, mp, metric_keys, ("name", "reporting")):
            continue
        if "name" in metric:
            display_name(metric["name"], names, mp + ".name", check)
        if "reporting" in metric:
            reporting = metric["reporting"]
            rp = mp + ".reporting"
            if check.obj(reporting, rp, ("label", "unit", "direction", "aggregation", "review_threshold")):
                for field in ("label", "unit"):
                    check.text(reporting[field], rp + "." + field)
                check.enum(reporting["direction"], rp + ".direction", ("higher", "lower"))
                check.enum(reporting["aggregation"], rp + ".aggregation", ("mean",))
                threshold = reporting["review_threshold"]
                if threshold is not None and (type(threshold) not in (int, float) or not math.isfinite(threshold)):
                    check.error(rp + ".review_threshold", "有限数またはnullが必要")
        unique_id(metric["metric_id"], metric_ids, mp + ".metric_id", check)
        if isinstance(metric["metric_id"], str):
            metric_map[metric["metric_id"]] = metric
        for field in ("purpose", "rubric", "scale", "pass_condition", "applicability",
                      "unknown_policy", "not_applicable_policy"):
            check.text(metric[field], mp + "." + field, nullable=True)
        check.enum(metric["target"], mp + ".target",
                   ("answer", "retrieval", "trajectory", "outcome", "operations"))
        check.enum(metric["grader"], mp + ".grader", ("code", "llm", "human"))
        check.texts(metric["evidence"], mp + ".evidence", minimum=1)
        for field in ("requires_reference", "critical"):
            if type(metric[field]) is not bool:
                check.error(mp + "." + field, "真偽値が必要")
        if metric["grader"] == "llm":
            judge = metric["judge"]
            if judge is None:
                check.wait(mp + ".judge", "LLM採点の定義が未確定")
            elif check.obj(judge, mp + ".judge",
                           ("model", "parameters", "prompt", "prompt_version", "calibration")):
                for field in ("model", "prompt", "prompt_version"):
                    check.text(judge[field], mp + ".judge." + field, nullable=True)
                if not isinstance(judge["parameters"], dict):
                    check.error(mp + ".judge.parameters", "objectが必要")
                check.calibration(judge["calibration"], mp + ".judge.calibration")
        elif metric["judge"] is not None:
            check.error(mp + ".judge", "llm以外はnull")

    if not isinstance(cases, list) or not cases:
        check.error("cases", "1件以上のケースが必要")
        return check
    ids, group_splits, input_splits, used_metrics = set(), {}, {}, set()
    for i, case in enumerate(cases):
        cp = f"cases[{i}]"
        if not check.obj(case, cp, ("case_id", "group_id", "split", "task_type", "input",
                                    "metric_ids", "reference"), ("metadata",)):
            continue
        unique_id(case["case_id"], ids, cp + ".case_id", check)
        for field in ("group_id", "task_type"):
            check.text(case[field], cp + "." + field)
        check.enum(case["split"], cp + ".split", ("development", "holdout", "calibration"))
        if not isinstance(case["input"], dict) or not case["input"]:
            check.error(cp + ".input", "空でないobjectが必要")
        for identity, seen, name in ((case["group_id"], group_splits, "同一group"),
                                     (json.dumps(case["input"], sort_keys=True, ensure_ascii=False),
                                      input_splits, "同一input")):
            if isinstance(identity, str) and isinstance(case["split"], str):
                if identity in seen and seen[identity] != case["split"]:
                    check.error(cp + ".split", name + "がsplitを跨ぐ")
                seen[identity] = case["split"]
        selected = check.texts(case["metric_ids"], cp + ".metric_ids", minimum=1)
        for mid in selected:
            if mid not in metric_map:
                check.error(cp + ".metric_ids", f"未定義のmetric_id: {mid}")
            used_metrics.add(mid)
        needs_reference = any(metric_map.get(mid, {}).get("requires_reference") is True
                              for mid in selected)
        ref = case["reference"]
        if ref is None:
            if needs_reference:
                check.wait(cp + ".reference", "参照正解が必要")
            continue
        rp = cp + ".reference"
        if not check.obj(ref, rp, ("expected_behavior", "expected_output", "required_facts",
                                   "required_documents", "constraints", "allowed_variations",
                                   "sources", "review")):
            continue
        check.enum(ref["expected_behavior"], rp + ".expected_behavior", ("answer", "refuse", "clarify"))
        for field in ("required_facts", "required_documents", "constraints", "allowed_variations"):
            check.texts(ref[field], rp + "." + field)
        if ref["expected_behavior"] == "answer" and ref["expected_output"] is None and not (
                ref["required_facts"] or ref["required_documents"]):
            check.wait(rp, "期待する出力・事実・資料のいずれかが必要")
        sources = ref["sources"]
        if not isinstance(sources, list):
            check.error(rp + ".sources", "配列が必要")
        elif not sources:
            check.wait(rp + ".sources", "正解の根拠が未確定", carry=True)
        else:
            for j, source in enumerate(sources):
                sp = f"{rp}.sources[{j}]"
                if check.obj(source, sp, ("id", "version", "locator")):
                    for field in ("id", "version", "locator"):
                        check.text(source[field], sp + "." + field)
        check.review(ref["review"], rp + ".review")
    for mid in metric_ids - used_metrics:
        check.wait("cases", f"指標{mid}を適用するケースがない", carry=True)
    return check


def runnable(check, status):
    """実行へ渡せるか。ready宣言の仕様は未確定事項を持ち越せない。"""
    return not check.errors and not check.blocking and (status != "ready" or not check.pending)


def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"JSONキーが重複: {key}")
        result[key] = value
    return result


def load_json(text):
    def invalid(value):
        raise ValueError(f"JSONの非有限数は不可: {value}")
    return json.loads(text, object_pairs_hook=no_duplicates, parse_constant=invalid)


def safe_name(value):
    """ファイル名・フォルダ名にそのまま使える名前か。"""
    return (isinstance(value, str) and bool(value.strip()) and value == value.strip()
            and not value.startswith(".") and not any(c in value for c in "/\\:")
            and all(ord(c) >= 32 and ord(c) != 127 for c in value))


def read_exam(directory):
    """試験フォルダ（または同じ配置の入力写し）の原本を、相対名→生バイトで返す。"""
    raw = {CRITERIA: (directory / CRITERIA).read_bytes()}
    cases = directory / CASES
    if not cases.is_dir():
        raise ValueError(f"{CASES}/ フォルダがない")
    for path in sorted(cases.iterdir()):
        if path.name.startswith("."):
            continue
        if path.suffix != ".json" or not path.is_file():
            raise ValueError(f"{CASES}/ には問題ごとの .json だけを置く: {path.name}")
        raw[f"{CASES}/{path.name}"] = path.read_bytes()
    return raw


def parse_exam(raw):
    """原本から採点基準とケースを読む。ケースはファイル名（=case_id）の昇順。"""
    spec = load_json(raw[CRITERIA].decode("utf-8-sig"))
    cases = []
    for name in sorted(k for k in raw if k.startswith(CASES + "/")):
        try:
            case = load_json(raw[name].decode("utf-8-sig"))
        except ValueError as error:
            raise ValueError(f"{name}: {error}") from error
        case_id = case.get("case_id") if isinstance(case, dict) else None
        if not safe_name(case_id) or name != f"{CASES}/{case_id}.json":
            raise ValueError(f"{name}: ファイル名はcase_idに.jsonを付けたもの"
                             "（case_idは区切り文字・先頭のドット・制御文字を含まない）")
        cases.append(case)
    return spec, cases


def exam_pins(raw):
    """採点基準と問題一式のハッシュ。問題はファイルの列挙順に依らない。"""
    files = {name: hashlib.sha256(data).hexdigest() for name, data in raw.items()
             if name.startswith(CASES + "/")}
    listing = json.dumps(files, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return {CRITERIA: hashlib.sha256(raw[CRITERIA]).hexdigest(),
            CASES: hashlib.sha256(listing.encode("utf-8")).hexdigest()}


def new_folder(root, kind, label=None):
    """runs/ か reports/ の下に、日時（と任意のラベル）の新しいフォルダを作る。"""
    if kind not in (RUNS, REPORTS):
        raise ValueError(f"未知の種類: {kind}")
    if not root.is_dir():
        raise ValueError(f"評価のルートがない: {root}")
    name = datetime.now().strftime("%Y%m%d_%H%M%S")
    if label is not None:
        if not safe_name(label):
            raise ValueError("ラベルは区切り文字・先頭のドット・制御文字を含まない")
        name += "_" + label
    folder = root / kind / name
    folder.parent.mkdir(parents=True, exist_ok=True)
    folder.mkdir()  # 同じ名前があれば失敗させる。上書きしない。
    return folder


def inspect_directory(directory, require_ready=False, require_runnable=False):
    hashes = {}
    try:
        raw = read_exam(directory)
        hashes = exam_pins(raw)
        spec, cases = parse_exam(raw)
        check = validate(spec, cases)
        status = spec.get("status") if isinstance(spec, dict) else None
    except (OSError, UnicodeError, ValueError, RecursionError) as error:
        return {"valid": False, "runnable": False, "ready": False, "errors": [str(error)],
                "pending": [], "sha256": hashes}, 1
    ready = status == "ready" and not check.errors and not check.pending
    can_run = runnable(check, status)
    failed = bool(check.errors or ((require_ready or status == "ready") and not ready)
                  or (require_runnable and not can_run))
    result = {"valid": not check.errors, "runnable": can_run, "ready": ready,
              "errors": check.errors, "pending": check.pending, "case_count": len(cases),
              "sha256": hashes}
    if require_ready and status != "ready":
        result["pending"].append("spec.status: ready宣言が必要（自動昇格しない）")
    return result, int(failed)


def main():
    # Windowsでパイプへ渡す診断JSONもUTF-8に揃える。
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?", default=DEFAULT_ROOT / EXAM,
                        help="試験フォルダ（既定: docs/evals/exam）")
    parser.add_argument("--require-ready", action="store_true")
    parser.add_argument("--require-runnable", action="store_true")
    args = parser.parse_args()
    result, code = inspect_directory(args.directory, args.require_ready, args.require_runnable)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
