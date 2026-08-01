# 0016. SVG/PNGの二重管理を解消（PNGのビルド成果物化）

- Status: Accepted
- Date: 2026-07-25

## Context

`static/flags-svg/*.svg`（生成元、ADR-0013）と`static/flags/*.png`（生成物）の両方を
git管理・コミットする運用だと、同じ国旗データを二重に持つことになりリポジトリサイズも
無駄に肥大化する。「PNGはビルド成果物として扱い、コミットしない」方針に変更したいという
要望があった。

## Decision

- `static/flags/*.png`を`.gitignore`に追加し、git管理対象から除外（`git rm --cached`済み。
  ファイル自体はローカルには残る）。`static/flags-svg/*.svg`（生成元）と
  `static/flags/LICENSE-flags.txt`は引き続きコミット対象
- ローカル検証時: 従来通り`uv run python scripts/generate_flag_pngs.py`を手動実行して
  PNGを生成する（`data/flags.json`やベンダリング済みSVGを更新した際は再実行が必要）
- 本番稼働環境（Lambda＆Dockerコンテナ）: `Dockerfile`をマルチステージビルドに変更。
  `flag-builder`ステージ（python:3.12-slim + libcairo2 + `uv sync --frozen`でcairosvgを
  含めてインストール）でSVGからPNGを生成し、ランタイムステージ（`uv sync --frozen --no-dev`）
  には生成済みPNGのみを`COPY --from=flag-builder`でコピーする。cairosvg/libcairo2は
  ビルド時専用でランタイムイメージには含まれない
- CI（`.github/workflows/ci.yml`）にも`libcairo2`インストール＋PNG生成ステップを追加

## Consequences

- ゼロから（SVGのみの状態から）`scripts/generate_flag_pngs.py`を再実行して255枚のPNGが
  生成され、`pytest`が通ることをローカルで確認済み

### 本番反映時に判明した問題: Dockerビルドの失敗

ホスト側で実際に`docker build`したところ、`flag-builder`ステージの
`RUN uv run python scripts/generate_flag_pngs.py`が
`FileNotFoundError: [Errno 2] No such file or directory: '/build/static/flags/jp.png'`で
失敗した。原因は、スクリプトがPNG出力先`static/flags/`ディレクトリが既に存在する前提で
書かれていたこと。ローカル/CIでは`LICENSE-flags.txt`がgit管理されておりチェックアウト時に
ディレクトリが自然に存在するため気づかれなかったが、Dockerの`flag-builder`ステージは
`static/flags-svg/`と`scripts/`のみをCOPYしており`static/flags/`自体をCOPYしていないため、
ディレクトリが存在しなかった。

**対応**: `scripts/generate_flag_pngs.py`の`main()`冒頭で
`PNG_DIR.mkdir(parents=True, exist_ok=True)`を実行し、出力先ディレクトリが無い状態でも
動くように修正。ローカルで`static/flags/`ディレクトリごと退避した状態から再実行し解消を
確認、ホスト側での`docker build`成功も確認済み。
