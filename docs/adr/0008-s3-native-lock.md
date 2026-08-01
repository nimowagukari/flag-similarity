# 0008. Terraform state管理をS3ネイティブロックへ簡略化

- Status: Accepted
- Date: 2026-07-12

## Context

Terraformのstate管理は、当初「S3バックエンド＋DynamoDBロック」を想定していた。

## Decision

Terraform 1.10+で追加されたS3ネイティブロック機能（`use_lockfile = true`）を使う方式に
簡略化する。DynamoDBテーブルが不要になりコスト・管理対象を削減できる。

state用S3バケット自体の作成はTerraform/READMEの対象外とし、「バケットが作成済み・
アクセス可能であること」を前提条件として`infra/README.md`に明記する（バケット管理は
別リポジトリ/別手段で行う想定のため）。ECRの初回イメージpush（Lambda関数がイメージ参照
必須のため）の手順は引き続き`infra/README.md`に記載する。

backend設定は`versions.tf`に直書きせず`-backend-config=backend.hcl`で注入する方式とし、
`backend.hcl.example`をテンプレートとして同梱する。

## Consequences

- DynamoDBロックテーブルの作成・管理が不要になった
- `infra/README.md`にセットアップ手順を記載
