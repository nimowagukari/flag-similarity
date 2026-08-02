# 0021. API Gatewayアクセスログ有効化とアプリログの拡充

- Status: Accepted
- Date: 2026-08-02

## Context

ROADMAP「利用実態を分析できる機能の追加」に対応する。ユーザー(インフラ/SRE寄り)は
トラフィック傾向(誰が/いつ/どれだけアクセスしているか)に加え、プロダクト面の利用実態
(どの難易度で遊ばれ、正答率はどうか)も事後分析したいと考えている。ただし「利用者個人の
識別＆回答履歴の表示機能」は別のROADMAP項目でスコープ外。また、ADR-0007で「まず動く
ものをリリースすることを優先し、CloudWatch Dashboard/Alarm等の常設監視系リソースは
スコープ外とする」方針を決めており、本タスクでもこの方針(常設ダッシュボードは作らない)
は踏襲する。あくまで「ログを出す・Logs Insightsで事後分析可能にする」までがスコープ。

HTTP API (apigatewayv2) でアクセスログを有効化するには、`access_log_settings`で
ログ出力先を指定するだけでなく、アカウント/リージョンにつき1つだけ存在するAPI Gateway
アカウントのCloudWatch Logsロール設定(`aws_api_gateway_account`)が別途必要
(未設定だとログがサイレントに出力されない)。このアカウント設定はAPI Gateway全体
(REST/HTTP/WebSocket問わず)に効く、このAWSアカウント共通のシングルトン設定であり、
調査の結果、社内共通基盤用の別Terraformリポジトリ(非公開)側で管理する方針となった
(IAM OIDCプロバイダをこのリポジトリで作らずARNだけ参照する、ADR-0009と同じ考え方)。

## Decision

1. `infra/api_gateway.tf`の`aws_apigatewayv2_stage.default`に`access_log_settings`を
   追加し、専用ロググループ`/aws/apigateway/${project_name}`(retention 14日、アプリ用
   ロググループと揃える)に requestId/ip/requestTime/httpMethod/routeKey/status/
   responseLength/integrationErrorMessage/responseLatencyのJSON形式アクセスログを
   出力する。
2. API GatewayのCloudWatch Logsロール(`aws_api_gateway_account`)は本リポジトリでは
   作成しない。社内共通基盤用の別Terraformリポジトリ側で管理する(具体的なリポジトリ名・
   パスは非公開のためドキュメントには記載しない)。このリポジトリの`terraform apply`前に、
   当該設定が適用済みであることが前提条件となる。
3. `app.py`の`POST /answer`時のみ、既存の構造化ログ(`_log_request`)に`difficulty`/
   `is_correct`を追加する(`flask.g`経由)。個人を特定できる情報(IPアドレス・Cookie値等)
   はアプリログには追加しない従来方針を維持する。
4. CloudWatch Dashboard/Alarm等の常設監視UIは今回も作らない(ADR-0007の方針継続)。
   分析はCloudWatch Logs Insightsのアドホッククエリで行う想定(サンプルクエリは
   infra/README.md参照)。

## Consequences

- 難易度別の出題頻度・正答率、ルート別のアクセス数・レイテンシ傾向をLogs Insightsで
  事後分析できるようになる。
- ログが2つのロググループ(アプリ用`/aws/lambda/...`、API Gatewayアクセス用
  `/aws/apigateway/...`)に分かれるため、横断分析には両方の参照が必要になる場合がある。
- API GatewayのCloudWatch Logsロールは本リポジトリの管理対象外のため、そのリポジトリ側の
  変更・削除によって本リポジトリのアクセスログが意図せず出力されなくなるリスクがある
  (IAM OIDCプロバイダと同種のリスクで、README.mdに注記する)。
- 常設のダッシュボード・アラートは引き続き作らない。必要になれば別途ADRを起こして検討する。
