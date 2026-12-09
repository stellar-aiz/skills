#!/usr/bin/env python3
"""family と配布スキルの過不足・重複・範囲外パスを公開前に検査する。"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def validate(root):
    manifest = json.loads((root / '.claude-plugin/marketplace.json').read_text())
    if manifest.get('name') != 'stellar-skills' or not manifest.get('owner', {}).get('name'):
        raise ValueError('marketplace の名前または所有者が不正です')
    actual = {}
    for skill in sorted((root / 'skills').glob('*/*/SKILL.md')):
        family = skill.parent.parent.name
        actual.setdefault(family, set()).add('./' + skill.parent.relative_to(root).as_posix())
    declared = {}
    for plugin in manifest['plugins']:
        family = plugin['name']
        if family in declared:
            raise ValueError(f'family の重複: {family}')
        if plugin.get('source') != './' or plugin.get('strict') is not False:
            raise ValueError(f'配布元の指定が不正: {family}')
        skills = plugin.get('skills', [])
        if not isinstance(skills, list) or not skills or len(skills) != len(set(skills)):
            raise ValueError(f'空または重複したスキル一覧: {family}')
        declared[family] = set(skills)
    if not actual or actual != declared:
        raise ValueError(f'配布定義と実体が不一致: 実体={actual}, 定義={declared}')
    for family, skills in sorted(actual.items()):
        print(f'{family}: {len(skills)} スキル（一致）')
    return actual


if __name__ == '__main__':
    try:
        validate(ROOT)
    except (ValueError, KeyError, TypeError, OSError) as error:
        raise SystemExit(f'配布検査エラー: {error}')
