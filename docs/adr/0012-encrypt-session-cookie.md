# 0012. セッションCookieの正解平文化を解消（Fernet暗号化）

- Status: Accepted
- Date: 2026-07-21

## Context

Flaskの`session`はデフォルトで「署名付きだが暗号化はしていないBase64」。`/`にアクセスして
返る`Set-Cookie`をBase64デコードすると`{"correct_code":"ae","difficulty":"normal"}`が
そのまま見える状態だった（実機で確認済み）。ブラウザの開発者ツールでCookieを見るだけで
正解が分かるため、クイズとして成立しない。技術に明るい層（SRE/インフラ界隈）に宣伝するなら
真っ先に気づかれ、信頼を損なうリスクがあった（「宣伝前のリスク洗い出し」P1-1）。

対応案は2つ検討した:

- (a) Cookie自体をFernetで暗号化する
- (b) 出題IDのみをクライアントに渡し、正解はサーバー側メモリに保持する

(b)はLambdaが複数インスタンスに分散実行されるため、出題時と回答時で別インスタンスに
割り振られると誤判定/エラーになりうると判断。共有ストア(DynamoDB等)を使えば解決するが、
追加インフラ・コストを避けたい方針（ADR-0007）と衝突するため不採用とした。

## Decision

(a) Cookie自体をFernetで暗号化する方式を採用する。`flagquiz/crypto.py`に
`build_fernet(secret_key)`を追加し、既存の`SECRET_KEY`からFernet鍵を導出する（鍵管理を
増やさないための簡略化）。`app.py`の`session["correct_code"]`（平文）を
`session["correct_token"]`（`FERNET.encrypt`した値）に変更し、`/answer`側で
`FERNET.decrypt`して復号する。依存関係に`cryptography`を追加（`uv add cryptography`）。

## Consequences

- テスト（`tests/test_app.py`）もセッションから直接`correct_code`を読む箇所を
  `FERNET.decrypt`経由に修正し、Set-Cookieに正解の平文が含まれないことを検証する
  回帰テストを追加。`pytest`（16件）・`ruff check .`はグリーン
- 本番反映は手動で`docker build`→ECR `bootstrap`タグへpush→`aws lambda update-function-code`
  を実施。ECRはタグ可変(MUTABLE)だがLambdaは一度解決したdigestをキャッシュしタグの向き先
  変更を自動追随しないため、同じ`:bootstrap`タグに新イメージをpushしただけでは反映されず、
  `update-function-code`の実行が必須と判明
- update後の1回目のリクエストはコールドスタートで10秒タイムアウトし500応答になったが、
  これはADR-0015で対応した既知の問題であり2回目以降は200で安定
- 本番URLで出題→回答のE2E疎通を確認し、Set-Cookieに`correct_token`（暗号化済み）のみが
  含まれ正解の平文が出ないことも確認済み
