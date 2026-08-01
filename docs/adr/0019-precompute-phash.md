# 0019. pHashの事前計算化

- Status: Accepted（コミット対象化はADR-0020で撤回）
- Date: 2026-07-25

## Context

起動のたびに255枚全ての国旗画像からpHashを再計算する設計（ADR-0003）が、ADR-0015の
リソース増強（`memory_size`引き上げ）だけでは根本解決にならないコスト源として残っていた。
国数をさらに増やす場合に備え、事前計算済みハッシュ値をJSONで同梱する方式へ見直す。

## Decision

- `scripts/generate_flag_hashes.py`（新規）で`static/flags/*.png`から`imagehash.phash`を
  計算し、`data/flag_hashes.json`（コード→16進文字列、255件）に書き出す。
  `scripts/generate_flag_pngs.py`と同様、`flagquiz`パッケージに依存しない自己完結スクリプト
  として実装（スクリプトを直接実行した際に`flagquiz`がsys.pathに乗らない問題を避けるため）
- `flagquiz/similarity.py`に`load_hashes()`を追加し、`data/flag_hashes.json`を読み込んで
  `imagehash.hex_to_hash()`で`ImageHash`オブジェクトに復元する。`app.py`の起動時処理を
  `HASHES = compute_hashes(FLAGS)`（毎回計算）から`HASHES = load_hashes()`（JSON読み込みのみ）
  に変更
- `compute_hashes()`自体は`scripts/generate_flag_hashes.py`向け・テスト向けに残す
- `data/flag_hashes.json`は当初コミット対象とした（`static/flags-svg/*.svg`と同様の理由）が、
  同日中にADR-0020で撤回された
- 併せて、事前計算化によりコールドスタート時のCPU負荷が下がる見込みのため、
  `infra/lambda.tf`の`memory_size`を1024→512MBに引き下げ（ADR-0015で1024に引き上げた値を
  戻す形）

## Consequences

- `tests/test_similarity.py::test_precomputed_hashes_are_not_stale`で`load_hashes()`の内容が
  画像から計算し直した値と一致することを検証し、事前計算値が古くなっていれば検知できるように
  した
- `Dockerfile`は無修正で動作する（`data/`ディレクトリは既に`flag-builder`ステージ・
  ランタイムステージ双方で`COPY data/ ./data/`されているため）→ この点は後にADR-0020で変更
- `pytest`（17件）・`ruff check .`はグリーン。ローカルで`scripts/generate_flag_hashes.py`を
  実行し255件のハッシュ生成を確認済み
- `infra/lambda.tf`の`memory_size`引き下げの実測確認はユーザーが`terraform apply`実施後に
  本番のコールドスタート応答時間で確認予定だった
