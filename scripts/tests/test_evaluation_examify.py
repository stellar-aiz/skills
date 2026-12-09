"""利用先に持ち出す評価仕様の検証を、架空データで確認する。"""

import copy
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / 'skills/evaluation/examify'
module_spec = importlib.util.spec_from_file_location(
    'evaluation_spec_validator', ROOT / 'skills/evaluation/contracts/evals.py')
validator = importlib.util.module_from_spec(module_spec)
module_spec.loader.exec_module(validator)


def approved():
    # 検証器の動作確認用。実際の人による承認を表さない。
    return {'status': 'approved', 'by': '架空の確認者', 'evidence': '合成テストの確認記録v1'}


def example(name='document-qa', ready=True):
    folder = SKILL / 'assets/examples' / name / 'exam'
    spec = json.loads((folder / 'criteria.json').read_text(encoding='utf-8'))
    cases = [json.loads(p.read_text(encoding='utf-8')) for p in sorted((folder / 'cases').glob('*.json'))]
    if ready:
        spec['status'] = 'ready'
        spec['objective']['owner'] = '架空の確認担当'
        spec['review'] = approved()
        for case in cases:
            case['reference']['review'] = approved()
    return spec, cases


def write_exam(folder, spec, cases):
    """試験フォルダを書く。同じcase_idが2度出たら別名のファイルにする（重複の検出を試すため）。"""
    folder.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(folder / 'cases', ignore_errors=True)
    (folder / 'cases').mkdir()
    (folder / 'criteria.json').write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding='utf-8')
    for case in cases:
        name = str(case.get('case_id')) if isinstance(case, dict) else 'invalid'
        while (folder / 'cases' / f'{name}.json').exists():
            name += '-copy'
        (folder / 'cases' / f'{name}.json').write_text(json.dumps(case, ensure_ascii=False, indent=2),
                                                      encoding='utf-8')


def judge():
    return {
        'model': 'fake-model-for-local-test', 'parameters': {'temperature': 0},
        'prompt': '合成テスト用。条件に一致すればpass、不一致ならfail。', 'prompt_version': '1',
        'calibration': {
            'labels': ['pass', 'fail'], 'min_class_agreement': 1.0,
            'samples': [{'example_id': 'cal-1', 'human_label': 'pass', 'judge_label': 'pass'},
                        {'example_id': 'cal-2', 'human_label': 'fail', 'judge_label': 'fail'}],
            'review': approved(),
        },
    }


