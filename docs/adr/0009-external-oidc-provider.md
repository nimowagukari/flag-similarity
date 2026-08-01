# 0009. IAM OIDCプロバイダをTerraform管理外化

- Status: Accepted
- Date: 2026-07-18

## Context

`infra/iam.tf`で`aws_iam_openid_connect_provider.github`（GitHub Actions用OIDCプロバイダ、
`token.actions.githubusercontent.com`）をTerraformの管理対象としていたが、IAM OIDCプロバイダは
AWSアカウント内で1つしか作成できないため、他のstack/リポジトリと衝突する可能性があった。

## Decision

`aws_iam_openid_connect_provider.github`をこのTerraformの管理対象から外す。新しく
`github_oidc_provider_arn`変数を追加し、既存プロバイダのARNを外部から渡す方式に変更する。
プロバイダ未作成の場合の`aws iam create-open-id-connect-provider`手順は`infra/README.md`の
「前提条件」に記載する。

## Consequences

- 複数リポジトリ/stackが同一AWSアカウントを使う場合でも、OIDCプロバイダの重複作成による
  衝突を避けられる
- `infra/outputs.tf`の`lambda_function_name`も同時期（2026-07-18）に削除。値が
  `var.project_name`と同一で重複であり、README.mdや今後の`deploy.yml`からも参照される見込みが
  ないと判断（`deploy.yml`はTerraformを都度実行しない軽量デプロイ経路のため、Lambda関数名は
  `terraform output`ではなく既知の`project_name`の値を直接使う想定）
