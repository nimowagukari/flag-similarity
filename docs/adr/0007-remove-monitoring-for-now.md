# 0007. 監視・コストアラート機能の一時削除

- Status: Accepted
- Date: 2026-07-12

## Context

ADR-0005で作成したTerraform構成には、`cloudwatch.tf`（SNS/Alarm/Dashboard）・
`budget.tf`（AWS Budget）を含んでいた。「必要になってから変数化すればよい、まずは動くもの
のリリースを優先したい」というユーザー方針が示された。

## Decision

- `cloudwatch.tf`（SNS/Alarm/Dashboard）・`budget.tf`（AWS Budget）を丸ごと削除する。
  監視・コストアラートはリリース後に追加する
- `variable`は`aws_region`/`project_name`/`github_repository`（フォーク時に最初に書き換える
  はずの値）のみ残し、`image_tag`/`lambda_memory_size`/`lambda_timeout`/`reserved_concurrency`/
  `log_retention_days`/`ecr_keep_images`/`github_deploy_branch`/`create_github_oidc_provider`/
  `existing_github_oidc_provider_arn`等はハードコードに変更（値を変える際は該当`.tf`を直接
  編集する運用）

## Consequences

- リリース直前・宣伝前に最低限のCloudWatch Alarm（Lambda Errors）・AWS Budgetのコスト
  アラートを再整備する必要がある、と「宣伝前のリスク洗い出し」でP1-3として記録された
- その後、CloudWatch Alarm・AWS Budgetは別リポジトリで整備済み。本リポジトリの
  Terraform（`infra/`）では引き続き管理対象外のまま
