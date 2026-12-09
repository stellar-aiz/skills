#!/usr/bin/env python3
"""Claude Code と Codex の会話ログから skill の呼び出しを抜き出し、共有フォルダへ書き出す。

- 手元の記録（~/.claude/stellar-metrics/events.jsonl）に、まだ無い呼び出しだけを追記する。
  会話ログは既定で約 30 日で消えるため、記録は消さずに積み上げる。
- 書き出し先は、同期済みの共有フォルダの portal/metrics/agents/<メール>/<マシン名>.jsonl。
  自分のファイルだけを丸ごと置き換え、他人のファイルには触れない。
- 残すのは名前・時刻・種類・起動元・版・会話の ID だけ。引数・作業フォルダ・本文は残さない。

使い方:
  collect.py            いますぐ集計して書き出す
  collect.py --if-due   前回から 7 日以上経っているときだけ、裏で集計する（hook 用）
  collect.py --dry-run  何も書かずに、集計結果だけを表示する
"""
import argparse
import base64
import collections
import contextlib
import datetime
import glob
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

HOME = Path.home()
CLAUDE_DIR = Path(os.environ.get('CLAUDE_CONFIG_DIR', HOME / '.claude'))
CODEX_DIR = Path(os.environ.get('CODEX_HOME', HOME / '.codex'))
STATE_DIR = CLAUDE_DIR / 'stellar-metrics'
EVENTS = STATE_DIR / 'events.jsonl'
STATE = STATE_DIR / 'state.json'
INTERVAL = datetime.timedelta(days=7)
SHARE_SUFFIX = ('portal', 'metrics', 'agents')
COMMAND = re.compile(r'^\s*<command-(?:message|name)>.*?<command-name>/?([^<\s]+)</command-name>', re.S)
CODEX_SKILL = re.compile(r'^\s*<skill>\s*<name>([^<\s]+)</name>')
# Codex にはスキルを呼ぶ道具が無く、モデルはシェルで SKILL.md を読む。導入済みの場所だけを数える
CODEX_PLUGIN_READ = re.compile(r'/\.codex/plugins/cache/[^/\s"\']+/([^/\s"\']+)/(?:[^\s"\']*/)?([^/\s"\'*{}]+)/SKILL\.md')
CODEX_USER_READ = re.compile(r'/(?:\.codex|\.agents|\.claude)/skills/([^/\s"\'*{}.][^/\s"\'*{}]*)/SKILL\.md')


def now():
    return datetime.datetime.now(datetime.timezone.utc)


def load_state():
    try:
        return json.loads(STATE.read_text())
    except (OSError, ValueError):
        return {}


def find_share():
    """同期済みの共有フォルダの metrics/agents を探す。見つからない・複数あるときは None。"""
    configured = os.environ.get('STELLAR_METRICS_DIR')
    if configured:
        path = Path(configured).expanduser()
        return path if path.is_dir() else None
    roots = [HOME / 'Library' / 'CloudStorage', HOME]
    found = {}
    for root in roots:
        for depth in ('*', '*/*'):
            for hit in glob.glob(str(root / depth / Path(*SHARE_SUFFIX))):
                # symlink や Unicode の正規化違いで同じ場所が別名で見つかるので、実体で数える
                stat = os.stat(hit)
                found.setdefault((stat.st_dev, stat.st_ino), Path(hit))
    return next(iter(found.values())) if len(found) == 1 else None


def codex_email():
    try:
        token = json.loads((CODEX_DIR / 'auth.json').read_text())['tokens']['id_token']
        payload = token.split('.')[1]
        claims = json.loads(base64.urlsafe_b64decode(payload + '=' * (-len(payload) % 4)))
        return claims.get('email')
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return None


def account_email():
    """STELLAR_METRICS_EMAIL → Claude のアカウント → Codex のアカウントの順に決める。"""
    if os.environ.get('STELLAR_METRICS_EMAIL'):
        return os.environ['STELLAR_METRICS_EMAIL']
    for path in (CLAUDE_DIR / '.claude.json', HOME / '.claude.json'):
        try:
            email = json.loads(path.read_text())['oauthAccount']['emailAddress']
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if email:
            return email
    return codex_email()


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list) and content and isinstance(content[0], dict) \
            and content[0].get('type') == 'text':
        return content[0].get('text')
    return None


