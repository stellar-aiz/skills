"""架空データとローカル子プロセスで、実行・再開・再採点の不変条件を検証。"""
import copy
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from test_evaluation_examify import example, judge, write_exam

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills/evaluation/conduct"
sys.path.insert(0, str(SKILL / "scripts"))
module = importlib.util.spec_from_file_location("evaluation_conduct", SKILL / "scripts/execute.py")
runner = importlib.util.module_from_spec(module)
module.loader.exec_module(runner)
sys.path.pop(0)


class ConductTests(unittest.TestCase):
    def test_numeric_reporting_requires_numeric_final_score(self):
        metric={'reporting':{'aggregation':'mean'}}
        value={'decision':'pass','value':0.5,'reason':'合成採点','evidence':{}}
        self.assertEqual(runner.response('grade',value,metric)['value'],0.5)
        for invalid in (True,None,'0.5',{'score':0.5}):
            with self.assertRaises(ValueError):
                runner.response('grade',dict(value,value=invalid),metric)
        self.assertIsNone(runner.response('grade',dict(value,decision='unknown',value=None),metric)['value'])

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.design = self.root / "evals" / "exam"
        self.design.mkdir(parents=True)
        self.output = self.root / "evals" / "runs" / "20260101_000000"
        self.path = self.root / "config.json"
        self.adapter = self.root / "日本語 adapter.py"
        shutil.copyfile(ROOT / "scripts/tests/fixtures/evaluation-conduct-adapter.py", self.adapter)
        self.calls = self.root / "calls.jsonl"
        self.spec, original = example("structured-extraction")
        self.spec["metrics"][0].update(metric_id="exact", evidence=["answer"], grader="code")
        self.cases = []
        for i in range(3):
            case = copy.deepcopy(original[0])
            case.update(case_id=f"case-{i}", group_id=f"group-{i}", split="development",
                        input={"text": f"日本語{i}", "messages": [{"role": "user", "content": "複数ターン"}]},
                        metric_ids=["exact"])
            case["reference"]["expected_output"] = f"日本語{i}" if i != 2 else "別の期待値"
            self.cases.append(case)
        self.config = {"format_version": 2, "experiment_id": "fixture", "trials": 2,
                       "variants": [{"variant_id": v, "configuration": {
                           "code_version": "fake-v1", "prompt_version": "fake-v1", "model": None,
                           "parameters": {}, "corpus_version": None, "endpoint": "local-fixture"},
                           "command": self.command(), "import_file": None, "cost_per_call": 0}
                           for v in ("a", "b")],
                       "evaluators": [{"metric_id": "exact", "grader": "code", "version": "fake-v1",
                                       "command": self.command(), "cost_per_call": 0}],
                       "limits": {"timeout_seconds": 30, "max_attempts": 1, "max_calls": 100,
                                  "max_estimated_cost": 0}}
        self.save()

    def command(self, mode="ok"):
        return [sys.executable, str(self.adapter), mode, str(self.calls)]

    def save(self):
        write_exam(self.design, self.spec, self.cases)
        runner.write(self.path, self.config)

    def prepared(self, rescore=False):
        self.save()
        return runner.prepare(self.design, self.path, rescore)

    def execute(self, batch="initial", rescore=False, allow_unknown=False):
        return runner.execute(self.prepared(rescore), self.output, batch, rescore, allow_unknown)

    def test_two_variants_three_cases_two_trials_and_no_gold_leak(self):
        result = self.execute()
        self.assertEqual(result["run_count"], 12)
        self.assertEqual(result["decisions"], {"pass": 8, "fail": 4},
                         [s for s in runner.lines(self.output / "scores.jsonl") if s["decision"] == "unknown"])
        calls = runner.lines(self.calls)
        generation = [r for r in calls if r["kind"] == "generate"]
        self.assertEqual(len(generation), 12)
        self.assertEqual(len({r["session_id"] for r in generation}), 12)
        self.assertTrue(all("reference" not in r and "messages" in r["input"] for r in generation))
        self.assertEqual(len(runner.lines(self.output / "answers.jsonl")), 12)
        manifest = runner.read(self.output / "manifest.json")
        self.assertEqual(set(manifest["pins"]["design"]), {"criteria.json", "cases"})
        self.assertIn("created_at", manifest)

    def test_plan_read_only_and_calibration_excluded(self):
        cal = copy.deepcopy(self.cases[0])
        cal.update(case_id="cal", group_id="cal", split="calibration", input={"text": "cal"})
        self.cases.append(cal)
        before = set(self.root.iterdir())
        projection = runner.plan(self.prepared())
        self.assertEqual(projection["run_count"], 12)
        self.assertEqual(projection["max_calls"], 24)
        self.assertEqual(set(self.root.iterdir()), before)
        self.assertFalse(self.calls.exists())

    def test_unfilled_draft_unapproved_ready_uncalibrated_and_malformed_preflight(self):
        for mutation in ("draft", "review", "llm", "malformed"):
            with self.subTest(mutation=mutation):
                original = copy.deepcopy(self.spec)
                if mutation == "draft":
                    self.spec["status"] = "draft"
                    self.spec["metrics"][0]["rubric"] = None
                elif mutation == "review":
                    self.spec["review"]["status"] = "pending"
                elif mutation == "llm":
                    self.spec["metrics"][0].update(grader="llm", judge=judge())
                    self.spec["metrics"][0]["judge"]["calibration"] = None
                else:
                    self.spec["format_version"] = "1"
                with self.assertRaises(ValueError):
                    self.execute()
                self.assertFalse(self.calls.exists())
                self.assertFalse(self.output.exists())
                self.spec = original

    def make_provisional(self):
        """承認・根拠・責任者を持ち越したdraft。コード採点だけで実行できる。"""
        self.spec["status"] = "draft"
        self.spec["objective"]["owner"] = None
        self.spec["review"] = {"status": "pending", "by": None, "evidence": None}
        for case in self.cases:
            case["reference"].update(sources=[], review={"status": "pending", "by": None, "evidence": None})

    def cli(self, *args, cwd=None):
        process = subprocess.run([sys.executable, str(SKILL / "scripts/execute.py"), *map(str, args)],
                                 capture_output=True, cwd=cwd)
        return process.returncode, json.loads(process.stdout.decode("utf-8"))

    def write_project(self):
        """評価のルートにプロジェクトの設定（実験IDを除く）を置く。"""
        runner.write(self.design.parent / "config.json",
                     {k: v for k, v in self.config.items() if k != "experiment_id"})

    def cli_run(self, mode, *args):
        """プロジェクトの設定から plan / run する。runなら作られた実行フォルダを self.output にする。"""
        self.write_project()
        code, result = self.cli(mode, "--root", self.design.parent, *args)
        if mode == "run" and "run_dir" in result:
            self.output = Path(result["run_dir"])
        return code, result

    def test_provisional_plan_and_run_list_unresolved_without_manifest_change(self):
        ready_spec, ready_cases = copy.deepcopy((self.spec, self.cases))
        self.make_provisional()
        self.save()
        for mode in ("plan", "run"):
            code, result = self.cli_run(mode)
            self.assertEqual(code, 0, result)
            self.assertIn("暫定", result["provisional"])
            for item in ("spec.objective.owner", "spec.review", "cases[0].reference.sources",
                         "spec.status"):
                self.assertTrue(any(x.startswith(item + ":") for x in result["unresolved"]), item)
        self.assertEqual(result["decisions"], {"pass": 8, "fail": 4})
        keys = {"format_version", "experiment_id", "created_at", "environment", "pins", "config",
                "spec_version", "dataset_version", "plan"}
        self.assertEqual(set(runner.read(self.output / "manifest.json")), keys)
        self.assertEqual(set(runner.read(self.output / "manifest.json")["plan"]),
                         set(runner.plan(self.prepared())))
        self.spec, self.cases = ready_spec, ready_cases
        self.save()
        code, result = self.cli_run("plan")
        self.assertEqual(code, 0, result)
        self.assertFalse({"provisional", "unresolved"} & result.keys())

    def test_validator_gate_on_run_fixtures(self):
        reporting = copy.deepcopy(self.spec)
        reporting["metrics"][0]["reporting"] = {"label": "正確性", "unit": "スコア", "direction": "higher",
                                                "aggregation": "mean", "review_threshold": None}
        draft = copy.deepcopy(self.spec)
        draft["status"] = "draft"
        draft["review"]["status"] = "pending"
        blocked = copy.deepcopy(draft)
        blocked["metrics"][0]["pass_condition"] = None
        unready = copy.deepcopy(self.spec)
        unready["objective"]["owner"] = None
        expected = {"ready": (True, True), "reporting": (True, True), "draft": (True, False),
                    "blocked": (False, False), "unready": (False, False)}
        for name, spec in (("ready", self.spec), ("reporting", reporting), ("draft", draft),
                           ("blocked", blocked), ("unready", unready)):
            self.spec = spec
            self.save()
            result, _ = runner.evals.inspect_directory(self.design, require_runnable=True)
            self.assertEqual((result["runnable"], result["ready"]), expected[name], name)

    def test_import_records_and_reject_duplicate_missing_extra(self):
        source = self.root / "import.jsonl"
        rows = [{"case_id": c["case_id"], "trial_id": t, "status": "completed",
                 "output": c["input"]["text"], "evidence": {}}
                for c in self.cases for t in (1, 2)]
        for v in self.config["variants"]:
            v.update(command=None, import_file=str(source))
        for invalid in (rows + [rows[0]], rows[:-1], rows + [dict(rows[0], case_id="missing")]):
            source.write_bytes(b"".join(runner.encoded(r) + b"\n" for r in invalid))
            with self.assertRaises(ValueError):
                self.prepared()
        source.write_bytes(b"".join(runner.encoded(r) + b"\n" for r in rows))
        self.assertEqual(self.execute()["run_count"], 12)
        self.assertTrue(all(r["source"] == "import" for r in runner.lines(self.output / "answers.jsonl")))
        self.assertTrue(all(r["kind"] == "grade" for r in runner.lines(self.calls)))
        source.unlink()
        result = self.execute("new", True)
        self.assertEqual(result["decisions"], {"pass": 8, "fail": 4})

    def test_missing_evidence_does_not_infer_retrieval_or_call_judge(self):
        self.spec["metrics"][0]["evidence"] = ["retrieved_documents"]
        result = self.execute()
        self.assertEqual(result["score_status"], {"missing_evidence": 12})
        self.assertEqual(result["decisions"], {"unknown": 12})
        self.assertTrue(all(r["kind"] == "generate" for r in runner.lines(self.calls)))

    def test_empty_observed_context_is_valid_evidence(self):
        self.spec["metrics"][0]["evidence"] = ["context"]
        self.assertEqual(self.execute()["score_status"], {"completed": 12})

    def test_human_pending_and_not_applicable(self):
        self.spec["metrics"][0]["grader"] = "human"
        self.config["evaluators"][0].update(grader="human", command=None)
        self.assertEqual(self.execute()["score_status"], {"pending_review": 12})
        self.spec["metrics"][0]["grader"] = "code"
        self.spec["spec_version"] += "-new"
        self.config["evaluators"][0].update(grader="code", command=self.command("na"), version="v2")
        self.assertEqual(self.execute("na", True)["decisions"], {"not_applicable": 12})

    def test_llm_calibration_binding_and_local_grade(self):
        metric = self.spec["metrics"][0]
        metric.update(grader="llm", judge=judge())
        evaluator = self.config["evaluators"][0]
        evaluator.update(grader="llm", judge_sha256="wrong")
        with self.assertRaisesRegex(ValueError, "judge_sha256"):
            self.prepared()
        evaluator["judge_sha256"] = runner.digest(metric["judge"])
        self.assertEqual(self.execute()["decisions"], {"pass": 8, "fail": 4})

    def test_budget_and_unknown_cost_preflight(self):
        self.config["limits"]["max_calls"] = 23
        with self.assertRaisesRegex(ValueError, "最大呼出し"):
            self.execute()
        self.config["limits"]["max_calls"] = 100
        self.config["variants"][0]["cost_per_call"] = 1
        with self.assertRaisesRegex(ValueError, "費用見積り"):
            self.execute()
        self.config["variants"][0]["cost_per_call"] = None
        with self.assertRaisesRegex(ValueError, "費用不明"):
            self.execute()
        self.assertFalse(self.calls.exists())
        self.assertEqual(self.execute(allow_unknown=True)["run_count"], 12)

    def test_retry_attempts_are_not_independent_trials(self):
        self.config["limits"]["max_attempts"] = 2
        self.config["variants"][0]["command"] = self.command("retry")
        self.execute()
        calls = [r for r in runner.lines(self.calls) if r["kind"] == "generate" and r["variant_id"] == "a"]
        self.assertEqual(len(calls), 12)
        self.assertEqual(len({r["session_id"] for r in calls}), 6)
        self.assertEqual(len({r["idempotency_key"] for r in calls}), 6)
        self.assertEqual({r["attempt"] for r in calls}, {1, 2})

    def test_generation_errors_do_not_pass(self):
        self.config["variants"][0]["command"] = self.command("error")
        result = self.execute()
        self.assertEqual(result["run_status"], {"error": 6, "completed": 6})
        self.assertEqual(result["score_status"]["unavailable"], 6)
        self.assertEqual(result["decisions"]["unknown"], 6)
        self.assertFalse(result["complete"])

    def test_grader_error_retry_bound_and_malformed(self):
        self.config["limits"]["max_attempts"] = 2
        self.config["evaluators"][0]["command"] = self.command("malformed")
        result = self.execute()
        self.assertEqual(result["score_status"], {"error": 12})
        self.assertEqual(result["decisions"], {"unknown": 12})
        grades = [r for r in runner.lines(self.calls) if r["kind"] == "grade"]
        self.assertEqual(len(grades), 24)

    def test_timeout_does_not_retry_ambiguous_call(self):
        self.config["variants"] = self.config["variants"][:1]
        self.cases = self.cases[:1]
        self.config["trials"] = 1
        self.config["limits"].update(timeout_seconds=0.2, max_attempts=2)
        self.config["variants"][0]["command"] = self.command("timeout")
        result = self.execute()
        self.assertEqual(result["run_status"], {"interrupted": 1})
        # 起動前にtimeoutする場合もある。実際に応答不明の呼出しを再送しないことを観測する。
        before = self.calls.read_bytes() if self.calls.exists() else None
        self.assertLessEqual(len(runner.lines(self.calls)), 1)
        self.assertEqual(len(runner.Journal(self.output).starts), 1)
        self.execute()
        self.assertEqual(self.calls.read_bytes() if self.calls.exists() else None, before)
        self.assertEqual(len(runner.Journal(self.output).starts), 1)

    def test_resume_complete_calls_and_preserve_bytes(self):
        self.execute()
        before = {name: (self.output / name).read_bytes()
                  for name in ("answers.jsonl", "scores.jsonl", "events.jsonl")}
        count = len(runner.lines(self.calls))
        self.execute()
        self.assertEqual(count, len(runner.lines(self.calls)))
        self.assertEqual(before, {name: (self.output / name).read_bytes() for name in before})

    def test_intent_only_and_response_before_run_resume(self):
        prepared = self.prepared()
        projection = runner.plan(prepared)
        self.output.mkdir(parents=True)
        runner.write(self.output / "manifest.json", {"experiment_id": "fixture", "pins": prepared["pins"],
                     "config": self.config, "spec_version": self.spec["spec_version"]})
        journal = runner.Journal(self.output)
        inputs = self.output / "inputs"
        inputs.mkdir()
        snap = runner.snapshot(prepared)
        runner.write(inputs / (runner.digest("initial") + ".json"), snap)
        raw_dir = inputs / runner.digest("initial")
        raw_dir.mkdir()
        for name, data in prepared["raw_inputs"].items():
            (raw_dir / name).parent.mkdir(parents=True, exist_ok=True)
            (raw_dir / name).write_bytes(data)
        journal.append("batch", "initial", snap)
        for i, case in enumerate(self.cases[:2]):
            rid = runner.digest(runner.base_key(self.config, case, self.config["variants"][0], 1))
            key = runner.digest(["initial", rid, 1])
            journal.append("call_start", key, {"batch_id": "initial", "request": {}})
            if i == 1:
                journal.append("call_end", key, {"status": "completed", "value": {
                    "output": case["input"]["text"], "evidence": {}}, "reason": "fake saved response"})
        result = self.execute()
        self.assertEqual(result["run_status"]["interrupted"], 1)
        generations = [r for r in runner.lines(self.calls) if r["kind"] == "generate"]
        self.assertEqual(len(generations), projection["run_count"] - 2)

    def test_lock_changed_input_command_and_corrupt_records_rejected(self):
        self.execute()
        before = self.calls.read_bytes()
        lock = self.output / ".lock"
        lock.write_text("fake", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, ".lock"):
            self.execute()
        lock.unlink()
        self.config["trials"] = 3
        with self.assertRaisesRegex(ValueError, "変化"):
            self.execute()
        self.config["trials"] = 2
        self.adapter.write_text(self.adapter.read_text(encoding="utf-8") + "\n# changed", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "変化"):
            self.execute()
        shutil.copyfile(ROOT / "scripts/tests/fixtures/evaluation-conduct-adapter.py", self.adapter)
        path = self.output / "events.jsonl"
        path.write_bytes(path.read_bytes() + b'{"broken":')
        with self.assertRaises(ValueError):
            self.execute()
        self.assertEqual(self.calls.read_bytes(), before)

    def test_rescore_new_version_append_only_and_no_generate(self):
        self.execute()
        runs = (self.output / "answers.jsonl").read_bytes()
        scores = (self.output / "scores.jsonl").read_bytes()
        generation_count = sum(r["kind"] == "generate" for r in runner.lines(self.calls))
        self.config["evaluators"][0].update(version="v2", command=self.command("na"))
        self.execute("v2", True)
        self.assertEqual((self.output / "answers.jsonl").read_bytes(), runs)
        self.assertTrue((self.output / "scores.jsonl").read_bytes().startswith(scores))
        self.assertEqual(generation_count, sum(r["kind"] == "generate" for r in runner.lines(self.calls)))
        self.config["evaluators"][0]["version"] = "v3"
        with self.assertRaisesRegex(ValueError, "batch"):
            self.execute("v2", True)
        self.cases[0]["input"]["text"] = "changed"
        with self.assertRaisesRegex(ValueError, "問題"):
            self.execute("v3", True)

    def test_standalone_cli_utf8(self):
        destination = self.root / "standalone"
        shutil.copytree(SKILL, destination)
        self.write_project()
        result = subprocess.run([sys.executable, str(destination / "scripts/execute.py"), "plan",
                                 "--root", str(self.design.parent)], capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout.decode("utf-8"))
        self.assertEqual(json.loads(result.stdout)["run_count"], 12)
        result = subprocess.run([sys.executable, str(destination / "scripts/execute.py"), "run",
                                 "--root", str(self.design.parent)], capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout.decode("utf-8"))

    def test_hash_chain_truncated_line_and_missing_journal_are_rejected(self):
        directory = self.root / "journal"
        directory.mkdir()
        journal = runner.Journal(directory)
        journal.append("batch", "initial", {"fixture": True})
        original = journal.path.read_bytes()
        altered = json.loads(original)
        altered["data"]["fixture"] = False
        runner.write(journal.path, altered)
        with self.assertRaisesRegex(ValueError, "ハッシュ連鎖"):
            runner.Journal(directory)
        journal.path.write_bytes(original.rstrip(b"\n"))
        with self.assertRaisesRegex(ValueError, "最終行"):
            runner.Journal(directory)
        journal.path.write_bytes(original)
        with self.assertRaisesRegex(ValueError, "重複"):
            runner.Journal(directory).append("batch", "initial", {})

    def test_rescore_plan_excludes_generation_and_missing_import_source(self):
        self.config["variants"][0].update(command=None, import_file="missing-source.jsonl")
        self.save()
        self.write_project()
        self.output.mkdir(parents=True)
        runner.write(self.output / "config.json", self.config)
        code, result = self.cli("plan", self.output, "--rescore-plan")
        self.assertEqual(code, 0, result)
        self.assertTrue(result["rescore"])
        self.assertEqual(result["max_calls"], 12)
        self.assertFalse(self.calls.exists())
        self.assertFalse((self.output / "manifest.json").exists())

    def test_revised_ready_spec_rescore_and_original_snapshot_damage(self):
        self.config["variants"] = self.config["variants"][:1]
        self.cases = self.cases[:1]
        self.config["trials"] = 1
        self.execute()
        self.spec["metrics"][0]["rubric"] += " 合成テストの改定。"
        with self.assertRaisesRegex(ValueError, "spec_version"):
            self.execute("revised", True)
        self.spec["spec_version"] += "-revised"
        self.spec["review"]["evidence"] = "架空UAT改定承認。実承認でない"
        self.config["evaluators"][0]["version"] = "revised"
        self.assertTrue(self.execute("revised", True)["complete"])
        raw_path = self.output / "inputs" / runner.digest("initial") / "cases" / "case-0.json"
        raw_path.write_bytes(b"{}\n")
        with self.assertRaisesRegex(ValueError, "入力原本"):
            self.execute("another", True)


    def test_run_creates_dated_folder_with_a_copy_of_the_project_config(self):
        project = self.root / "project"
        write_exam(project / "docs" / "evals" / "exam", self.spec, self.cases)
        code, result = self.cli("run", cwd=project)
        self.assertEqual(code, 1, result)  # プロジェクトの設定がない
        runner.write(project / "docs" / "evals" / "config.json",
                     {k: v for k, v in self.config.items() if k != "experiment_id"})
        code, planned = self.cli("plan", "--variants", "b", cwd=project)
        self.assertEqual((code, planned["run_count"]), (0, 6), planned)
        self.assertFalse((project / "docs" / "evals" / "runs").exists())
        code, result = self.cli("run", cwd=project)
        self.assertEqual(code, 0, result)
        first = project / result["run_dir"]
        self.assertEqual(first.parent, project / "docs" / "evals" / "runs")
        self.assertRegex(first.name, r"^\d{8}_\d{6}$")
        self.assertEqual({p.name for p in first.iterdir()},
                         {"config.json", "answers.jsonl", "scores.jsonl", "events.jsonl", "manifest.json", "inputs"})
        self.assertEqual({p.name for p in (first / "inputs" / runner.digest("initial")).iterdir()},
                         {"criteria.json", "cases", "config.json"})
        saved = runner.read(first / "config.json")
        self.assertEqual(saved["experiment_id"], first.name)
        code, result = self.cli("run", "--variants", "b", "--label", "add-c", cwd=project)
        self.assertEqual(code, 0, result)
        second = project / result["run_dir"]
        self.assertRegex(second.name, r"^\d{8}_\d{6}_add-c$")
        self.assertEqual([v["variant_id"] for v in runner.read(second / "config.json")["variants"]], ["b"])
        self.assertEqual(result["run_count"], 6)
        for bad in (("--variants", "zz"), ("--label", "../escape")):
            code, result = self.cli("run", *bad, cwd=project)
            self.assertEqual(code, 1, result)
        self.assertEqual(len(list((project / "docs" / "evals" / "runs").iterdir())), 2)

    def test_relative_paths_resolve_from_the_evaluation_root(self):
        stray = self.root / "stray"
        stray.mkdir()
        (stray / "note.txt").write_text("x", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "設定以外"):
            runner.execute(self.prepared(), stray)
        evals = self.design.parent
        (evals / "adapters").mkdir()
        shutil.copyfile(self.adapter, evals / "adapters" / "app.py")
        rows = [{"case_id": c["case_id"], "trial_id": t, "status": "completed",
                 "output": c["input"]["text"], "evidence": {}} for c in self.cases for t in (1, 2)]
        (evals / "imports").mkdir()
        (evals / "imports" / "a.jsonl").write_bytes(b"".join(runner.encoded(r) + b"\n" for r in rows))
        self.config["variants"][0].update(command=None, import_file="imports/a.jsonl")
        self.config["variants"][1]["command"] = [sys.executable, "adapters/app.py", "ok", str(self.calls)]
        self.config["evaluators"][0]["command"] = [sys.executable, "adapters/app.py", "ok", str(self.calls)]
        code, result = self.cli_run("run")
        self.assertEqual(code, 0, result)
        self.assertEqual(result["run_status"], {"completed": 12})
        manifest = runner.read(self.output / "manifest.json")
        self.assertEqual(manifest["pins"]["working_directory"], str(evals.resolve()))

    def test_rescore_uses_current_project_evaluators_and_case_order_does_not_matter(self):
        code, result = self.cli_run("run")
        self.assertEqual(code, 0, result)
        self.config["evaluators"][0].update(version="v2")
        self.write_project()
        code, result = self.cli("plan", self.output, "--rescore-plan")
        self.assertEqual((code, result["rescore"], result["max_calls"]), (0, True, 12), result)
        write_exam(self.design, self.spec, list(reversed(self.cases)))  # 中身はそのまま、書く順だけ変える
        code, result = self.cli("rescore", self.output, "v2")
        self.assertEqual((code, result["score_count"]), (0, 12), result)
        batch = runner.Journal(self.output).batches["v2"]
        self.assertEqual(batch["config"]["evaluators"][0]["version"], "v2")
        self.assertEqual(runner.read(self.output / "config.json")["evaluators"][0]["version"], "fake-v1")
        self.cases[0]["input"]["text"] += "（直した）"
        write_exam(self.design, self.spec, self.cases)
        code, result = self.cli("rescore", self.output, "v3")
        self.assertEqual(code, 1, result)
        self.assertIn("問題", result["error"])

    def test_resume_after_exam_edit_is_rejected_with_guidance(self):
        self.config["variants"][0]["command"] = self.command("timeout")
        self.config["limits"]["timeout_seconds"] = 0.5
        code, result = self.cli_run("run")
        self.assertEqual(code, 2, result)
        self.cases[0]["input"]["text"] += "（直した）"
        write_exam(self.design, self.spec, self.cases)
        code, result = self.cli("resume", self.output)
        self.assertEqual(code, 1, result)
        self.assertIn("新しい実行フォルダ", result["error"])
        self.assertIn("inputs/", result["error"])


if __name__ == "__main__":
    unittest.main()
