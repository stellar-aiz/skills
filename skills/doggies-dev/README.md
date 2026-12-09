# doggies-dev family

doggies の plugin を作る人のための道具。doggies の clone と plugin の repo を両方手元に
持っている人を対象にする。共通契約（`contracts/`）は持たず、各スキルが自己完結する。

## 含まれるスキル

| スキル | 役割 |
|---|---|
| `plugin-review` | plugin と doggies の決まりの重複・食い違い・越境を指摘する（read-only） |

## 使い方

```
/doggies-dev:plugin-review <plugin の repo のパス> [doggies の clone のパス]
```

doggies の clone のパスは省略でき、省略すると自動で探す。

## インストール

[root README](../../README.md#インストール更新削除) のplugin手順で
`doggies-dev@stellar-skills` を導入する。
