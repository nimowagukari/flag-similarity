# 0020. 事前計算済みハッシュのコミット対象化を撤回

- Status: Accepted
- Date: 2026-07-25

## Context

ADR-0019で`data/flag_hashes.json`をコミット対象としたが、「元データがPNGである以上、これも
ある意味PNG/SVGと同じ二重管理では」という指摘があった。実際、`data/flag_hashes.json`は
`static/flags/*.png`から一意に計算できる生成物であり、ADR-0016で採った考え方（生成元のみ
コミットし、生成物はビルド時に作る）と矛盾していた。

## Decision

- `data/flag_hashes.json`を`.gitignore`に追加しコミット対象外に変更（`static/flags/*.png`と
  同じ扱い）。ローカルの生成済みファイル自体は残るため、`git rm --cached`は不要（元々
  コミットしていなかったため）
- `Dockerfile`の`flag-builder`ステージに`RUN uv run python scripts/generate_flag_hashes.py`を
  追加し、`generate_flag_pngs.py`の直後でPNGから続けてハッシュを生成。ランタイムステージ側は
  `COPY data/ ./data/`（ディレクトリ丸ごと）をやめ、`COPY data/flags.json ./data/flags.json`
  （コミット対象のソースデータ）と
  `COPY --from=flag-builder /build/data/flag_hashes.json ./data/flag_hashes.json`
  （ビルド時生成物）に分離し、`flag_hashes.json`が確実にビルド時生成の最新版になるようにした
- `.github/workflows/ci.yml`にも`generate_flag_pngs.py`の直後に`generate_flag_hashes.py`の
  実行ステップを追加

## Consequences

- `tests/test_similarity.py::test_precomputed_hashes_are_not_stale`（ADR-0019）はそのまま
  維持。CI/Docker上では常に生成直後なので厳密には「古さ」の検知にはならないが、ローカル
  開発時（国旗データ/画像を変更したのに`generate_flag_hashes.py`の再実行を忘れた場合）の
  検知には引き続き有効
- `pytest`（17件）・`ruff check .`はグリーン。Dockerイメージの実際のbuildはdevcontainerに
  `docker`コマンドが無く検証できないため、既存の運用通りホスト側での確認が必要
