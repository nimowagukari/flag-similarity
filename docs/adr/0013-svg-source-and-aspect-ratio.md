# 0013. 国旗画像の高解像度化・実アスペクト比表示への変更

- Status: Accepted
- Date: 2026-07-25

## Context

国旗画像が64×64pxの正方形アイコンで、240×240pxのCSS boxに約3.75倍に引き伸ばして表示して
いたため「解像度が低く雑に見える」問題があった。調査の結果、当時の画像ソース
`gosquared/flags`（ADR-0003）はそもそも64pxが提供最大サイズ（16/24/32/48/64pxのみ）で、
同ソースからの解像度向上は不可能と判明。加えてマルチプラットフォーム（PC・スマホ）表示の
観点で`viewport` metaタグが無い問題（「宣伝前のリスク洗い出し」P2-5）も併せて解消したいという
要望があった。

## Decision

- 画像ソースを`gosquared/flags`（PNG、64px上限）から`hampusborgos/country-flags`
  （Public Domain、SVGベース、Wikimedia Commons由来、255ヶ国収録）へ切替。
  `static/flags-svg/*.svg`として255ヶ国分を一括ベンダリング（将来の対象国拡張に備え、
  未使用分も含め先にベンダリングしておく方針）
- `scripts/generate_flag_pngs.py`（新規）でSVGを`cairosvg`によりPNG化（横幅800px固定、
  高さは実アスペクト比に応じ自動）
- `cairosvg`は`pyproject.toml`の`[dependency-groups] dev`に追加（本番Dockerイメージは
  `uv sync --frozen --no-dev`のため影響なし）。devcontainer側は`libcairo2`
  （cairosvgのランタイム依存）が必要
- 表示は正方形box（`width/height: 240px` + `object-fit: contain`）をやめ、実物の国旗の
  アスペクト比をそのまま活かす表示に変更（`templates/base.html`の`.flag-image`を
  `max-width: min(320px, 90vw); width: 100%; height: auto;`に変更）
- 同じタイミングで`<meta name="viewport" content="width=device-width, initial-scale=1">`を
  追加し、P2-5（モバイル表示未最適化）を解消

## Consequences

- pHash計算（`flagquiz/similarity.py`）は画像パス・拡張子とも変更不要
  （`imagehash.phash`が内部で32×32に縮小するため入力解像度に非依存）
- 生成後のPNG合計サイズは約650KB（50ヶ国、旧: 約208KB）で、Dockerイメージへの影響は軽微
- `pytest`・`ruff check .`はグリーン。ローカルで`flask run`起動・curlでの画像取得・
  CSS反映を確認済み
- P2-5は本ADRで解消済み
