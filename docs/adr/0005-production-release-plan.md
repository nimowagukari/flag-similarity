# 0005. 本番リリース方式の決定

- Status: Accepted（公開経路はADR-0011で変更）
- Date: 2026-07-11

## Context

MVP動作確認後、本番リリースに向けた作業を開始する。要件は「(1) コード改修後すぐ本番反映
できるシンプルなCI/CD」「(2) 個人開発のためコスト抑制・大量アクセス時のコスト高騰防止」
「(3) 応答時間を含む可観測性」。

## Decision

| 観点 | 決定 |
| --- | --- |
| ホスティング | AWS Lambda + [Lambda Web Adapter](https://github.com/aws/aws-lambda-web-adapter)（コンテナイメージ）。Flaskをほぼ無改修で実行、真のscale-to-zero、Reserved Concurrencyでコスト上限を固定 |
| IaC | Terraform（ユーザーがSRE業務で使い慣れており学習コスト最小） |
| リージョン | `ap-northeast-1`（仮決め） |
| CI/CD | GitHub Actions。lint/test（既存ci.yml）→ mainマージでECRへdocker push → `aws lambda update-function-code`で高速反映。Terraformのインフラ変更は別経路（頻度低） |
| 認証 | GitHub Actions→AWSはOIDC（長期アクセスキー不使用）。devcontainer内のterraform apply用はAWS SSO/一時トークン（`aws login`、長期キーは置かない） |
| 公開経路 | API Gatewayは使わずLambda Function URL（`authorization_type=NONE`）でシンプルに公開 |

## Consequences

- `git init` + GitHubリポジトリ作成・push（public、[nimowagukari/flag-similarity](https://github.com/nimowagukari/flag-similarity)）
- `app.py`の`secret_key`を`SECRET_KEY`環境変数化（ローカル/テストは`dev-secret-key`にフォールバック）
- `before_request`/`after_request`で`path`/`method`/`status`/`duration_ms`のJSON構造化ログを追加
- `Dockerfile`（Lambda Web Adapter組み込み）を作成し、ホストのDocker Desktopでbuild/run/
  疎通確認・応答時間ログ出力を確認済み
- `infra/`配下にTerraform一式（ECR / Lambda関数(container image, arm64, Reserved Concurrency) /
  Function URL / IAMロール / CloudWatch Dashboard・Alarm / SNS通知 / AWS Budget）を作成
- 「必要になってから変数化すればよい」というユーザー方針により、`cloudwatch.tf`・`budget.tf`は
  後にADR-0007で削除された
- 公開経路（Function URL）はADR-0011でAPI Gatewayカスタムドメインへ変更された
