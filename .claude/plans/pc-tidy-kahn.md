# 国旗画像の高解像度化・マルチプラットフォーム対応

## Context

現在 `static/flags/{code}.png` はすべて **64×64px** の正方形アイコンで、`templates/base.html` の `.flag-image { width: 240px; height: 240px; }` で表示しているため、約3.75倍に引き伸ばされ「雑」に見える（スマホの高DPI画面ではさらに顕著）。

調査の結果、現在のベンダリング元 `gosquared/flags` は**そもそも64pxが最大サイズ**（GitHub上のsrcを確認、16/24/32/48/64pxのみ提供）であり、同じソースから大きい画像を取得する選択肢は存在しない。そのため画像ソース自体の変更が必要と判断した。

あわせて、ユーザーから以下2点の方針を確認済み:
- 表示は現状の「正方形に無理やり収める」アイコン風をやめ、**実物の国旗のアスペクト比**（国により2:3, 3:5等）をそのまま活かす表示に変更する（縦横比変更は確認済み・推奨案採用）
- **将来的に全世界の国旗（約249ヶ国）へ拡張する可能性**を見込んだ設計にする（現在は50ヶ国のみ）

これらを踏まえ、画像ソースをベクター(SVG)ベースの `hampusborgos/country-flags` に切り替え、Pythonでの一括ラスタライズ・パイプラインを新設する。

## 新しい画像ソース: `hampusborgos/country-flags`

- Public Domain（`package.json`: `"license": "PD"`）。README記載の通り「国旗自体は著作権保護の対象外」。Wikimedia Commons由来の正確な国旗デザイン
- `svg/{iso2小文字}.svg` に255ヶ国分のSVGが存在。**現在の50コードは全て存在することを確認済み**（コード変換・マッピング不要）
- SVGは国旗本来のアスペクト比（正方形パディングなし）
- リポジトリ公式のPNG書き出しはNode.js（`svgexport`+`imagemin`）ベースだが、本プロジェクトはPython専業方針（SPEC.md）のためNode/npmは導入せず、Pythonの `cairosvg` でラスタライズする

## 実装内容

### 1. アセットパイプライン

- `static/flags-svg/{code}.svg` として **255ヶ国分のSVGを一括ベンダリング**（軽量なベクターなので全量を持っても容量負担は小さく、将来の国拡張時に再取得不要になる）
- 一度きり/再実行可能なPythonスクリプト `scripts/generate_flag_pngs.py` を新設
  - 引数でコードのリスト（省略時は `data/flags.json` に載っている全コード）を受け取り、対象の `static/flags-svg/{code}.svg` を `cairosvg` で `static/flags/{code}.png` にラスタライズ
  - 出力サイズ: **横幅800pxに固定、高さは実アスペクト比に応じて自動計算**（`cairosvg.svg2png(..., output_width=800)`）。理由: フラットカラーのベクター素材はPNG化しても軽量（数十KB程度)、表示box（後述、幅上限320px前後を想定）に対し3倍DPRでも十分な解像度を確保できる余裕を持たせる
  - `PIL`で`optimize=True`を指定して保存し、ファイルサイズを抑える
  - **現時点でPNGを生成・コミットするのは `data/flags.json` に載っている50ヶ国分のみ**（未使用の200ヶ国分PNGでリポジトリ/Dockerイメージを肥大化させない）。国を追加する際は「SVGは既にベンダリング済みなのでコード追加後にスクリプトを対象コード指定で再実行するだけ」で済む設計とする
- 依存関係: `cairosvg` は `pyproject.toml` の `[dependency-groups] dev` に追加（既存の `pytest`/`ruff` と同じ扱い）。本番Dockerイメージは `uv sync --frozen --no-dev` のため影響なし
- devcontainerに `libcairo2`（cairosvgのランタイム依存）が未導入のため、`.devcontainer/Dockerfile` の `apt-get install` リストに追加し、再ビルドが必要になる旨を作業時に案内する

### 2. ライセンス表記