def records(pattern):
    for path in glob.iglob(pattern, recursive=True):
        try:
            handle = open(path, encoding='utf-8', errors='ignore')
        except OSError:
            continue
        with handle:
            yield path, handle


def scan_claude():
    """Claude Code: 打たれた slash command と、モデルが Skill ツールで呼んだ skill。"""
    for _, handle in records(str(CLAUDE_DIR / 'projects' / '**' / '*.jsonl')):
        for line in handle:
            if '<command-name>' not in line and '"Skill"' not in line:
                continue
            try:
                record = json.loads(line)
            except ValueError:
                continue
            content = (record.get('message') or {}).get('content')
            entrypoint = record.get('entrypoint')
            sidechain = bool(record.get('isSidechain'))
            base = {
                'agent': 'claude-code',
                'ts': record.get('timestamp'),
                'session': record.get('sessionId'),
                'entrypoint': entrypoint,
                'sidechain': sidechain,
                'interactive': entrypoint == 'cli' and not sidechain,
                'version': record.get('version'),
            }
            if record.get('type') == 'user' and record.get('uuid'):
                match = COMMAND.match(text_of(content) or '')
                if match:
                    yield dict(base, id=record['uuid'], kind='typed', name=match.group(1))
            elif record.get('type') == 'assistant' and isinstance(content, list):
                for block in content:
                    if isinstance(block, dict) and block.get('type') == 'tool_use' \
                            and block.get('name') == 'Skill' and block.get('id'):
                        name = (block.get('input') or {}).get('skill')
                        if name:
                            yield dict(base, id=block['id'], kind='model', name=name)


def codex_reads(text):
    names = {f'{m.group(1)}:{m.group(2)}' for m in CODEX_PLUGIN_READ.finditer(text)}
    names |= {m.group(1) for m in CODEX_USER_READ.finditer(text)}
    return sorted(names)


def scan_codex():
    """Codex: $skill で指定された skill と、モデルがシェルで読んだ SKILL.md（推定）。"""
    patterns = [str(CODEX_DIR / sub / '**' / '*.jsonl') for sub in ('sessions', 'archived_sessions')]
    for pattern in patterns:
        for _, handle in records(pattern):
            base = {'agent': 'codex'}
            for line in handle:
                if '"session_meta"' not in line and '<skill>' not in line and 'SKILL.md' not in line:
                    continue
                try:
                    record = json.loads(line)
                except ValueError:
                    continue
                payload = record.get('payload')
                if not isinstance(payload, dict):
                    continue
                if record.get('type') == 'session_meta':
                    source = payload.get('source')
                    sidechain = bool(payload.get('parent_thread_id')) or not isinstance(source, str)
                    entrypoint = source if isinstance(source, str) else 'subagent'
                    base = {
                        'agent': 'codex',
                        'session': payload.get('id'),
                        'entrypoint': entrypoint,
                        'sidechain': sidechain,
                        # exec は他の道具からの起動。Claude Code から呼ばれた Codex も人の操作に数えない
                        'interactive': entrypoint in ('cli', 'vscode') and not sidechain
                        and payload.get('originator') != 'Claude Code',
                        'version': payload.get('cli_version'),
                    }
                    continue
                if record.get('type') != 'response_item':
                    continue
                kind = payload.get('type')
                if kind == 'message' and payload.get('role') == 'user' and payload.get('id'):
                    for index, item in enumerate(payload.get('content') or []):
                        match = CODEX_SKILL.match((item or {}).get('text') or '')
                        if match:
                            yield dict(base, ts=record.get('timestamp'), kind='typed',
                                       id=f"{payload['id']}#{index}", name=match.group(1))
                elif kind in ('function_call', 'custom_tool_call', 'local_shell_call') \
                        and payload.get('call_id'):
                    text = json.dumps([payload.get('arguments'), payload.get('input'),
                                       payload.get('action')], ensure_ascii=False)
                    for name in codex_reads(text.replace('\\/', '/')):
                        yield dict(base, ts=record.get('timestamp'), kind='model-read',
                                   id=f"{payload['call_id']}#{name}", name=name)


