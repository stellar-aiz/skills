"""架空記録と独立算定で、報告の分母・退行・欠損・Excel投影を検証する。"""
import copy
import importlib.util
import json
from pathlib import Path
import shutil
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import test_evaluation_conduct
from test_evaluation_conduct import runner, ROOT
from test_evaluation_examify import approved, example, write_exam

SKILL = ROOT / "skills/evaluation/report"
sys.path.insert(0, str(SKILL / "scripts"))
module = importlib.util.spec_from_file_location("evaluation_report", SKILL / "scripts/report.py")
reporter = importlib.util.module_from_spec(module)
module.loader.exec_module(reporter)
sys.path.pop(0)


def fixture(directory, mixed=False, experiment="fixture", trials=2,
            spec_version=None, evaluator_version="fake-v1", dataset_change=False, extra_case=False,
            optional_metric=False, calibration=False, numeric=False, unnamed=False):
    """外部呼出しなしで実行器自身のsnapshot/Journalを使う合成fixture。"""
    design = directory / "design"
    design.mkdir(parents=True)
    spec, original = example("structured-extraction")
    if spec_version is not None:
        spec["spec_version"] = spec_version
    spec["metrics"][0].update(metric_id="exact", evidence=["answer"], grader="code", critical=True)
    if unnamed:
        del spec["metrics"][0]["name"]
    if numeric:
        spec["metrics"][0]["reporting"] = {"label":"正確性", "unit":"スコア", "direction":"higher", "aggregation":"mean", "review_threshold":0.5}
    cases = []
    for i in range(4 if extra_case else 3):
        case = copy.deepcopy(original[0])
        case.update(case_id=f"q{i}", group_id=f"g{i}", split="holdout" if i == 2 else "development",
                    input={"text": f"架空の質問{i}"}, metric_ids=["exact"], task_type="extraction")
        case["reference"]["expected_output"] = f"期待値{i}"
        if dataset_change:
            case["input"]["text"] += "改訂"
        cases.append(case)
    if optional_metric:
        metric = copy.deepcopy(spec["metrics"][0])
        metric.update(metric_id="optional", name="任意適用の指標")
        spec["metrics"].append(metric)
        cases[0]["metric_ids"].append("optional")
    config = {"format_version": 2, "experiment_id": experiment, "trials": trials,
              "variants": [{"variant_id": v, "configuration": {"code_version": "fake-v1",
                  "prompt_version": "fake-v1", "model": None, "parameters": {}, "corpus_version": None,
                  "endpoint": "local"}, "command": ["nonexistent-fake-executable"], "import_file": None,
                  "cost_per_call": 0} for v in ("a", "b")],
              "evaluators": [{"metric_id": "exact", "grader": "code", "version": evaluator_version,
                              "command": ["nonexistent-fake-evaluator"], "cost_per_call": 0}],
              "limits": {"timeout_seconds": 30, "max_attempts": 1, "max_calls": 100, "max_estimated_cost": 0}}
    if optional_metric:
        evaluator = copy.deepcopy(config["evaluators"][0])
        evaluator["metric_id"] = "optional"
        config["evaluators"].append(evaluator)
    all_cases = copy.deepcopy(cases)
    if calibration:
        cal = copy.deepcopy(cases[0])
        cal.update(case_id="cal", group_id="cal", split="calibration", input={"text": "校正用の別入力"})
        all_cases.append(cal)
    write_exam(design, spec, all_cases)
    runner.write(directory / "config.json", config)
    prepared = runner.prepare(design, directory / "config.json")
    output = directory / "output"
    output.mkdir()
    snap = runner.snapshot(prepared)
    runner.write(output / "manifest.json", {"format_version": 2, "experiment_id": experiment,
        "pins": snap["pins"], "config": config, "spec_version": spec["spec_version"],
        "dataset_version": spec["dataset_version"], "environment": {"os": "synthetic-Windows"}})
    save_snapshot(output, "initial", snap, prepared["raw_inputs"])
    journal = runner.Journal(output)
    journal.append("batch", "initial", snap)
    for variant in config["variants"]:
        for i, case in enumerate(cases):
            for trial in range(1, trials + 1):
                keys = runner.base_key(config, case, variant, trial)
                rid = runner.digest(keys)
                index = i * trials + trial - 1
                decision = (["pass", "pass", "pass", "pass", "fail", "fail"] if variant["variant_id"] == "a"
                            else ["fail", "fail", "pass", "pass", "pass", "pass"])[index % 6]
                status, run_status = "completed", "completed"
                if mixed and variant["variant_id"] == "b":
                    decision, status, run_status = [
                        ("fail", "completed", "completed"), ("pass", "completed", "completed"),
                        ("unknown", "pending_review", "completed"), ("not_applicable", "completed", "completed"),
                        ("unknown", "unavailable", "error"), ("unknown", "interrupted", "completed")][index]
                run = dict(keys, run_id=rid, session_id=runner.digest([rid, "session"]),
                           status=run_status, output=f"架空の回答{index}", reason="fixture",
                           evidence={"answer": "fixture"}, recorded_at="2026-01-01T00:00:00Z", source="import")
                journal.append("run", rid, run)
                score = dict(keys, run_id=rid, batch_id="initial", metric_id="exact", decision=decision,
                             value=int(decision == "pass"), reason="架空の採点理由", status=status, evidence={"test": True},
                             evaluator=reporter.evaluator_identity(snap, "exact"), recorded_at="2026-01-01T00:00:01Z")
                journal.append("score", runner.digest(["initial", rid, "exact"]), score)
    journal.project()
    return output


