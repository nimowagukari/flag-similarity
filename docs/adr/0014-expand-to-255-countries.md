# 0014. 国旗データを255ヶ国へ拡張

- Status: Accepted
- Date: 2026-07-25

## Context

ADR-0013の画像高解像度化に伴い`static/flags-svg/`へ`hampusborgos/country-flags`の全255
ヶ国・地域分のSVGをベンダリング済みだったため、`data/flags.json`（当時50ヶ国、ADR-0003）
もこれに合わせて拡張したいという要望があった。

## Decision

- `data/flags.json`を255件に拡張。既存50件の`name_ja`/`name_en`はそのまま維持し、残り205件を
  新規追加。英語名の元データは`hampusborgos/country-flags`の`countries.json`（ISO 3166コード→
  英語名マッピング）を参照しつつ、ISO公式の長い正式名称ではなく、既存50件のスタイルに合わせた
  一般的な通称に変換。日本語名は標準的な通称表記で用意
- 255件には国連加盟国以外の地域・属領（香港・マカオ・台湾・プエルトリコ・イギリスの構成国
  `gb-eng`/`gb-sct`/`gb-nir`/`gb-wls`、南極・ヨーロッパ連合(`eu`)等）も含む。「255ヶ国全部に
  拡張」を明示的に選んだユーザーの意図に沿い、絞り込みは行っていない
- `scripts/generate_flag_pngs.py`を引数なしで再実行し、255ヶ国分すべての`static/flags/*.png`
  を生成
- `flagquiz/question.py`の誤答選択肢選定アルゴリズム（ADR-0003、hard/normal/easyのランク区分）
  は国数に依存しないロジックのため無修正で動作

## Consequences

- 生成後の合計サイズは約5.1MB（`static/flags-svg/`は約4.1MB）で、Dockerイメージへの影響は
  許容範囲と判断
- `tests/test_flags.py`の`test_load_flags_returns_all_entries`を`assert len(flags) == 255`に更新
- `pytest`（16件）・`ruff check .`はグリーン
- 本番反映時に「コールドスタートの連続タイムアウト」が発生（ADR-0015参照）