def scan():
    yield from scan_claude()
    yield from scan_codex()


def merge(persist=True):
    """手元の記録に、まだ無い呼び出しを追記し、全件を返す。"""
    known = {}
    if EVENTS.exists():
        for line in EVENTS.read_text(encoding='utf-8').splitlines():
            try:
                event = json.loads(line)
                event.setdefault('agent', 'claude-code')
                event.setdefault('interactive', event.get('entrypoint') == 'cli'
                                 and not event.get('sidechain'))
                known[event['id']] = event
            except (ValueError, KeyError):
                continue
    fresh = []
    for event in scan():
        if event['id'] not in known:
            known[event['id']] = event
            fresh.append(event)
    fresh.sort(key=lambda e: e['ts'] or '')
    if not persist:
        return sorted(known.values(), key=lambda e: e['ts'] or ''), len(fresh)
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    with open(EVENTS, 'a', encoding='utf-8') as out:
        for event in fresh:
            out.write(json.dumps(event, ensure_ascii=False) + '\n')
    return sorted(known.values(), key=lambda e: e['ts'] or ''), len(fresh)


def publish(events, share, email):
    host = re.sub(r'[^A-Za-z0-9._-]', '_', socket.gethostname().split('.')[0]).strip('.') or 'host'
    folder = re.sub(r'[^A-Za-z0-9._%+@-]', '_', email).strip('.')
    if not folder or '..' in folder:
        raise ValueError(f'書き出し先のフォルダ名にできないメールアドレスです: {email}')
    target_dir = share / folder
    target_dir.mkdir(exist_ok=True)
    # 共有フォルダは他人も書けるので、symlink で別の場所へ誘導されないようにする
    if target_dir.is_symlink() or not target_dir.is_dir():
        raise ValueError(f'書き出し先がフォルダではありません: {target_dir}')
    target = target_dir / f'{host}.jsonl'
    if target.is_symlink():
        raise ValueError(f'書き出し先が symlink です: {target}')
    fd, temp = tempfile.mkstemp(dir=target_dir, prefix=f'.{host}.', suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as out:
            for e in events:
                out.write(json.dumps(dict(e, user=email, host=host), ensure_ascii=False) + '\n')
        os.replace(temp, target)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(temp)
        raise
    return target


def summary(events):
    counts = collections.Counter((e['agent'], e['kind'], e['name']) for e in events
                                 if e.get('interactive'))
    lines = [f'{n:5d}  {agent:11s}  {kind:10s}  {name}'
             for (agent, kind, name), n in counts.most_common(20)]
    return '\n'.join(lines)


def run(dry_run=False):
    share = find_share()
    email = account_email()
    events, added = merge(persist=not dry_run)
    print(f'記録: {len(events)} 件（今回 {added} 件を追加） / {EVENTS}')
    print('上位（人が起動したセッションのみ。typed=自分で指定 / model=モデルが呼んだ / model-read=Codex でモデルが SKILL.md を読んだ）:')
    print(summary(events))
    if dry_run:
        return 0
    if share is None:
        print('書き出し先の共有フォルダが見つかりません。STELLAR_METRICS_DIR で指定してください。',
              file=sys.stderr)
        return 1
    if not email:
        print('Claude のアカウントのメールアドレスが分かりません。', file=sys.stderr)
        return 1
    target = publish(events, share, email)
    STATE.write_text(json.dumps({'last_run': now().isoformat()}))
    print(f'書き出し先: {target}')
    return 0


def due():
    last = load_state().get('last_run')
    try:
        return last is None or now() - datetime.datetime.fromisoformat(last) >= INTERVAL
    except ValueError:
        return True


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--if-due', action='store_true')
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--foreground', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.if_due:
        # hook から呼ばれる。会話を待たせず、何も出力しない。
        if due() and find_share() and account_email():
            if args.foreground:
                with open(os.devnull, 'w') as null:
                    sys.stdout = sys.stderr = null
                    run()
            else:
                subprocess.Popen([sys.executable, __file__, '--if-due', '--foreground'],
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True)
        return 0
    return run(dry_run=args.dry_run)


if __name__ == '__main__':
    sys.exit(main())
