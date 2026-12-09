#!/usr/bin/env python3
"""検証済みの main を単一 v 系列で公開する。タグだけでpluginは更新されない。"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()


def publish(tag):
    if not re.fullmatch(r'v[0-9]+\.[0-9]+\.[0-9]+', tag):
        raise ValueError('TAG=vX.Y.Z を指定してください')
    if git('branch', '--show-current') != 'main' or git('status', '--porcelain'):
        raise ValueError('公開は変更のない main から実行してください')
    head = git('rev-parse', 'HEAD')
    remote_main = git('ls-remote', 'origin', 'refs/heads/main').split()
    if not remote_main or remote_main[0] != head:
        raise ValueError('HEAD と origin/main が一致しません')
    # 既存タグが別commitを指していれば公開しない（注釈付きタグは剥がして比較）。
    local = git('tag', '--list', tag)
    if local and git('rev-parse', f'{tag}^{{commit}}') != head:
        raise ValueError('ローカルタグが別commitを指しています')
    remote = git('ls-remote', 'origin', f'refs/tags/{tag}', f'refs/tags/{tag}^{{}}')
    refs = dict(line.split()[::-1] for line in remote.splitlines())
    target = refs.get(f'refs/tags/{tag}^{{}}', refs.get(f'refs/tags/{tag}'))
    if target and target != head:
        raise ValueError('リモートタグが別commitを指しています')
    subprocess.run(['gh', 'release', 'create', tag, '--target', head,
                    '--title', tag, '--notes',
                    '全family共通のリリースです。導入・更新手順はREADMEを参照してください。'],
                   cwd=ROOT, check=True)


if __name__ == '__main__':
    try:
        publish(sys.argv[1] if len(sys.argv) == 2 else '')
    except (ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(f'公開エラー: {error}')
