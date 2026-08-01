# 0011. 公開経路をFunction URLからAPI Gateway+カスタムドメインへ変更

- Status: Accepted
- Date: 2026-07-19

## Context

ADR-0005ではLambda Function URL（`authorization_type=NONE`）でのシンプルな公開を選んでいた。

## Decision

Lambda Function URLを廃止し、API Gateway (HTTP API) + カスタムドメインでの公開に変更する。
`infra/api_gateway.tf`を新設し、`domain_name`/`acm_certificate_arn`変数を設定すると
カスタムドメインが有効になる構成とする（未設定時はexecute-apiのデフォルトエンドポイントの
みで公開）。ACM証明書の発行・DNS検証やDNSレコード作成はこのTerraformの管理対象外とし
（ADR-0009の`github_oidc_provider_arn`と同じ考え方）、証明書ARNを外部から受け取る形にして
責務を分離する。

## Consequences

- `flag-similarity.nimowagukari.net`ドメインを取得し、Terraform apply・カスタムドメインでの
  curl疎通確認（200応答）まで完了
- CI/CD経由での反映時間確認は`deploy.yml`が未着手のため未実施
- 後にADR-0018でAPI Gateway側にスロットリング設定が追加された
