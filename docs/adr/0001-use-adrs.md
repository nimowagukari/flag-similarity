# 0001. ADRを意思決定記録として採用する

- Status: Accepted
- Date: 2026-08-01

## Context

これまで`SPEC.md`という単一ファイルに、確定した仕様と「背景→決定→確認済み」形式の
変更履歴を時系列で混在させて記録してきた。ファイルが肥大化し、「今の仕様がどうなって
いるか」を知りたい場合と「なぜそうなったか」を知りたい場合の両方で同じ長大なファイルを
読む必要がある状態になっていた。

## Decision

`SPEC.md`は「現在の仕様」のみを記述するファイルとして再定義し、過去の意思決定・変更履歴は
`docs/adr/`配下にADR (Architecture Decision Record) として1決定1ファイルで切り出す。
各ADRは以下の形式を基本とする。

```markdown
# NNNN. タイトル

- Status: Accepted / Superseded by ADR-XXXX
- Date: YYYY-MM-DD

## Context
## Decision
## Consequences
```

ある決定が後続の決定で置き換えられた場合は、元のADRのStatusを`Superseded by ADR-XXXX`と
更新する（決定の一部のみが置き換えられた場合はConsequencesに注記する）。

## Consequences

- 既存の`SPEC.md`の内容を、この形式に沿って`docs/adr/0002`以降へ分割した
- 今後の仕様変更・技術的決定は、`SPEC.md`（現在の仕様）の更新とあわせて新しいADRを追加する運用とする
- ADR一覧は`docs/adr/README.md`に集約する