class ExamifyTests(unittest.TestCase):
    def test_numeric_reporting_is_optional_and_validated(self):
        spec,cases=example('structured-extraction')
        config={'label':'正確性','unit':'スコア','direction':'higher','aggregation':'mean','review_threshold':0.5}
        spec['metrics'][0]['reporting']=config
        self.assertFalse(validator.validate(spec,cases).errors)
        for key,value in (('direction','guess'),('aggregation','median'),('review_threshold',True),('unit','')):
            invalid=copy.deepcopy(spec)
            invalid['metrics'][0]['reporting'][key]=value
            self.assertTrue(validator.validate(invalid,cases).errors)

    def test_display_name_is_optional_and_validated(self):
        spec, cases = example('structured-extraction')
        self.assertTrue(all(m.get('name') for m in spec['metrics']))
        del spec['metrics'][0]['name']
        self.assertEqual(validator.validate(spec, cases).errors, [])
        spec['metrics'][0]['name'] = '名' * validator.NAME_LIMIT
        self.assertEqual(validator.validate(spec, cases).errors, [])
        twin = copy.deepcopy(spec['metrics'][0])
        twin['metric_id'] = 'twin'
        for value, message in (('  ', '空でない文字列'), ('名' * (validator.NAME_LIMIT + 1), '文字以内'),
                               ('二行の\n名前', '改行'), (spec['metrics'][0]['name'], '表示名が重複')):
            with self.subTest(value=value):
                invalid = copy.deepcopy(spec)
                invalid['metrics'].append(dict(twin, name=value))
                errors = validator.validate(invalid, cases).errors
                self.assertEqual([e for e in errors if e.startswith('spec.metrics[1].name')], errors)
                self.assertTrue(any(message in e for e in errors), errors)

    def test_ready_examples_and_no_retrieval_for_extraction(self):
        for name in ('document-qa', 'structured-extraction'):
            with self.subTest(name=name):
                spec, cases = example(name)
                result = validator.validate(spec, cases)
                self.assertEqual(result.errors + result.pending, [])
                if name == 'structured-extraction':
                    self.assertTrue(all(m['target'] != 'retrieval' for m in spec['metrics']))

    def test_draft_does_not_invent_approval(self):
        spec, cases = example(ready=False)
        before = copy.deepcopy((spec, cases))
        result = validator.validate(spec, cases)
        self.assertEqual(result.errors, [])
        self.assertTrue(result.pending)
        self.assertEqual((spec, cases), before)

    def test_reference_free_metric_accepts_no_answer(self):
        spec, cases = example()
        spec['metrics'][0]['requires_reference'] = False
        for case in cases:
            case['reference'] = None
        result = validator.validate(spec, cases)
        self.assertEqual(result.errors + result.pending, [])

    def test_duplicate_case_and_unknown_metric(self):
        spec, cases = example()
        cases[1]['case_id'] = cases[0]['case_id']
        cases[0]['metric_ids'] = ['missing-metric']
        result = validator.validate(spec, cases)
        self.assertTrue(any('IDが重複' in x for x in result.errors))
        self.assertTrue(any('未定義のmetric_id' in x for x in result.errors))

    def test_duplicate_metric_and_repeated_assignment(self):
        spec, cases = example()
        spec['metrics'].append(copy.deepcopy(spec['metrics'][0]))
        cases[0]['metric_ids'] *= 2
        self.assertGreaterEqual(len(validator.validate(spec, cases).errors), 2)

    def test_group_or_input_leakage(self):
        for key in ('group_id', 'input'):
            spec, cases = example()
            cases[1][key] = copy.deepcopy(cases[0][key])
            self.assertTrue(any('splitを跨ぐ' in x for x in validator.validate(spec, cases).errors))

    def test_same_group_within_split_is_allowed(self):
        spec, cases = example()
        cases[1]['group_id'] = cases[0]['group_id']
        cases[1]['split'] = cases[0]['split']
        result = validator.validate(spec, cases)
        self.assertEqual(result.errors + result.pending, [])

    def test_pending_reference_and_rubric(self):
        for change in ('review', 'sources', 'rubric', 'reference'):
            spec, cases = example()
            if change == 'review':
                cases[0]['reference']['review']['status'] = 'pending'
            elif change == 'sources':
                cases[0]['reference']['sources'] = []
            elif change == 'rubric':
                spec['metrics'][0]['rubric'] = None
            else:
                cases[0]['reference'] = None
            result = validator.validate(spec, cases)
            self.assertEqual(result.errors, [])
            self.assertTrue(result.pending, change)

    def test_refusal_is_a_valid_reference_behavior(self):
        spec, cases = example()
        cases[0]['reference'].update(expected_behavior='refuse', expected_output=None,
                                     required_facts=[], required_documents=[])
        self.assertEqual(validator.validate(spec, cases).pending, [])

    def test_judge_calibration_detects_always_pass(self):
        spec, cases = example()
        metric = spec['metrics'][0]
        metric.update(grader='llm', judge=judge())
        self.assertEqual(validator.validate(spec, cases).pending, [])
        metric['judge']['calibration']['samples'][1]['judge_label'] = 'pass'
        self.assertTrue(any('failの一致率0/1' in x for x in validator.validate(spec, cases).pending))

    def test_missing_calibration_class_and_unapproved_calibration(self):
        spec, cases = example()
        spec['metrics'][0].update(grader='llm', judge=judge())
        calibration = spec['metrics'][0]['judge']['calibration']
        calibration['samples'].pop()
        calibration['review']['status'] = 'pending'
        result = validator.validate(spec, cases)
        self.assertTrue(any('failの検証例がない' in x for x in result.pending))
        self.assertTrue(any('人の承認待ち' in x for x in result.pending))

    def test_uncalibrated_llm_is_pending(self):
        spec, cases = example()
        spec['metrics'][0].update(grader='llm', judge=None)
        self.assertTrue(validator.validate(spec, cases).pending)
        spec['metrics'][0]['judge'] = judge()
        spec['metrics'][0]['judge']['calibration'] = None
        self.assertTrue(validator.validate(spec, cases).pending)

    def test_bad_calibration_records_rejected(self):
        for bad in (True, 0, 1.1, '1', None):
            spec, cases = example()
            spec['metrics'][0].update(grader='llm', judge=judge())
            spec['metrics'][0]['judge']['calibration']['min_class_agreement'] = bad
            self.assertTrue(validator.validate(spec, cases).errors)

    def test_unexpected_keys_and_non_boolean_rejected(self):
        spec, cases = example()
        spec['metrics'][0]['requires_reference'] = 'false'
        spec['dataset_vesion'] = 'typo'
        self.assertGreaterEqual(len(validator.validate(spec, cases).errors), 2)

    def test_wrong_shapes_do_not_crash(self):
        for value in (None, 1, True, 'wrong', [], {}):
            with self.subTest(value=value):
                self.assertTrue(validator.validate(value, []).errors)
                spec, cases = example()
                spec['metrics'][0] = value
                self.assertTrue(validator.validate(spec, cases).errors)
                spec, cases = example()
                cases[0]['reference'] = value
                result = validator.validate(spec, cases)
                self.assertTrue(result.errors or result.pending)

    def write(self, folder, spec, cases):
        write_exam(folder, spec, cases)

    def test_ready_gate_and_input_preservation(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            spec, cases = example(ready=False)
            self.write(folder, spec, cases)
            original = {p: p.read_bytes() for p in folder.rglob('*') if p.is_file()}
            draft, code = validator.inspect_directory(folder)
            self.assertEqual(code, 0)
            self.assertTrue(draft['valid'])
            self.assertFalse(draft['ready'])
            self.assertEqual(validator.inspect_directory(folder, require_ready=True)[1], 1)
            self.assertEqual({p: p.read_bytes() for p in folder.rglob('*') if p.is_file()}, original)
            spec, cases = example()
            self.write(folder, spec, cases)
            ready, code = validator.inspect_directory(folder, require_ready=True)
            self.assertEqual(code, 0)
            self.assertTrue(ready['ready'])
            self.assertNotEqual(draft['sha256'], ready['sha256'])

    def test_missing_files_and_malformed_json_diagnosed(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.assertEqual(validator.inspect_directory(folder)[1], 1)
            spec, cases = example()
            self.write(folder, spec, cases)
            for text in ('{"status":"ready","status":"draft"}', '{"x":NaN}', 'broken'):
                (folder / 'criteria.json').write_text(text, encoding='utf-8')
                result, code = validator.inspect_directory(folder)
                self.assertEqual(code, 1)
                self.assertTrue(result['errors'])

    def test_standalone_skill_copy_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            copied = folder / 'isolated-skill'
            shutil.copytree(SKILL, copied, ignore=shutil.ignore_patterns('__pycache__'))
            output = folder / 'project'
            output.mkdir()
            spec, cases = example('structured-extraction')
            self.write(output, spec, cases)
            result = subprocess.run([sys.executable, str(copied / 'scripts/evals.py'), str(output),
                                     '--require-ready'], cwd=folder, capture_output=True,
                                    text=True, encoding='utf-8')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(json.loads(result.stdout)['ready'])

    def runnable_fixture(self):
        """承認・根拠・校正・責任者・適用ケースのない指標だけが未確定のdraft。"""
        spec, cases = example(ready=False)
        llm = copy.deepcopy(spec['metrics'][0])
        llm.update(metric_id='grounded', name='根拠との整合', grader='llm', judge=judge())
        llm['judge']['calibration'] = None
        unused = copy.deepcopy(spec['metrics'][0])
        unused.update(metric_id='unused', name='未適用の指標')
        spec['metrics'] += [llm, unused]
        cases[0]['metric_ids'].append('grounded')
        cases[0]['reference']['sources'] = []
        return spec, cases

    def test_runnable_carries_only_human_and_external_items(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name in ('document-qa', 'structured-extraction'):
                self.write(folder, *example(name, ready=False))
                self.assertTrue(validator.inspect_directory(folder, require_runnable=True)[0]['runnable'])
            self.write(folder, *self.runnable_fixture())
            result = subprocess.run([sys.executable, str(SKILL / 'scripts/evals.py'), str(folder),
                                     '--require-runnable'], capture_output=True)
            self.assertEqual(result.returncode, 0, result.stdout.decode('utf-8'))
            report = json.loads(result.stdout.decode('utf-8'))
            self.assertEqual((report['runnable'], report['ready']), (True, False))
            for item in ('spec.objective.owner', 'spec.review', 'cases[0].reference.review',
                         'cases[0].reference.sources', 'spec.metrics[1].judge.calibration',
                         '指標unusedを適用するケースがない'):
                self.assertTrue(any(item in x for x in report['pending']), item)

    def test_runnable_requires_content_that_skill_can_propose(self):
        for change in ('rubric', 'pass_condition', 'unknown_policy', 'reference', 'judge.prompt'):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as tmp:
                spec, cases = self.runnable_fixture()
                if change == 'reference':
                    cases[1]['reference'] = None
                    path = 'cases[1].reference'
                elif change == 'judge.prompt':
                    spec['metrics'][1]['judge']['prompt'] = None
                    path = 'spec.metrics[1].judge.prompt'
                else:
                    spec['metrics'][0][change] = None
                    path = 'spec.metrics[0].' + change
                self.write(Path(tmp), spec, cases)
                result, code = validator.inspect_directory(Path(tmp), require_runnable=True)
                self.assertEqual(code, 1)
                self.assertFalse(result['runnable'])
                self.assertTrue(any(x.startswith(path + ':') for x in result['pending']), result['pending'])

    def test_runnable_keeps_structural_errors_and_ready_gate(self):
        for change in ('duplicate', 'unknown_metric', 'split'):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as tmp:
                spec, cases = self.runnable_fixture()
                if change == 'duplicate':
                    cases[1]['case_id'] = cases[0]['case_id']
                elif change == 'unknown_metric':
                    cases[1]['metric_ids'] = ['missing-metric']
                else:
                    cases[1]['group_id'] = cases[0]['group_id']
                self.write(Path(tmp), spec, cases)
                result, code = validator.inspect_directory(Path(tmp), require_runnable=True)
                self.assertEqual(code, 1)
                self.assertFalse(result['runnable'])
                self.assertTrue(result['errors'])
        with tempfile.TemporaryDirectory() as tmp:
            self.write(Path(tmp), *self.runnable_fixture())
            self.assertEqual(validator.inspect_directory(Path(tmp), require_ready=True)[1], 1)
            spec, cases = self.runnable_fixture()
            spec['status'] = 'ready'
            self.write(Path(tmp), spec, cases)
            result, code = validator.inspect_directory(Path(tmp), require_runnable=True)
            self.assertEqual((code, result['runnable']), (1, False))

    def test_case_files_are_named_by_case_id_and_hash_ignores_listing_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            spec, cases = example(ready=False)
            self.write(folder, spec, cases)
            first = validator.inspect_directory(folder, require_runnable=True)[0]
            self.assertTrue(first['runnable'], first)
            # 中身を変えずに書き直しても（ファイルの作り順が違っても）同じハッシュになる。
            self.write(folder, spec, list(reversed(cases)))
            self.assertEqual(validator.inspect_directory(folder)[0]['sha256'], first['sha256'])
            (folder / 'cases' / f"{cases[0]['case_id']}.json").rename(folder / 'cases' / 'renamed.json')
            result, code = validator.inspect_directory(folder)
            self.assertEqual(code, 1)
            self.assertTrue(any('case_id' in x for x in result['errors']), result['errors'])
            self.write(folder, spec, cases)
            (folder / 'cases' / '.DS_Store').write_bytes(b'ignored')
            self.assertEqual(validator.inspect_directory(folder)[0]['sha256'], first['sha256'])
            (folder / 'cases' / 'note.txt').write_text('x', encoding='utf-8')
            self.assertEqual(validator.inspect_directory(folder)[1], 1)
            for bad in ('../escape', '.hidden', 'a/b'):
                self.assertFalse(validator.safe_name(bad), bad)

    def test_cli_defaults_to_docs_evals_exam(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            self.write(project / 'docs/evals/exam', *example(ready=False))
            result = subprocess.run([sys.executable, str(SKILL / 'scripts/evals.py'), '--require-runnable'],
                                    cwd=project, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stdout.decode('utf-8'))
            self.assertEqual(json.loads(result.stdout.decode('utf-8'))['case_count'], 2)

    def test_cli_diagnostics_are_utf8_even_with_legacy_environment(self):
        import os
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            spec, cases = example(ready=False)
            cases[0]['metric_ids'] = ['未定義🔎']
            self.write(folder, spec, cases)
            result = subprocess.run([sys.executable, str(SKILL / 'scripts/evals.py'), str(folder)],
                                    capture_output=True, env={**os.environ, 'PYTHONIOENCODING': 'cp932'})
            self.assertEqual(result.returncode, 1)
            report = json.loads(result.stdout.decode('utf-8'))
            self.assertTrue(any('未定義🔎' in x for x in report['errors']))


if __name__ == '__main__':
    unittest.main()