def build_cli(config, root, script=SKILL / "scripts/report.py", label=None):
    """報告設定の内容をCLIの引数にして build する。作られたレポートフォルダも返す。"""
    root.mkdir(parents=True, exist_ok=True)
    specs = {s["label"]: f"{s['label']}={s['variant_id']}@{s['path']}#{s['batch_id']}" for s in config["sources"]}
    args = ["--baseline", specs[config["baseline"]]]
    for name, spec in specs.items():
        if name != config["baseline"]:
            args += ["--with", spec]
    for metric, name in config.get("metric_names", {}).items():
        args += ["--metric-name", f"{metric}={name}"]
    if label:
        args += ["--label", label]
    process = subprocess.run([sys.executable, str(script), "build", "--root", str(root), *args],
                             capture_output=True, timeout=60)
    folder = Path(json.loads(process.stdout)["output"]) if process.returncode == 0 else None
    return process, folder


def save_snapshot(output, batch, snap, raw):
    folder = output / "inputs"
    folder.mkdir(exist_ok=True)
    runner.write(folder / (runner.digest(batch) + ".json"), snap)
    raw_dir = folder / runner.digest(batch)
    raw_dir.mkdir(exist_ok=True)
    for name, value in raw.items():
        (raw_dir / name).parent.mkdir(parents=True, exist_ok=True)
        (raw_dir / name).write_bytes(value)


