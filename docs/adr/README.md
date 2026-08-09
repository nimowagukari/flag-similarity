# ADR一覧

このディレクトリには、本プロジェクトの過去の意思決定をADR (Architecture Decision Record)
として記録している。現在の仕様そのものは [`../../SPEC.md`](../../SPEC.md) を参照。

新しい決定を追加する際は`docs/adr/000N-短い英語スラッグ.md`の形式で追加し、下表にも追記する。

| ADR | タイトル | Status |
| --- | --- | --- |
| [0001](0001-use-adrs.md) | ADRを意思決定記録として採用する | Accepted |
| [0002](0002-initial-tech-stack.md) | 技術スタックの初期方針 | Accepted |
| [0003](0003-mvp-implementation-details.md) | MVP実装詳細の確定 | Accepted（一部0014/0013/0019で変更） |
| [0004](0004-devcontainer-defense-in-depth.md) | 開発環境の隔離方式（多層防御の当初計画） | Superseded by ADR-0006 |
| [0005](0005-production-release-plan.md) | 本番リリース方式の決定 | Accepted（公開経路は0011で変更） |
| [0006](0006-reduce-devcontainer-isolation.md) | 開発環境の隔離範囲縮小 | Accepted |
| [0007](0007-remove-monitoring-for-now.md) | 監視・コストアラート機能の一時削除 | Accepted |
| [0008](0008-s3-native-lock.md) | Terraform state管理をS3ネイティブロックへ簡略化 | Accepted |
| [0009](0009-external-oidc-provider.md) | IAM OIDCプロバイダをTerraform管理外化 | Accepted |
| [0010](0010-migrate-to-uv.md) | Pythonライブラリ管理をuvへ移行 | Accepted |
| [0011](0011-api-gateway-custom-domain.md) | 公開経路をFunction URLからAPI Gateway+カスタムドメインへ変更 | Accepted |
| [0012](0012-encrypt-session-cookie.md) | セッションCookieの正解平文化を解消（Fernet暗号化） | Accepted |
| [0013](0013-svg-source-and-aspect-ratio.md) | 国旗画像の高解像度化・実アスペクト比表示への変更 | Accepted |
| [0014](0014-expand-to-255-countries.md) | 国旗データを255ヶ国へ拡張 | Accepted |
| [0015](0015-cold-start-timeout-mitigation.md) | コールドスタート時タイムアウトへの応急対応 | Accepted（memory_sizeは0019で戻された） |
| [0016](0016-png-as-build-artifact.md) | SVG/PNGの二重管理を解消（PNGのビルド成果物化） | Accepted |
| [0017](0017-fix-session-cookie-test-flakiness.md) | セッションCookieテストのflakiness修正 | Accepted |
| [0018](0018-api-gateway-rate-limit.md) | API Gatewayレート制限の追加とLambda reserved_concurrency引き上げ | Accepted |
| [0019](0019-precompute-phash.md) | pHashの事前計算化 | Accepted（コミット対象化は0020で撤回） |
| [0020](0020-flag-hashes-not-committed.md) | 事前計算済みハッシュのコミット対象化を撤回 | Accepted |
| [0021](0021-api-gateway-access-log.md) | API Gatewayアクセスログ有効化とアプリログの拡充 | Accepted |
| [0022](0022-persist-answer-history-with-turso.md) | 回答履歴のTurso永続化と「共有ストアは避ける」方針の転換 | Accepted |
