# infra/ — Terraform (AWS Lambda + Lambda Web Adapter)

flag-similarity を AWS Lambda（コンテナイメージ + [Lambda Web Adapter](https://github.com/aws/aws-lambda-web-adapter)）+ API Gateway (HTTP API) で動かすためのTerraform一式。

現在の構成は [../SPEC.md](../SPEC.md) の「本番インフラ」を参照。背景・経緯は
[../docs/adr/](../docs/adr/README.md) のADR-0005（本番リリース方式の決定）・
ADR-0008（S3ネイティブロック）・ADR-0009（IAM OIDCプロバイダの管理外化）・
ADR-0011（API Gatewayカスタムドメイン）・ADR-0018（レート制限）・
ADR-0021（アクセスログ有効化）・ADR-0022（回答履歴のTurso永続化）を参照。

## 構成

| ファイル | 内容 |
| --- | --- |
| `versions.tf` | Terraform/プロバイダバージョン、S3バックエンド宣言（値は空。initで注入） |
| `variables.tf` | `aws_region` / `project_name` / `github_repository` / `github_oidc_provider_arn` / `domain_name` / `acm_certificate_arn` / `turso_database_url` / `turso_auth_token` のみ変数化。それ以外の設定値（メモリサイズ、Reserved Concurrencyなど）は各`.tf`にハードコード（変更したい場合はコードを直接編集する） |
| `provider.tf` | AWSプロバイダ、default_tags |
| `ecr.tf` | アプリのコンテナイメージ用ECRリポジトリ・ライフサイクルポリシー |
| `lambda.tf` | Lambda関数(container image, arm64)・ロググループ |
| `api_gateway.tf` | API Gateway (HTTP API) + Lambda統合、アクセスログ用ロググループ、カスタムドメイン(`domain_name`設定時のみACM証明書・Route53レコードを作成) |
| `iam.tf` | Lambda実行ロール、GitHub Actionsデプロイロール（OIDCプロバイダ自体はこのTerraformの管理対象外。下記「前提条件」参照） |
| `outputs.tf` | API GatewayのURLなど、apply後に必要な値 |

CloudWatch Alarm・AWS Budgetは別リポジトリで管理しており、このTerraformの管理対象外（経緯は[ADR-0007](../docs/adr/0007-remove-monitoring-for-now.md)参照）。

このリポジトリをフォークして自分のAWSアカウントにデプロイする場合は、`project_name` / `github_repository` / `github_oidc_provider_arn` を必ず自分の値に変更してください（ECRリポジトリ名やLambda関数名の衝突回避、OIDCの信頼範囲を自分のリポジトリに限定するため）。それ以外の値（メモリサイズ・タイムアウト・Reserved Concurrencyなど）を変えたい場合は、該当する`.tf`ファイルを直接編集する。

### カスタムドメイン

`domain_name` / `acm_certificate_arn` を設定すると、API GatewayのデフォルトURL(execute-api)に加えてカスタムドメインでの公開が有効になる。未設定（空文字のまま）の場合はexecute-apiのデフォルトURLのみで公開される。

ACM証明書の発行・DNS検証、および公開後のDNSレコード（Aレコード/Alias）作成はこのTerraformの管理対象外（`github_oidc_provider_arn`と同じ考え方で、他stackやDNS管理側の責務と分離している）。手順:

1. 使うドメインに対して、API Gatewayと同じリージョン（`ap-northeast-1`）でACM証明書をDNS検証まで済ませ、そのARNを`acm_certificate_arn`に設定する
2. `domain_name` / `acm_certificate_arn` を設定して`terraform apply`
3. `terraform output custom_domain_target` / `terraform output custom_domain_hosted_zone_id` の値を使い、DNS側（Route53等）で`domain_name`のAliasレコード（Aレコード）を作成する

### 回答履歴の永続化（Turso）

回答履歴（`GET /history`で閲覧できる出題・選択肢・回答の履歴）はTurso（libSQL/SQLite互換の
マネージドDB）に保存する（経緯は[ADR-0022](../docs/adr/0022-persist-answer-history-with-turso.md)
参照）。データベース自体の作成・トークン発行はこのTerraformの管理対象外（`github_oidc_provider_arn`
と同じ考え方）で、[Turso CLI](https://docs.turso.tech/cli/installation)で事前に作成する:

```sh
curl -sSfL https://get.tur.so/install.sh | bash
turso auth login
turso db create flag-similarity
turso db show flag-similarity --url           # → turso_database_url に設定
turso db tokens create flag-similarity        # → turso_auth_token に設定
```

`users`/`answers`テーブル自体はアプリ起動時に`CREATE TABLE IF NOT EXISTS`で自動作成される
（マイグレーション未整備。将来列を追加・変更したい場合は`turso db shell flag-similarity`で
手動`ALTER TABLE`を実行する）。`turso_database_url`/`turso_auth_token`を空文字のままにすると
アプリはインメモリ実装にフォールバックする。ローカル開発では問題ないが、本番でこの状態のまま
にするとLambdaインスタンスごとに履歴が分断され実運用に耐えないため、本番デプロイ前に必ず
設定すること。

## 前提条件

- state保存先のS3バケットが**作成済みで、アクセスできる**こと（バケット自体の作成はこのTerraformの管理対象外。別途用意する）
- Terraform 1.10+ の [S3ネイティブロック機能](https://developer.hashicorp.com/terraform/language/backend/s3#state-locking) (`use_lockfile`) を使うため、DynamoDBのロックテーブルは不要（当初案ではDynamoDBロックを想定していたが、Terraformのバージョンアップにより不要と判断し簡略化した。経緯は[ADR-0008](../docs/adr/0008-s3-native-lock.md)参照）
- GitHub Actions用のIAM OIDCプロバイダ（`token.actions.githubusercontent.com`）が**作成済み**であること。IAM OIDCプロバイダはAWSアカウント内でURLごとに1つしか作成できないため、他のstack/リポジトリと衝突しないようこのTerraformでは作成せず、既存のものを`github_oidc_provider_arn`変数で参照する方式にしている。まだ存在しない場合は事前に作成する:
  ```sh
  aws iam create-open-id-connect-provider \
    --url https://token.actions.githubusercontent.com \
    --client-id-list sts.amazonaws.com \
    --thumbprint-list 1c58a3a8518e8759bf075b76b750d4f2df264fcd
  ```
  既に存在するかどうかは `aws iam list-open-id-connect-providers` で確認できる。thumbprintの値については[GitHubのドキュメント](https://docs.github.com/actions/deployment/security-hardening-your-deployments/about-security-hardening-with-openid-connect)を参照。
- API GatewayのCloudWatch Logsロール（アカウント設定、`aws_api_gateway_account`）が**設定済み**であること。API Gatewayがアクセスログ(`api_gateway.tf`の`access_log_settings`)をCloudWatch Logsに書き込むには、GitHub OIDCプロバイダと同様にアカウント/リージョンにつき1つだけ存在するこの設定が必要だが、このAWSアカウント共通の設定として社内共通基盤用の別Terraformリポジトリ側で管理しているため、このTerraformでは作成しない。未設定のままだと`terraform apply`自体は成功するが、アクセスログがサイレントに出力されない点に注意（該当リポジトリ側のapply状況が不明な場合は、AWSコンソールのAPI Gateway「設定」からCloudWatchログの ロールARNが設定されているか確認する）。

## セットアップ手順

```sh
cd infra

# 1. backend設定（前提条件のバケット名を反映）
cp backend.hcl.example backend.hcl
$EDITOR backend.hcl

# 2. 変数設定（project_name / github_repository / github_oidc_provider_arn 等）
cp terraform.tfvars.example terraform.tfvars
$EDITOR terraform.tfvars

# 3. init
terraform init -backend-config=backend.hcl
```

## 初回デプロイ（ECRイメージの鶏卵問題）

`aws_lambda_function` はAWS APIの制約上、参照するECRイメージが**先に存在している**必要がある。しかしそのECRリポジトリ自体はこのTerraformで作る。そのため初回のみ2段階でapplyする。

```sh
# 1. ECRリポジトリだけ先に作る
terraform apply -target=aws_ecr_repository.app

# 2. プレースホルダイメージをビルド & push（タグは lambda.tf にハードコードした "bootstrap" 固定）
REPO_URL=$(terraform output -raw ecr_repository_url)
aws ecr get-login-password --region ap-northeast-1 | docker login --username AWS --password-stdin "$REPO_URL"
docker build --platform linux/arm64 -t "$REPO_URL:bootstrap" ..
docker push "$REPO_URL:bootstrap"

# 3. 残り全部をapply
terraform apply
```

以降のイメージ更新はTerraformではなくGitHub Actions（`.github/workflows/deploy.yml`、未作成）が `aws lambda update-function-code` で行う想定（Lambda関数リソースは `lifecycle.ignore_changes = [image_uri]` によりTerraform管理対象外にしている）。

## apply後

```sh
terraform output api_endpoint                        # アプリの公開URL(execute-apiのデフォルトエンドポイント)
terraform output custom_domain_url                   # カスタムドメイン設定時の公開URL(未設定ならnull)
terraform output github_actions_deploy_role_arn      # deploy.yml の role-to-assume に設定
terraform output api_gateway_access_log_group_name   # アクセスログのロググループ名(下記「アクセスログの確認方法」参照)
```

## アクセスログの確認方法

`terraform output api_gateway_access_log_group_name` / Lambdaの`/aws/lambda/${project_name}`
の各ロググループに対して、CloudWatch Logs Insightsでアドホックにクエリできる。常設の
ダッシュボードは作らない方針（ADR-0007/ADR-0021）のため、必要な時に以下のようなクエリを
都度実行する想定。

### 難易度別の出題頻度・正答率（アプリログ `/aws/lambda/${project_name}` 対象）

```
fields @timestamp, difficulty, is_correct
| filter path = "/answer"
| stats count(*) as attempts, sum(is_correct) as correct_count by difficulty
| display difficulty, attempts, correct_count, correct_count / attempts as accuracy
```

※ `is_correct`はJSONの真偽値。`sum()`でtrue/falseがそのまま1/0として集計されない場合は、
`filter is_correct` + `stats count()` を難易度ごとに分けて実行する代替クエリを使う。

### ルート別アクセス数・レイテンシ傾向（API Gatewayアクセスログ対象）

```
fields @timestamp, routeKey, status, responseLatency
| stats count(*) as requests, avg(responseLatency) as avg_latency_ms by routeKey, bin(1h)
```

### 概算ユニークアクセス数（同一IPからの連続アクセスの多寡の把握。個人特定目的ではない）

```
fields ip
| stats count_distinct(ip) as unique_ips by bin(1d)
```

## 注意事項

- **GitHub OIDCプロバイダはこのTerraformの管理対象外**: 「前提条件」節の通り、作成済みのプロバイダのARNを`github_oidc_provider_arn`変数で渡す方式にしている（AWSアカウント内で1つしか作成できないため、他stackとの衝突を避ける目的）。
- **API GatewayのCloudWatch Logsロールもこのterraformの管理対象外**: 「前提条件」節の通り、社内共通基盤用の別Terraformリポジトリ側で管理している。未設定のまま`api_gateway.tf`の`access_log_settings`をapplyしても構文エラーにはならず、アクセスログがサイレントに出力されないだけなので気づきにくい点に注意。
- **Reserved Concurrency**: `lambda.tf`に`reserved_concurrent_executions = 20`とハードコードしている。これがアプリ全体の同時実行数上限＝コスト上限。API Gatewayのthrottling_burst_limit（`api_gateway.tf`、現在20）と揃えているため、両方を変更する場合はセットで見直す。
- **API Gatewayのレート制限**: `api_gateway.tf`の`aws_apigatewayv2_stage.default.default_route_settings`で`throttling_rate_limit = 10` / `throttling_burst_limit = 20`を設定済み。宣伝等による大量アクセス時のコスト爆発を防ぐための予防的コントロール。
- **監視はこのTerraformの管理対象外**: CloudWatch Alarm・AWS Budgetは別リポジトリで整備済み。重複して作成しないよう注意。
- **カスタムドメインは任意**: `domain_name`が空文字の間はACM証明書・Route53レコードは一切作成されない。ドメイン取得後に`domain_name`/`route53_zone_id`をセットして再applyすれば有効になる。
- **Turso（回答履歴の永続化）はこのTerraformの管理対象外**: データベース作成・トークン発行は「回答履歴の永続化（Turso）」節の通り`turso` CLIで事前に行う。`turso_database_url`/`turso_auth_token`が空文字のままだと`terraform apply`自体は成功するが、アプリはインメモリ実装にフォールバックし本番でも履歴がLambdaインスタンスごとに分断される点に注意（API GatewayのCloudWatch Logsロールと同様、気づきにくい「サイレントな機能低下」パターン）。
