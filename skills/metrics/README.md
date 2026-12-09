# metrics family

メンバーごとの Claude Code と Codex の skill 呼び出し回数を、各自の手元で集計し、同期済みの
共有フォルダへ集める。サーバは使わない。週 1 回の自動実行は Claude Code の hook だけで動く。
Codex しか使わない人は、当面 `collect.py` を手で実行する。

## 含まれるもの

| 種類 | 名前 | 役割 |
|---|---|---|
| hook | SessionStart | 前回から 7 日以上経っていれば、裏で集計して書き出す |
| スキル | `collect-agent-usage` | 同じ集計をいますぐ行う。`--dry-run` で書き出さずに中身を見る |

## 集まり方

1. 各自の会話ログから skill の呼び出しを抜き出す。
   - Claude Code（`~/.claude/projects/**/*.jsonl`）: 打った slash command と、モデルが Skill ツールで呼んだもの。
   - Codex（`~/.codex/sessions/`・`archived_sessions/`）: `$skill` で指定したものと、モデルが導入済みの
     `SKILL.md` をシェルで読んだもの（Codex にはスキルを呼ぶ道具が無いので推定）。
2. 手元の `~/.claude/stellar-metrics/events.jsonl` に、まだ無いものだけを追記する
   （会話ログは約 30 日で消えるため、ここに積み上げる）。
3. 共有フォルダの `portal/metrics/agents/<メールアドレス>/<マシン名>.jsonl` を丸ごと置き換える。

書き出し先は、同期済みフォルダの中から `portal/metrics/agents` を自動で探す。見つからない・
複数ある場合は、環境変数 `STELLAR_METRICS_DIR` で指定する。

## 記録する項目

`id` / `agent`（`claude-code` か `codex`）/ `ts` / `kind` / `name` / `entrypoint` / `sidechain` /
`interactive` / `version` / `session` / `user` / `host`。引数・作業フォルダ・会話の本文は記録しない。

- `kind`: `typed`＝自分で指定した / `model`＝モデルが呼んだ（Claude Code）/
  `model-read`＝モデルが SKILL.md を読んだ（Codex、推定）。
- `interactive`: 人が起動したセッションなら true。自動実行・サブエージェント・
  Claude Code から呼ばれた Codex は false。集計はこれで絞る。

## インストール

[root README](../../README.md#インストール更新削除) のplugin手順で
`metrics@stellar-skills` を導入する。python3 が必要。
