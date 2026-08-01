# 0006. 開発環境の隔離範囲縮小（ファイアウォール・ネイティブサンドボックス廃止）

- Status: Accepted
- Date: 2026-07-12

## Context

ADR-0004で導入したファイアウォール（`.devcontainer/init-firewall.sh`によるドメイン許可
リスト）は、起動時に`dig`で解決したIPアドレスのスナップショットを`ipset`に登録する方式
だった。本番リリース作業（AWS SSO、Terraform、AWS APIアクセス）を進める中で、STS等の
AWS地域APIエンドポイントはDNSラウンドロビンでIPが日々ローテーションするため、起動時に
捕まえたIPと実際にアクセス時に解決されるIPが食い違い、接続断（`Could not connect to the
endpoint URL`）が繰り返し発生した。

AWS公式IPレンジ（`ip-ranges.amazonaws.com/ip-ranges.json`）による範囲一括許可も検討したが、
STS/IAM/Lambda/ECRなど必要なAPIエンドポイントには専用の`service`タグが存在せず、`AMAZON`
という包括タグ（`ap-northeast-1`だけで230件、非常に広いCIDRを含む＝実質そのリージョンの
AWS公開IP空間の大半）にしか属さないと判明。「最小権限のドメイン許可」という既存方針との
トレードオフが大きく採用しなかった。

IPローテーション問題が再発を繰り返し、都度スクリプト修正・コンテナ再構築が必要になる運用
コストが開発速度のボトルネックになっていた。

## Decision

開発効率を優先し、Devcontainerによる「Claude Codeをホストで直接動かさない」という最低限の
隔離のみを残し、ファイアウォールとネイティブサンドボックスは廃止する。

- `.devcontainer/init-firewall.sh`を削除し、コンテナからの外部通信を無制限に変更
- Claude Codeのネイティブサンドボックス用パッケージ（`bubblewrap`/`socat`）と
  `seccomp=unconfined`指定をイメージから除去
- Devcontainer（Docker）による隔離自体は維持する（AIのBashコマンド実行をコンテナに
  閉じ込めること自体はコストが低く、ホスト環境を汚染・破壊するリスクを避けられるため）
- permission.deny/askの区分（破壊的操作は`deny`、`pip install`等は`ask`）は今回の方針転換とは
  別軸のため維持する

## Consequences

- 個人開発でリスク許容度も高いため、厳密な多層防御より開発効率を優先する判断とした
- devcontainer再ビルド後、`aws sts get-caller-identity`の疎通・`tfswitch`によるTerraform
  導入（v1.15.8）を確認済み
- ファイアウォール起因の接続断は解消した
