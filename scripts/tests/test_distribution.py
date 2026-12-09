"""配布漏れと誤ったcommitの公開を防ぐ境界テスト。"""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).parents[1] / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


marketplace = load('marketplace', 'check-marketplace.py')
release = load('release', 'publish.py')


class MarketplaceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / 'skills/development/issue').mkdir(parents=True)
        (self.root / 'skills/development/issue/SKILL.md').write_text('---\nname: issue\n---\n')
        (self.root / '.claude-plugin').mkdir()
        self.plugin = dict(name='development', source='./', strict=False, skills=['./skills/development/issue'])

    def check(self, plugins):
        (self.root / '.claude-plugin/marketplace.json').write_text(json.dumps(
            dict(name='stellar-skills', owner=dict(name='Stellar AIz'), plugins=plugins)))
        with contextlib.redirect_stdout(io.StringIO()):
            return marketplace.validate(self.root)

    def test_matching(self):
        self.assertEqual(set(self.check([self.plugin])), {'development'})

    def test_missing_family(self):
        with self.assertRaises(ValueError):
            self.check([])

    def test_duplicate_family(self):
        with self.assertRaises(ValueError):
            self.check([self.plugin, self.plugin])

    def test_invalid_entries(self):
        for entries in [[], ['./skills/development/issue'] * 2,
                        ['./skills/engineering/issue'], ['../../private']]:
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                self.check([dict(self.plugin, skills=entries)])


class PublishTest(unittest.TestCase):
    def fake_git(self, *args):
        return {('branch', '--show-current'): 'main', ('status', '--porcelain'): '',
                ('rev-parse', 'HEAD'): 'abc',
                ('ls-remote', 'origin', 'refs/heads/main'): 'abc\trefs/heads/main',
                ('tag', '--list', 'v1.2.3'): '',
                ('ls-remote', 'origin', 'refs/tags/v1.2.3', 'refs/tags/v1.2.3^{}'): ''}[args]

    def test_publish_exact_head(self):
        with patch.object(release, 'git', side_effect=self.fake_git), patch.object(release.subprocess, 'run') as run:
            release.publish('v1.2.3')
            args = run.call_args.args[0]
            self.assertEqual(args[:4], ['gh', 'release', 'create', 'v1.2.3'])
            self.assertEqual(args[args.index('--target') + 1], 'abc')

    def test_refuse_unreviewed_source(self):
        changes = [(('branch', '--show-current'), 'feat/test'),
                   (('status', '--porcelain'), ' M README.md'),
                   (('ls-remote', 'origin', 'refs/heads/main'), 'def\trefs/heads/main'),
                   (('ls-remote', 'origin', 'refs/tags/v1.2.3', 'refs/tags/v1.2.3^{}'),
                    'def\trefs/tags/v1.2.3')]
        for key, value in changes:
            with self.subTest(key=key), patch.object(release, 'git', side_effect=lambda *a: value if a == key else self.fake_git(*a)), patch.object(release.subprocess, 'run') as run:
                with self.assertRaises(ValueError):
                    release.publish('v1.2.3')
                run.assert_not_called()

    def test_invalid_tag(self):
        for tag in ['', 'development-v1.2.3', '--help']:
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                release.publish(tag)


if __name__ == '__main__':
    unittest.main()
