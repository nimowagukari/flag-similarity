# 0018. API Gatewayレート制限の追加とLambda reserved_concurrency引き上げ

- Status: Accepted
- Date: 2026-07-25

## Context

API Gateway (HTTP API) にはレート制限が一切なく、`authorization_type`相当の制約もないため
誰でも無制限にリクエスト可能だった。同時実行数の上限は`reserved_concurrent_executions=5`
のみで、これは「コスト上限」であると同時に「同時に5人しか捌けない」という上限でもあった。
宣伝してアクセスが集中すると、正規ユーザーがスロットリング（429/エラー）される懸念があり、
「宣伝前のリスク洗い出し」でP1-2として記録されていた。

（本項目は`SPEC.md`に対応する変更履歴が記載されないまま実施されていたため、コミット
`a55ced2`のコミットメッセージを根拠に本ADRとして事後的に記録する。）

## Decision

大量アクセス時のコスト爆発対策として、API Gateway HTTP APIにthrottling（rate=10, burst=20）
を設定する。あわせてLambdaの`reserved_concurrent_executions`を5から20に引き上げ、GW側の
バーストがLambdaの同時実行数不足でさらに429/5xxになるのを防ぐ（`infra/api_gateway.tf`の
`throttling_burst_limit`と`infra/lambda.tf`の`reserved_concurrent_executions`を20で揃える）。

## Consequences

- 「宣伝前のリスク洗い出し」P1-2「宣伝規模に応じてreserved_concurrent_executionsを
  一時的に引き上げる運用を決める」は本ADRにより解決済み
- `infra/README.md`にも本変更に関する記載を追記済み