def rewrite_events(output, transform):
    events = runner.lines(output / "events.jsonl")
    events = transform(events)
    previous = None
    for event in events:
        event["previous"] = previous
        event["sha256"] = runner.digest({k: v for k, v in event.items() if k != "sha256"})
        previous = event["sha256"]
    (output / "events.jsonl").write_bytes(b"".join(runner.encoded(e) + b"\n" for e in events))


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.output = fixture(self.root / "fixture")
        self.config = {"format_version": 2, "baseline": "基準", "sources": [
            {"label": label, "path": str(self.output), "batch_id": "initial", "variant_id": v}
            for label, v in (("基準", "a"), ("候補", "b"))]}

    def build(self):
        return reporter.build(self.config, self.root)

    def test_equal_average_has_critical_regression(self):
        result = self.build()
        self.assertEqual([s["totals"]["pass"] for s in result["summaries"]], [4, 4])
        case = next(c for c in result["cases"] if c["source"] == "候補" and c["case_id"] == "q0")
        self.assertEqual((case["change"], case["delta_pass_rate"], case["critical"]), ("悪化", -1, True))
        self.assertEqual(case["outputs"], ["架空の回答0", "架空の回答1"])
        self.assertEqual(case["baseline_outputs"], ["架空の回答0", "架空の回答1"])
        self.assertEqual(len(case["run_ids"]), 2)
        self.assertTrue(all(s["decision"] == "判断保留" for s in result["summaries"]))

    def test_missing_unknown_na_and_denominators(self):
        other = fixture(self.root / "mixed", mixed=True)
        self.config["sources"][1]["path"] = str(other)
        result = self.build()
        current = result["summaries"][1]
        self.assertEqual({k: current["totals"][k] for k in ("pass", "fail", "unknown", "not_applicable")},
                         {"pass": 1, "fail": 1, "unknown": 3, "not_applicable": 1})
        self.assertEqual(current["totals"]["conservative_pass_rate"], 1 / 5)
        self.assertEqual(current["totals"]["judged_pass_rate"], 1 / 2)
        self.assertEqual(current["totals"]["judge_coverage"], 2 / 5)
        self.assertEqual(current["run_completion_rate"], 5 / 6)
        self.assertEqual(current["totals"]["score_status"]["pending_review"], 1)
        self.assertEqual(current["totals"]["score_status"]["interrupted"], 1)
        case = next(c for c in result["cases"] if c["source"] == "候補" and c["case_id"] == "q0")
        self.assertEqual(case["pass_stddev_population"], 0.5)

    def test_missing_records_and_projection_not_authoritative(self):
        events = runner.lines(self.output / "events.jsonl")
        rid = next(e["key"] for e in events if e["kind"] == "run")
        rewrite_events(self.output, lambda es: [e for e in es if not
                       (e["kind"] == "run" and e["key"] == rid or
                        e["kind"] == "score" and e["data"]["run_id"] == rid)])
        (self.output / "scores.jsonl").write_text("broken projection", encoding="utf-8")
        (self.output / "answers.jsonl").unlink()
        result = self.build()
        self.assertEqual(result["summaries"][0]["run_status"]["not_run"], 1)
        self.assertEqual(result["summaries"][0]["totals"]["score_status"]["not_scored"], 1)

    def test_per_case_metric_expectations_and_calibration_exclusion(self):
        other = fixture(self.root / "optional", optional_metric=True, calibration=True)
        self.config["sources"] = [dict(self.config["sources"][0], path=str(other))]
        result = self.build()
        self.assertEqual(result["summaries"][0]["run_expected"], 6)
        self.assertEqual(result["summaries"][0]["totals"]["expected"], 8)
        self.assertEqual(result["summaries"][0]["totals"]["unknown"], 2)
        self.assertEqual({r["case_id"] for r in result["records"]}, {"q0", "q1", "q2"})
        self.assertEqual(len([r for r in result["records"] if r["metric_id"] == "optional"]), 2)

    def test_partial_rescore_does_not_fill_from_initial(self):
        journal = runner.Journal(self.output)
        snap = journal.batches["initial"]
        raw_dir = self.output / "inputs" / runner.digest("initial")
        save_snapshot(self.output, "second", snap, {p.relative_to(raw_dir).as_posix(): p.read_bytes()
                                                    for p in raw_dir.rglob("*") if p.is_file()})
        journal.append("batch", "second", snap)
        score = copy.deepcopy(next(iter(journal.scores.values())))
        score["batch_id"] = "second"
        journal.append("score", runner.digest(["second", score["run_id"], score["metric_id"]]), score)
        self.config["sources"][0]["batch_id"] = "second"
        self.assertEqual(self.build()["summaries"][0]["totals"]["score_status"]["not_scored"], 5)

    def test_measurement_units_scope_and_missing(self):
        def mutate(events):
            n = 0
            for event in events:
                if event["kind"] == "run" and event["data"]["variant_id"] == "a":
                    if n < 3:
                        event["data"]["evidence"]["operations"] = {
                            "latency": {"value": [10, 20, 3][n], "unit": "ms" if n < 2 else "s", "scope": "target"},
                            "cost": {"value": [1, 2, 3][n], "unit": "USD", "scope": "generation" if n < 2 else "all"}}
                    n += 1
            return events
        rewrite_events(self.output, mutate)
        ops = self.build()["summaries"][0]["operations"]
        self.assertEqual(ops["latency"]["missing"], 3)
        self.assertEqual(ops["latency"]["observed"], 3)
        self.assertEqual(len(ops["latency"]["groups"]), 2)
        self.assertEqual(ops["latency"]["groups"][0]["mean"], 15)
        self.assertEqual(len(ops["cost"]["groups"]), 2)

    def test_different_trials_not_ranked(self):
        other = fixture(self.root / "other", experiment="other", trials=1)
        self.config["sources"][1]["path"] = str(other)
        result = self.build()
        self.assertIn("trials", result["summaries"][1]["mismatches"])
        self.assertTrue(all(c["change"] == "比較不可" and c["delta_pass_rate"] is None
                            for c in result["cases"] if c["source"] == "候補"))

    def test_different_experiment_id_can_compare(self):
        other = fixture(self.root / "other", experiment="other")
        self.config["sources"][1]["path"] = str(other)
        self.assertTrue(self.build()["summaries"][1]["comparable"])

    def test_dataset_and_spec_hash_changes_block_comparison(self):
        for name, options, mismatch in (("spec", {"spec_version": "synthetic-v2"}, "spec_sha256"),
                                       ("dataset", {"dataset_change": True}, "dataset_sha256"),
                                       ("cases", {"extra_case": True}, "cases"),
                                       ("evaluator", {"evaluator_version": "fake-v2"}, "evaluators")):
            with self.subTest(name=name):
                other = fixture(self.root / name, **options)
                self.config["sources"][1]["path"] = str(other)
                result = self.build()
                self.assertIn(mismatch, result["summaries"][1]["mismatches"])
                self.assertTrue(all(c["change"] == "比較不可" for c in result["cases"] if c["source"] == "候補"))

    def test_evaluator_definition_and_paths_are_conservative(self):
        source = reporter.load_source(self.config["sources"][0], self.root)
        other = copy.deepcopy(source)
        other["snapshot"]["config"]["evaluators"][0]["version"] = "different"
        self.assertNotEqual(reporter.conditions(source)["evaluator_hashes"],
                            reporter.conditions(other)["evaluator_hashes"])

    def test_zero_denominator_not_zero_score(self):
        rows = [{"decision": "not_applicable", "score_status": "completed"}]
        totals = reporter.distribution(rows)
        self.assertIsNone(totals["conservative_pass_rate"])
        self.assertIsNone(totals["judged_pass_rate"])

    def test_corrupted_chain_rejected(self):
        path = self.output / "events.jsonl"
        path.write_bytes(path.read_bytes().replace("架空の回答0".encode(), b"corrupt", 1))
        with self.assertRaisesRegex(ValueError, "連鎖"):
            self.build()

    def test_corrupted_input_rejected(self):
        path = self.output / "inputs" / runner.digest("initial") / "cases" / "q0.json"
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "hash"):
            self.build()

    def test_duplicate_and_unknown_record_rejected(self):
        rewrite_events(self.output, lambda es: es + [copy.deepcopy(next(e for e in es if e["kind"] == "run"))])
        with self.assertRaisesRegex(ValueError, "重複"):
            self.build()

    def test_unknown_run_rejected(self):
        def mutate(events):
            for e in events:
                if e["kind"] == "run":
                    e["data"]["case_id"] = "unknown"
                    break
            return events
        rewrite_events(self.output, mutate)
        with self.assertRaisesRegex(ValueError, "run"):
            self.build()

    def test_busy_lock_rejected(self):
        (self.output / ".lock").touch()
        with self.assertRaisesRegex(ValueError, "lock"):
            self.build()

    def test_baseline_batch_and_duplicate_labels_required(self):
        for config in (dict(self.config, baseline="missing"),
                       dict(self.config, sources=[self.config["sources"][0]] * 2)):
            with self.assertRaises(ValueError):
                reporter.build(config, self.root)
        self.config["sources"][0]["batch_id"] = "latest"
        with self.assertRaisesRegex(ValueError, "batch"):
            self.build()

    def test_reproducible_and_read_only_no_external_calls(self):
        before = {p: p.read_bytes() for p in self.output.rglob("*") if p.is_file()}
        with patch("subprocess.Popen", side_effect=AssertionError("外部呼出し禁止")):
            self.assertEqual(reporter.encoded(self.build()), reporter.encoded(self.build()))
        self.assertEqual(before, {p: p.read_bytes() for p in self.output.rglob("*") if p.is_file()})

    def test_cli_standalone_and_excel_readback(self):
        standalone = self.root / "standalone"
        shutil.copytree(SKILL, standalone)
        result, output = build_cli(self.config, self.root / "evals", standalone / "scripts/report.py")
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        self.assertEqual(reporter.read(output / "report.json"), self.build())
        ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        with ZipFile(output / "report.xlsx") as archive:
            book = ET.fromstring(archive.read("xl/workbook.xml"))
            self.assertEqual([s.attrib["name"] for s in book.findall("s:sheets/s:sheet", ns)],
                             ["Output_Summary", "Output_Comparison", "Calc", "Raw Data"])
            sheet = ET.fromstring(archive.read("xl/worksheets/sheet1.xml"))
            cells = {c.attrib["r"]: c for c in sheet.findall(".//s:c", ns)}
            self.assertAlmostEqual(float(cells["C6"].find("s:v", ns).text), 4/6)
            self.assertAlmostEqual(float(cells["D6"].find("s:v", ns).text), 4/6)
            self.assertEqual(cells["D7"].find("s:v", ns).text, None)
            self.assertIsNotNone(sheet.find("s:sheetViews/s:sheetView/s:pane", ns))
            self.assertIsNotNone(cells["C6"].find("s:f", ns))
            names = [s.attrib["name"] for s in book.findall("s:sheets/s:sheet", ns)]
            formula_count = 0
            for index, name in enumerate(names, 1):
                current = ET.fromstring(archive.read(f"xl/worksheets/sheet{index}.xml"))
                formulas = current.findall(".//s:f", ns)
                formula_count += len(formulas)
                if name == "Raw Data":
                    self.assertEqual(formulas, [], name)
                for formula in formulas:
                    for target in re.findall(r"'([^']+)'!", formula.text):
                        self.assertGreater(names.index(target), index - 1, (name, formula.text))
            self.assertGreater(formula_count, 0)
            self.assertEqual(book.find("s:calcPr", ns).attrib["calcMode"], "auto")
        before = (output / "report.json").read_bytes()
        again, other = build_cli(self.config, self.root / "evals", standalone / "scripts/report.py", "again")
        self.assertEqual(again.returncode, 0, again.stderr.decode())
        self.assertNotEqual(other, output)
        self.assertEqual((output / "report.json").read_bytes(), before)
        self.assertEqual(reporter.read(other / "config.json")["baseline"], "基準")

    def test_long_unicode_and_formula_injection_preserved(self):
        result = self.build()
        text = "=HYPERLINK(\"https://example.invalid\")" + "😀日本語" * 10000
        result["records"][0]["output"] = text
        target = self.root / "long.xlsx"
        reporter.export_workbook(result, target)
        ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        with ZipFile(target) as archive:
            sheet = ET.fromstring(archive.read("xl/worksheets/sheet4.xml"))
            texts = []
            for row in sheet.findall("s:sheetData/s:row", ns):
                cells = {c.attrib["r"][0]: c for c in row.findall("s:c", ns)}
                if "F" in cells and cells["F"].find("s:is/s:t", ns).text == "output":
                    value = cells["H"].find("s:is/s:t", ns).text
                    if value.startswith("=HYPERLINK") or texts and len("".join(texts)) < len(text):
                        texts.append(value)
            self.assertEqual("".join(texts), text)
            self.assertIsNone(sheet.find(".//s:f", ns))

    def test_template_groups_outputs_and_scores_without_duplicate_answers(self):
        result = self.build()
        target = self.root / "dashboard.xlsx"
        reporter.export_workbook(result, target)
        ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        with ZipFile(target) as archive:
            case = ET.fromstring(archive.read("xl/worksheets/sheet2.xml"))
            cells = {c.attrib["r"]: c for c in case.findall(".//s:c", ns)}
            self.assertEqual(cells["D6"].find("s:v", ns).text, "架空の回答0")
            self.assertEqual(cells["E6"].find("s:v", ns).text, "1")
            self.assertNotIn("F5",cells)
            self.assertNotIn("F6",cells)
            self.assertEqual(cells["G6"].find("s:v", ns).text, "架空の回答0")
            self.assertEqual(cells["H6"].find("s:v", ns).text, "0")
            self.assertEqual(case.find("s:autoFilter",ns).attrib["ref"],"A5:H11")
            self.assertEqual(len(case.findall("s:sheetData/s:row",ns)),10)
            rules = [x.text for x in case.findall("s:conditionalFormatting/s:cfRule/s:formula",ns)]
            self.assertTrue(any("H6<E6" in x for x in rules))
            self.assertTrue(all("#REF!" not in x for x in rules))
            fact = ET.fromstring(archive.read("xl/worksheets/sheet4.xml"))
            self.assertEqual(fact.find("s:autoFilter", ns).attrib["ref"], "A5:R17")

    def test_single_source_displays_one_output_and_score_block(self):
        self.config["sources"] = self.config["sources"][:1]
        target = self.root / "single.xlsx"
        reporter.export_workbook(self.build(), target)
        ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        with ZipFile(target) as archive:
            book = ET.fromstring(archive.read("xl/workbook.xml"))
            self.assertEqual([s.attrib["name"] for s in book.findall("s:sheets/s:sheet", ns)], ["Output_Summary", "Output_Comparison", "Calc", "Raw Data"])
            comparison = ET.fromstring(archive.read("xl/worksheets/sheet2.xml"))
            self.assertEqual(comparison.find("s:autoFilter",ns).attrib["ref"],"A5:E11")
            self.assertEqual(comparison.findall("s:conditionalFormatting",ns),[])

    def test_multiple_metrics_do_not_double_case_counts_or_answers(self):
        # 表示用の合成記録に、同じケースを評価する2つ目の項目を追加する。
        result = self.build()
        extra = copy.deepcopy(result["records"])
        for row in extra:
            row["metric_id"] = "second"
        result["records"].extend(extra)
        extra_cases = copy.deepcopy(result["cases"])
        for row in extra_cases:
            row["metric_id"] = "second"
        result["cases"].extend(extra_cases)
        for source in result["sources"]:
            metric = copy.deepcopy(source["conditions"]["metrics"][0])
            metric.update(metric_id="second",purpose="合成の別評価項目")
            source["conditions"]["metrics"].append(metric)
        target = self.root / "two-metrics.xlsx"
        reporter.export_workbook(result, target)
        ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        with ZipFile(target) as archive:
            main = ET.fromstring(archive.read("xl/worksheets/sheet1.xml"))
            cells = {c.attrib["r"]: c for c in main.findall(".//s:c", ns)}
            self.assertAlmostEqual(float(cells["D6"].find("s:v", ns).text),4/6)
            self.assertAlmostEqual(float(cells["D7"].find("s:v", ns).text),4/6)
            answer = ET.fromstring(archive.read("xl/worksheets/sheet2.xml"))
            self.assertEqual(answer.find("s:autoFilter",ns).attrib["ref"],"A5:J11")
            self.assertIsNone(answer.find(".//s:c[@r='G5']",ns))
            self.assertIsNone(answer.find(".//s:c[@r='G6']",ns))

    def test_numeric_means_change_even_when_both_pass_rates_are_equal(self):
        other=fixture(self.root/"numeric",numeric=True)
        for source in self.config["sources"]:
            source["path"]=str(other)
        def mutate(events):
            for event in events:
                if event["kind"]=="score":
                    event["data"].update(decision="pass",value=0.75 if event["data"]["variant_id"]=="a" else 0.5)
            return events
        rewrite_events(other,mutate)
        result=self.build()
        candidate=next(c for c in result["cases"] if c["source"]=="候補")
        self.assertEqual(candidate["delta_pass_rate"],0)
        self.assertEqual(candidate["delta_score"],-0.25)
        self.assertEqual(candidate["change"],"悪化")
        metric=reporter.load_source(self.config["sources"][0],self.root)["snapshot"]["spec"]["metrics"][0]
        rows=[r for r in result["records"] if r["source"]=="候補"]
        self.assertEqual(reporter.numeric_statistics(rows,metric)["mean"],0.5)
        rows[0]["score_status"]="pending_review"
        stats=reporter.numeric_statistics(rows,metric)
        self.assertIsNone(stats["mean"])
        self.assertEqual(stats["missing"],1)
        rows[0]["score_status"]="completed"
        target=self.root/"numeric.xlsx"
        reporter.export_workbook(result,target)
        ns={"s":"http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        with ZipFile(target) as z:
            main=ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
            cell=main.find(".//s:c[@r='D6']/s:v",ns)
            self.assertEqual(float(cell.text),0.5)

    def test_numeric_lower_direction_and_non_numeric_values(self):
        metric={"reporting":{"label":"誤り数","unit":"件","direction":"lower","aggregation":"mean","review_threshold":1}}
        rows=[{"run_status":"completed","score_status":"completed","decision":"pass","value":v} for v in (0,2)]
        stats=reporter.numeric_statistics(rows,metric)
        self.assertEqual(stats["mean"],1)
        self.assertEqual(stats["review_count"],1)
        for v in (True,"0.5",None):
            rows[0]["value"]=v
            self.assertIsNone(reporter.numeric_statistics(rows,metric)["mean"])


NS = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def sheet_cells(path, index):
    """表示文字列・数値をセル番地で引く。行の高さも返す。"""
    with ZipFile(path) as archive:
        sheet = ET.fromstring(archive.read(f"xl/worksheets/sheet{index}.xml"))
    values = {}
    for cell in sheet.findall(".//s:c", NS):
        node = cell.find("s:is/s:t", NS)
        node = cell.find("s:v", NS) if node is None else node
        values[cell.attrib["r"]] = None if node is None else node.text
    heights = {int(r.attrib["r"]): float(r.attrib["ht"]) for r in sheet.findall("s:sheetData/s:row", NS)}
    return values, heights


class MetricNameTests(unittest.TestCase):
    """指標の表示名を仕様・報告設定から解決し、説明文を見出しに使わない。"""
    NAME = "抽出値の完全一致"
    PURPOSE = "領収書の発行日と税込合計を正しく抽出できるか。"

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def config(self, output, **extra):
        return {"format_version": 2, "baseline": "基準", "sources": [
            {"label": label, "path": str(output), "batch_id": "initial", "variant_id": v}
            for label, v in (("基準", "a"), ("候補", "b"))], **extra}

    def workbook(self, report, names=None, name="report.xlsx"):
        target = self.root / name
        reporter.export_workbook(report, target, names)
        return target

    def edit_metrics(self, report, change):
        for source in report["sources"]:
            change(source["conditions"]["metrics"])
        return report

    def test_display_name_replaces_purpose_in_every_sheet(self):
        output = fixture(self.root / "named")
        target = self.workbook(reporter.build(self.config(output), self.root))
        summary, _ = sheet_cells(target, 1)
        self.assertEqual(summary["A6"], self.NAME + "：合格率")
        self.assertNotIn(self.PURPOSE, summary.values())
        comparison, _ = sheet_cells(target, 2)
        self.assertEqual((comparison["D4"], comparison["G4"]), ("基準", "候補"))
        self.assertEqual((comparison["E5"], comparison["H5"]), (self.NAME + "（合格=1）",) * 2)
        self.assertFalse(any(self.PURPOSE in (v or "") for v in comparison.values()))
        calc, _ = sheet_cells(target, 3)
        row = next(int(k[1:]) for k, v in calc.items() if k[0] == "A" and v == self.NAME)
        self.assertEqual((calc[f"F{row}"], calc[f"G{row}"]), ("=exact", self.PURPOSE))
        self.assertEqual(next(k for k, v in calc.items() if v == "指標ID"), f"F{row - 1}")

    def test_unnamed_spec_falls_back_to_metric_id(self):
        output = fixture(self.root / "unnamed", unnamed=True)
        summary, _ = sheet_cells(self.workbook(reporter.build(self.config(output), self.root)), 1)
        self.assertEqual(summary["A6"], "exact：合格率")
        self.assertAlmostEqual(float(summary["C6"]), 4 / 6)

    def test_name_takes_precedence_over_reporting_label(self):
        report = reporter.build(self.config(fixture(self.root / "fixture")), self.root)
        label = {"label": "旧来の名前", "unit": "スコア", "direction": "higher",
                 "aggregation": "mean", "review_threshold": None}
        self.edit_metrics(report, lambda ms: ms[0].update(reporting=label))
        summary, _ = sheet_cells(self.workbook(report, name="both.xlsx"), 1)
        self.assertEqual(summary["A6"], self.NAME)
        self.edit_metrics(report, lambda ms: ms[0].pop("name"))
        summary, _ = sheet_cells(self.workbook(report, name="label.xlsx"), 1)
        self.assertEqual(summary["A6"], "旧来の名前")

    def run_cli(self, config):
        process, self.out = build_cli(config, self.root / "evals")
        return process

    def test_report_config_names_fill_saved_runs_without_changing_results(self):
        unnamed = fixture(self.root / "unnamed", unnamed=True)
        before = {p: p.read_bytes() for p in unnamed.rglob("*") if p.is_file()}
        process = self.run_cli(self.config(unnamed, metric_names={"exact": "報告時の名前"}))
        self.assertEqual(process.returncode, 0, process.stderr.decode())
        self.assertEqual(reporter.read(self.out / "report.json"), reporter.build(self.config(unnamed), self.root))
        summary, _ = sheet_cells(self.out / "report.xlsx", 1)
        self.assertEqual(summary["A6"], "報告時の名前：合格率")
        self.assertEqual(before, {p: p.read_bytes() for p in unnamed.rglob("*") if p.is_file()})

    def test_report_config_names_do_not_override_spec_name(self):
        named = reporter.build(self.config(fixture(self.root / "named")), self.root)
        summary, _ = sheet_cells(self.workbook(named, {"exact": "報告時の名前"}), 1)
        self.assertEqual(summary["A6"], self.NAME + "：合格率")

    def test_invalid_report_config_names_rejected(self):
        output = fixture(self.root / "fixture")
        for names in ({"missing": "名前"}, {"exact": "名" * 21}, {"exact": "二行の\n名前"}, {"exact": " "}, ["exact"]):
            with self.subTest(names=names), self.assertRaisesRegex(ValueError, "metric_names"):
                reporter.build(self.config(output, metric_names=names), self.root)
        self.assertEqual(self.run_cli(self.config(output, metric_names={"missing": "名前"})).returncode, 1)

    def test_colliding_display_names_keep_metric_ids(self):
        report = reporter.build(self.config(fixture(self.root / "fixture")), self.root)
        extra = copy.deepcopy(report["records"])
        for row in extra:
            row["metric_id"] = "second"
        report["records"].extend(extra)
        self.edit_metrics(report, lambda ms: ms.append(dict(copy.deepcopy(ms[0]), metric_id="second")))
        summary, _ = sheet_cells(self.workbook(report), 1)
        self.assertEqual((summary["A6"], summary["A7"]),
                         (self.NAME + "（exact）：合格率", self.NAME + "（second）：合格率"))

    def test_long_name_header_grows_instead_of_clipping(self):
        report = reporter.build(self.config(fixture(self.root / "fixture")), self.root)
        self.edit_metrics(report, lambda ms: ms[0].update(name="名" * 20))
        _, heights = sheet_cells(self.workbook(report), 2)
        self.assertGreater(heights[5], 30)

    def test_adding_name_still_blocks_comparison_with_unnamed_runs(self):
        named, unnamed = fixture(self.root / "named"), fixture(self.root / "unnamed", unnamed=True)
        config = self.config(named)
        config["sources"][1]["path"] = str(unnamed)
        summary = reporter.build(config, self.root)["summaries"][1]
        self.assertFalse(summary["comparable"])
        self.assertIn("spec_sha256", summary["mismatches"])


class ProvisionalReportTests(unittest.TestCase):
    """実行器で暫定実行・確定評価への引上げを行い、報告の暫定表示を確認する。"""
    # 実行側テストのfixture準備だけを借りる。実行側のテスト自体は再実行しない。
    base = test_evaluation_conduct.ConductTests
    setUp, command, save, prepared, execute, make_provisional = (
        base.setUp, base.command, base.save, base.prepared, base.execute, base.make_provisional)
    NOTICE = "仕様確定前の暫定結果"

    def report(self, output, batch="initial"):
        config = {"format_version": 2, "baseline": "基準", "sources": [
            {"label": label, "path": str(output), "batch_id": batch, "variant_id": v}
            for label, v in (("基準", "a"), ("候補", "b"))]}
        return reporter.build(config, self.root)

    def confirm_spec(self):
        self.spec.update(status="ready", spec_version=self.spec["spec_version"] + "-confirmed",
                         objective=dict(self.spec["objective"], owner="架空の確認担当"),
                         review=approved())
        self.config["evaluators"][0]["version"] = "confirmed"

    def test_report_reads_run_whose_evaluator_script_is_a_symlink(self):
        link = self.root / "link-adapter.py"
        try:
            link.symlink_to(self.adapter)
        except OSError:
            self.skipTest("この環境ではsymlinkを作れない")
        self.config["evaluators"][0]["command"][1] = str(link)
        self.save()
        self.execute()
        self.assertEqual(len(self.report(self.output)["summaries"]), 2)

    def test_provisional_and_ready_runs_are_marked_in_every_report_output(self):
        self.make_provisional()
        self.execute()
        self.assertEqual([s["provisional"] for s in self.report(self.output)["summaries"]], [True, True])
        process, target = build_cli({"format_version": 2, "baseline": "基準", "sources": [
            {"label": "基準", "path": str(self.output), "batch_id": "initial", "variant_id": "a"}]}, self.root / "evals")
        self.assertEqual(process.returncode, 0, process.stderr.decode())
        self.assertIn(self.NOTICE + "：基準", (target / "report.md").read_text(encoding="utf-8"))
        with ZipFile(target / "report.xlsx") as archive:
            self.assertIn(self.NOTICE, archive.read("xl/worksheets/sheet1.xml").decode("utf-8"))
        ready = self.root / "ready-output"
        self.base.setUp(self)
        runner.execute(self.prepared(), ready)
        result = self.report(ready)
        self.assertEqual([s["provisional"] for s in result["summaries"]], [False, False])
        self.assertNotIn(self.NOTICE, reporter.markdown(result))

    def test_rescored_ready_batch_is_not_provisional_alongside_draft_history(self):
        self.spec["metrics"][0]["requires_reference"] = False
        for case in self.cases:
            case["reference"] = None
        self.spec.update(status="draft", review={"status": "pending", "by": None, "evidence": None})
        self.execute()
        self.confirm_spec()
        self.assertTrue(self.execute("confirmed", True)["complete"])
        self.assertEqual({s["provisional"] for s in self.report(self.output, "confirmed")["summaries"]}, {False})
        self.assertEqual({s["provisional"] for s in self.report(self.output)["summaries"]}, {True})

    def test_approved_reference_needs_new_run_with_imported_answers(self):
        self.make_provisional()
        self.execute()
        for case in self.cases:
            case["reference"].update(review=approved(), sources=[
                {"id": "fixture", "version": "1", "locator": "架空データ"}])
        self.confirm_spec()
        with self.assertRaisesRegex(ValueError, "問題"):
            self.execute("confirmed", True)
        runs = runner.lines(self.output / "answers.jsonl")
        for variant in self.config["variants"]:
            source = self.root / f"import-{variant['variant_id']}.jsonl"
            source.write_bytes(b"".join(runner.encoded({k: r[k] for k in (
                "case_id", "trial_id", "status", "output", "evidence")}) + b"\n"
                for r in runs if r["variant_id"] == variant["variant_id"]))
            variant.update(command=None, import_file=source.name)
        confirmed = self.root / "confirmed-output"
        self.assertTrue(runner.execute(self.prepared(), confirmed)["complete"])
        self.assertEqual({s["provisional"] for s in self.report(confirmed)["summaries"]}, {False})



V1_RUN = ROOT / "scripts/tests/fixtures/evaluation-v1-run"


class LayoutAndCompatibilityTests(unittest.TestCase):
    """docs/evals の置き場所での通し実行と、版1の記録の読み込み。"""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_version1_records_still_produce_the_same_report(self):
        config = {"format_version": 2, "baseline": "初回a", "sources": [
            {"label": label, "path": str(V1_RUN / "run"), "batch_id": batch, "variant_id": v}
            for label, batch, v in (("初回a", "initial", "a"), ("初回b", "initial", "b"),
                                    ("再採点b", "rescore-1", "b"))]}
        result = reporter.build(config, self.root)
        expected = reporter.read(V1_RUN / "expected-report.json")
        for key in ("format_version", "baseline", "summaries", "aggregates", "cases", "review", "records"):
            self.assertEqual(result[key], expected[key], key)

    def test_version1_and_version2_side_by_side_are_not_comparable(self):
        current = fixture(self.root / "v2")
        config = {"format_version": 2, "baseline": "版1", "sources": [
            {"label": "版1", "path": str(V1_RUN / "run"), "batch_id": "initial", "variant_id": "a"},
            {"label": "版2", "path": str(current), "batch_id": "initial", "variant_id": "a"}]}
        summary = reporter.build(config, self.root)["summaries"][1]
        self.assertFalse(summary["comparable"])
        self.assertIn("spec_sha256", summary["mismatches"])

    def cli(self, script, *args, cwd):
        process = subprocess.run([sys.executable, str(script), *map(str, args)], cwd=cwd,
                                 capture_output=True, timeout=60)
        return process.returncode, process.stdout.decode("utf-8"), process.stderr.decode("utf-8")

    def test_runs_from_different_dates_compare_through_docs_evals(self):
        project = self.root / "project"
        evals = project / "docs" / "evals"
        spec, original = example("structured-extraction")
        spec["metrics"][0].update(metric_id="exact", evidence=["answer"], grader="code")
        cases = []
        for i in range(2):
            case = copy.deepcopy(original[0])
            case.update(case_id=f"q{i}", group_id=f"g{i}", split="development",
                        input={"text": f"架空の質問{i}"}, metric_ids=["exact"])
            case["reference"]["expected_output"] = f"架空の質問{i}"
            cases.append(case)
        write_exam(evals / "exam", spec, cases)
        (evals / "adapters").mkdir()
        shutil.copyfile(ROOT / "scripts/tests/fixtures/evaluation-conduct-adapter.py", evals / "adapters" / "app.py")
        command = [sys.executable, "adapters/app.py", "ok"]
        config = {"format_version": 2, "experiment_id": "layout", "trials": 1,
                  "variants": [{"variant_id": "a", "configuration": {"code_version": "v1", "prompt_version": "v1",
                                "model": None, "parameters": {}, "corpus_version": None, "endpoint": "local"},
                                "command": command, "import_file": None, "cost_per_call": 0}],
                  "evaluators": [{"metric_id": "exact", "grader": "code", "version": "v1",
                                  "command": command, "cost_per_call": 0}],
                  "limits": {"timeout_seconds": 30, "max_attempts": 1, "max_calls": 100, "max_estimated_cost": 0}}
        runner.write(evals / "config.json", {k: v for k, v in config.items() if k != "experiment_id"})
        conduct = ROOT / "skills/evaluation/conduct/scripts/execute.py"
        names = []
        for label in ("first", "second", "edited"):
            if label == "edited":
                cases[0]["input"]["text"] += "（直した）"
                write_exam(evals / "exam", spec, cases)
            code, out, _ = self.cli(conduct, "run", "--label", label, cwd=project)
            self.assertEqual(code, 0, out)
            names.append(Path(json.loads(out)["run_dir"]).name)
        report = ROOT / "skills/evaluation/report/scripts/report.py"
        code, out, err = self.cli(report, "build", "--label", "compare", "--baseline", f"初回=a@{names[0]}",
                                  "--with", f"後日=a@{names[1]}", "--with", f"問題を直した後=a@{names[2]}", cwd=project)
        self.assertEqual(code, 0, err)
        folder = project / json.loads(out)["output"]
        self.assertRegex(folder.name, r"^\d{8}_\d{6}_compare$")
        self.assertEqual(folder.parent, evals / "reports")
        self.assertEqual({p.name for p in folder.iterdir()},
                         {"config.json", "report.json", "report.md", "report.xlsx"})
        self.assertEqual([s["run"] for s in reporter.read(folder / "config.json")["sources"]], names)
        summaries = reporter.read(folder / "report.json")["summaries"]
        self.assertEqual([s["comparable"] for s in summaries], [True, True, False])
        self.assertIn("dataset_sha256", summaries[2]["mismatches"])
        code, _, err = self.cli(report, "build", "--baseline", "a@missing-run", cwd=project)
        self.assertEqual(code, 1)
        self.assertEqual(len(list((evals / "reports").iterdir())), 1)  # 失敗したら空のフォルダを残さない

if __name__ == "__main__":
    unittest.main()
