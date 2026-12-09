---
name: collect-agent-usage
description: Agent usage. Claude Code と Codex の skill 呼び出し回数を手元の会話ログから集計し、同期済み共有フォルダの portal/metrics/agents/ へいますぐ書き出すとき、または書き出す前に中身を確かめるときに使う。
argument-hint: "[--dry-run]"
---

# collect-agent-usage — skill の呼び出し回数を portal/metrics/agents/ へ書き出す

ふだんは plugin の hook が、セッション開始時に前回から 7 日以上経っていれば裏で同じ処理を
する。このスキルはそれを**いますぐ**手で行う。

## 書き出し先

- SharePoint などを同期した手元のフォルダの中の **`portal/metrics/agents/`**。
  ファイルは `portal/metrics/agents/<メールアドレス>/<マシン名>.jsonl`。
- 環境変数 `STELLAR_METRICS_DIR` があれば、それを `portal/metrics/agents/` の場所として使う。
- 無ければスクリプトが `~/Library/CloudStorage/` と `~/` の 1〜2 段下から
  `portal/metrics/agents` を探す。実体が 1 か所に決まらなければ書き出さない。

## 手順

1. この SKILL.md と同じフォルダの `scripts/collect.py` を使う。引数に `--dry-run` があれば、
   次を実行して結果をそのまま見せて終わる（何も書かない）。

   ```sh
   python3 <この SKILL.md のフォルダ>/scripts/collect.py --dry-run
   ```

2. 無ければ、引数なしで同じスクリプトを実行する。
3. 結果を短く伝える: 記録の件数・今回追加した件数・上位の skill・書き出し先のパス。
4. 「共有フォルダが見つからない」で止まったら、利用者に手元の `portal/metrics/agents`
   フォルダの場所を聞き、`STELLAR_METRICS_DIR=<そのパス>` を付けて再実行する。hook でも
   使うように、`~/.claude/settings.json` の `env` に同じ値を足すことを提案する
   （足すのは利用者の了承後）。
5. 書き出し先のフォルダ名は Claude のアカウントのメールアドレス（無ければ Codex のアカウントの
   メールアドレス）。仕事用と違うアドレスになる場合は、`STELLAR_METRICS_EMAIL` で指定する。

## 書き出すもの

- 読む会話ログは Claude Code（`~/.claude/projects/`）と Codex（`~/.codex/sessions/`・
  `archived_sessions/`）。Codex しか使っていなくても、このスキルの手順で実行できる。
- 記録するのは skill の名前・時刻・種類（`typed`＝自分で指定 / `model`＝モデルが呼んだ /
  `model-read`＝Codex でモデルが SKILL.md を読んだ、推定）・どちらのツールか・起動元・版・
  会話の ID だけ。引数・作業フォルダ・会話の本文は記録しない。
- 自分のファイルだけを丸ごと置き換え、他人のファイルには触れない。
- 会話ログは既定で約 30 日で消えるため、手元の `~/.claude/stellar-metrics/events.jsonl` に
  積み上げてから書き出す。このファイルは消さない。