- `static/flags/LICENSE-flags.txt` を `hampusborgos/country-flags` 向けの内容に更新（Public Domain表記＋出典クレジット）。旧gosquared関連の記載は削除
- 生成済みPNG50枚を新ソースのもので上書き（gosquared由来のファイルは完全に置き換え）

### 3. テンプレート/CSS変更

`templates/base.html` の `.flag-image` を、正方形固定から実アスペクト比を活かすルールに変更する:

```css
.flag-image {
  display: block;
  max-width: min(320px, 90vw);
  width: 100%;
  height: auto;
  margin: 0 auto;
  border: 1px solid #ccc;
}
```

- `object-fit: contain` と正方形box指定は撤去（不要になる）
- 併せて既知の未対応課題（SPEC.md P2-5）である **viewport metaタグ追加**をこの機会に対応: `<head>` に `<meta name="viewport" content="width=device-width, initial-scale=1">` を追加
- `templates/quiz.html:17` / `templates/result.html:9` の `<img>` タグ自体は変更不要（クラス経由でスタイルが当たるため）

### 4. pHash計算への影響

- `flagquiz/similarity.py` / `flagquiz/flags.py` はコード変更不要（`image_path` は変わらず `static/flags/{code}.png` を参照、`imagehash.phash` は内部で32×32に縮小してから計算するため入力解像度は無関係）
- ただし50枚全てを同時に新ソースへ差し替えるため、pHashによる類似度の相対関係は変わりうる。`tests/test_similarity.py` の `test_similar_flags_are_closer_than_dissimilar_flags`（id/pl が近く、sa と遠い）は色構成の違いという本質的特徴に依存しているため通る可能性が高いが、**差し替え後に実際に `pytest` を回して確認**し、万一失敗したら別の実証しやすいペアに差し替える

### 5. テストへの影響

- `tests/test_flags.py` の `test_every_flag_has_an_image_file` はファイル存在チェックのみで解像度非依存 → 変更不要
- 画像サイズ（64x64等）を直接アサートしているテストは無し（確認済み）→ 上記similarity以外は無修正で通る想定

### 6. SPEC.mdへの追記

- 進捗表に「国旗画像を高解像度化・実アスペクト比表示に変更（画像ソースをgosquared/flagsからhampusborgos/country-flagsへ切替）」を追記し、決定理由（64pxが上限だった、SVGベースで将来の全世界拡張に対応しやすい等）を記録
- 「今後の論点」に、将来249ヶ国規模に拡張する場合は現行の誤答選択肢アルゴリズム（hard=0-2位/normal=3-14位/easy=15位以降のランク固定閾値）が見直し対象になりうる旨を一言添える（今回のタスク範囲外、対応はしない）

## 変更ファイル一覧

- 新規: `static/flags-svg/*.svg`（255ファイル）, `scripts/generate_flag_pngs.py`
- 更新: `static/flags/*.png`（50ファイル、内容差し替え）, `static/flags/LICENSE-flags.txt`
- 更新: `templates/base.html`（CSS + viewport meta）
- 更新: `pyproject.toml`（dev依存に`cairosvg`追加）, `uv.lock`
- 更新: `.devcontainer/Dockerfile`（`libcairo2`追加）
- 更新: `SPEC.md`

## 検証方法

1. `.devcontainer/Dockerfile` 更新後、devcontainerを再ビルド（`libcairo2`を反映）
2. `uv add --dev cairosvg` → `uv run python scripts/generate_flag_pngs.py` で50枚のPNGを再生成
3. `uv run pytest` （既存16件、特に`test_similarity.py`）・`uv run ruff check .` がグリーンであることを確認
4. `flask --app app run` でローカル起動し、ブラウザDevToolsでモバイル幅（375px程度）とデスクトップ幅の両方で `quiz.html`/`result.html` の国旗表示を目視確認（アスペクト比が正しく実物通りになっているか、ぼやけていないか）
5. 生成後の `static/flags/` の合計サイズ・個々のファイルサイズを確認し、極端な肥大化がないことを確認
