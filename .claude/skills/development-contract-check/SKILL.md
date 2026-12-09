---
name: development-contract-check
description: |
  development family の rail（共通 interface）と各駅 template（issue/grill/tackle/uat の
  references/）の間の「意味的ドリフト」を検査する保守用 skill。grep では捕れない
  ①rail 所有アンカーの再掲（DRY 違反）②lineage マップの破れ を LLM が判定する。
  機械的検査（rail コピー一致 / 参照リンク存在）は `sync-contract.sh --check` に委ね、
  本 skill はその結果も取り込んで一枚のレポートにする。
  rail/template を編集した後、または「契約ドリフトを確認したい」ときに `/development-contract-check` で呼ぶ。
  本 skill は `.claude/skills/` 配下の repo 保守ツール。git track されるが配布ツリー
  （`skills/<namespace>/`）の外なので plugin としては配布されない。
---

# development-contract-check — rail ↔ 各駅 template のドリフト検査

development family の契約は 2 層に分かれる:

- **各駅 template**（`skills/development/{issue,grill,tackle,uat}/references/*.ja.md`）= 各 skill の
  **出力の完全形**。各 skill が所有し、自己完結する（runtime で rail を読まない・配布される）。
- **rail**（`skills/development/contracts/rail.md`）= 駅間の **整合契約**。貫通語彙の正準名・lineage・
  不変条件を一元管理する保守側の基準。**sync されず配布もされない**（保守者と本 skill だけが読む）。

この 2 層は byte 一致では守れない（各 template は自分の役割の視点で自由に書く）。守るべきは
**consistency**＝「自己完結した 4 出力が、rail の正準名・lineage・不変条件と食い違っていないか」。

## 検査の二層

### 機械層（`sync-contract.sh --check` に委譲）

本 skill は自分で再実装せず、これを呼んで結果を取り込む:

1. 同期される契約（env / interaction / fleet-manifest / codex-lane ＋ codex・provisioner schema）のコピーが
   各 `references/` と一致するか（`cmp`）
2. 各駅 template が存在し空でないか（出力仕様の欠落検知）
3. 各駅 SKILL.md が自駅 template を参照しているか（孤児 template の検知）

```
skills/development/scripts/sync-contract.sh --check
```

rail.md は sync されない（保守契約なので source を直接読む）。

### 意味層（本 skill が LLM で判定）

grep では原理的に捕れない 2 種を、rail と各駅 template を読み比べて判定する:

- **A. 再掲ドリフト（DRY 違反）**: 各駅 template が、rail §1 が唯一定義すべき貫通語彙
  （X/Y の定義、`確定方法` の enum、AC-n のタグ文法）や rail §2 の lineage を、参照でなく
  **書き写して**いないか。書き写しは将来ドリフトの種なので検出する。
  （「参照」= rail への明示リンク＋語彙名の使用のみ。「再掲」= 定義本体・enum 値・文法の複製。）
- **B. lineage 破れ**: 各駅 template が宣言する「由来（親ノード）」が、rail §2 の lineage マップと
  矛盾していないか。例: PR template の `目的` が `A.期待動作` 由来でなく別ノードを指していたら破れ。
  撒く駅で生まれた貫通語彙（X/Y/AC-n/確定方法）が、回収する駅の template で受け取られているか。
- **C. 委譲契約の非対称**: 委譲契約（`fleet-worker-prompt.md` / `delegation-policy.md`）で、
  検収基準・完了報告にだけ要求され、委譲プロンプト本文（委譲先に実際に渡る節）に
  先貼りされていない成果物条件が無いか（rail §3「委譲契約の対称性」）。あわせて、
  プロンプトに直貼りされた pr-body 固定見出しが `tackle/references/pr-body.{ja,en}.md` の
  セクション構成と一致しているか（直貼りの鮮度）。

## 手順

1. **rail を読む**: `skills/development/contracts/rail.md`（§1 貫通語彙 / §2 lineage / §3 不変条件）。
2. **各駅 template を読む**:
   - `skills/development/issue/references/issue-body.ja.md`
   - `skills/development/grill/references/grill-augment.ja.md`
   - `skills/development/tackle/references/pr-body.ja.md`
   - `skills/development/uat/references/uat-comment.ja.md`
   委譲契約も読む:
   - `skills/development/fleet/references/fleet-worker-prompt.md`
   - `skills/development/dispatch/references/delegation-policy.md`
3. **機械層を回す**: `sync-contract.sh --check` を実行し、結果（drift / rail-unlinked）を控える。
4. **意味層を判定**: 各駅 template について A（再掲）と B（lineage）を、
   委譲契約について C（非対称）を検査。
5. **レポート**: 下記の固定セクションで出力（rail §3 の固定セクション原則に従う。空節は「特になし」）。

## 出力フォーマット（固定セクション）

```
## 機械層（sync-contract.sh --check）
<PASS / 検出された drift・rail-unlinked を列挙。問題なければ「特になし」>

## 再掲ドリフト（DRY 違反）
<駅ごとに、rail 所有アンカーを再掲している箇所。なければ「特になし」>

## lineage 破れ
<駅ごとに、rail §2 と矛盾する由来宣言・貫通語彙の受け取り漏れ。なければ「特になし」>

## 委譲契約の非対称
<検収基準にだけあり prompt 本文に無い成果物条件 / 直貼り見出しと template の不一致。
なければ「特になし」>

## 総評
<rail と 4 駅 template が interface conformance を保っているか。次に直すべき箇所の優先順。>
```

## 原則

- **機械的検査は再実装しない**。`sync-contract.sh --check` を真実とし、本 skill は意味層に専念する。
- **rail を正とする**。template と rail が食い違ったら、原則 template を rail に合わせる
  （rail は唯一定義サイト）。ただし rail 側の定義漏れが原因なら、その旨を総評に書く。
- **read-only**。本 skill は検査のみ。修正は提案に留め、適用は人間が判断する。
