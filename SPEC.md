# 国旗の国名当てクイズアプリ — 仕様

## Context/目的

国旗画像の類似度を画像分析で判定し、選択肢の難易度を調整できる「国名当てクイズ」Webアプリ。
ユーザーはインフラ・サーバー・SREが専門でアプリ開発（コーディング）は弱いため、シンプルな
技術スタックを使いながらコーディングスキル向上を伴走してもらうことを目的としている。

過去の意思決定の背景・経緯は [`docs/adr/`](docs/adr/README.md) にADR (Architecture Decision
Record) として記録している。本ファイルは現在の仕様のみを記述する。

## 技術スタック

| 観点 | 内容 |
| --- | --- |
| プラットフォーム | Webアプリ（バックエンドあり） |
| 言語・フレームワーク | Python / Flask |
| フロントエンド | サーバーサイドレンダリング（Jinja2）。SPA的なJSは使わない |
| 類似度判定手法 | 知覚的ハッシュ（pHash）。Pillow + `imagehash` |
| 依存関係管理 | `uv`（`pyproject.toml` + `uv.lock`） |
| 利用実績の永続化 | Turso（libSQL/SQLite互換のマネージドDB）。Pythonからは`turso-serverless`（Pure Python・依存パッケージなし。SQL over HTTPで接続、sqlite3ライクなDB-API 2.0） |

## データ

- `data/flags.json`: 255ヶ国・地域（ISO 3166-1 alpha-2コード + 国連非加盟の地域・属領を含む）。
  各国の`name_ja`/`name_en`を保持
- 国旗画像の元データ: `hampusborgos/country-flags`（Public Domain、SVGベース、Wikimedia
  Commons由来）を`static/flags-svg/*.svg`としてベンダリング（コミット対象）

## 画像パイプライン

1. `scripts/generate_flag_pngs.py`: `static/flags-svg/*.svg`を`cairosvg`でPNG化
   （横幅800px固定、高さは実アスペクト比に応じ自動）。出力先: `static/flags/{code}.png`
2. `scripts/generate_flag_hashes.py`: `static/flags/*.png`から`imagehash.phash`を計算し、
   `data/flag_hashes.json`（コード→16進文字列、255件）に書き出す

`static/flags/*.png`と`data/flag_hashes.json`はどちらもビルド成果物であり、コミット対象外
（`.gitignore`）。ローカルでは上記2スクリプトを手動実行し、本番Dockerイメージのbuild時
（`flag-builder`ステージ）に自動生成される。国旗データ/SVGを変更した際は両スクリプトの
再実行が必要。

アプリ起動時は`flagquiz/similarity.py`の`load_hashes()`が`data/flag_hashes.json`を読み込み、
`imagehash.hex_to_hash()`で`ImageHash`オブジェクトに復元する（起動時のpHash再計算は行わない）。

## アプリケーション設計

- **ルーティング**: `GET /`（出題、`?difficulty=`で難易度指定）、`POST /answer`（採点・結果
  表示・回答履歴の保存）、`GET /history`（自分（ブラウザ）の直近の回答履歴を閲覧）
- **誤答選択肢選定アルゴリズム**: pHashの距離順位ベース。`hard`=上位0-2位、`normal`=上位3-14位、
  `easy`=15位以降からランダム抽出（`flagquiz/question.py`）
- **セッション管理**: 正解の国コードはFlask sessionに平文で保持せず、`flagquiz/crypto.py`の
  `build_fernet(secret_key)`で導出したFernet鍵により暗号化した`session["correct_token"]`として
  保持する。`SECRET_KEY`環境変数からFernet鍵を導出（ローカル/テストは`dev-secret-key`に
  フォールバック）。あわせて出題時の選択肢一覧（`session["choices"]`、暗号化なし。HTMLに
  そのまま表示される情報のため秘匿不要）・出題日時（`session["asked_at"]`）・ブラウザ単位の
  匿名識別子（`session["user_id"]`、`uuid4`）を保持する。`user_id`を長期間保持するため
  `session.permanent = True`とし、Cookie自体を365日で長期化している（詳細は
  [ADR-0022](docs/adr/0022-persist-answer-history-with-turso.md)参照）
- **ログ**: `before_request`/`after_request`で`path`/`method`/`status`/`duration_ms`のJSON
  構造化ログを出力（CloudWatch Logsでの応答時間追跡用）。`POST /answer`時は`difficulty`/
  `is_correct`も追加し、難易度別の出題頻度・正答率をCloudWatch Logs Insightsで分析できる
  ようにしている。個人を特定できる情報（`user_id`等）はログには出さない

## 利用実績の保存

ブラウザ単位（`session["user_id"]`、ログイン等の個人識別は未実装）で、直近の出題・選択肢・
回答の履歴をTursoに保存し、`GET /history`で本人のみ閲覧できる。将来の分析（出題ごとの選択肢の
偏り・pHash範囲の調整）と、出題ロジックからの利用（忘却曲線に基づく出題・選択肢選定の検討、
未実装）の両方をしやすくするため、`answers`テーブルに1回answerごとに1行のレコードを保存する
（`flagquiz/history.py`）。

- `users(id, first_seen_at)`: `id`は`session["user_id"]`と同じUUID文字列
- `answers(id, user_id, difficulty, correct_code, selected_code, is_correct, choices, asked_at, answered_at, created_at)`:
  `choices`は提示された4択（コード・pHash距離・正誤）のJSON配列。忘却曲線ロジックが必要とする
  「user_id × correct_codeでの時系列絞り込み」に効くようスカラー列で正規化し、4択の中身のみ
  JSON列にまとめるハイブリッド構成にしている
- `TURSO_DATABASE_URL`/`TURSO_AUTH_TOKEN`環境変数が両方設定されていれば`TursoHistoryStore`、
  未設定なら`InMemoryHistoryStore`（プロセス内のみ、永続化なし）にフォールバックする
  （`flagquiz/history.py`の`build_history_store()`。ローカル開発・テストのデフォルト）
- テーブルは`TursoHistoryStore`初期化時に`CREATE TABLE IF NOT EXISTS`で自動作成（マイグレーション
  フレームワークは導入していない。列追加等は`turso db shell`での手動`ALTER TABLE`が必要）
- 「出題（`GET /`）したが未回答」のケースは保存しない（`POST /answer`側で1回のINSERTに閉じる）

## ディレクトリ構成

```text
flag-similarity/
├── pyproject.toml / uv.lock
├── app.py
├── flagquiz/{crypto,flags,history,question,similarity}.py
├── data/
│   ├── flags.json           # コミット対象（255ヶ国・地域）
│   └── flag_hashes.json     # ビルド成果物、非コミット
├── static/
│   ├── flags-svg/{code}.svg # コミット対象（生成元）
│   └── flags/{code}.png     # ビルド成果物、非コミット
├── scripts/generate_flag_{pngs,hashes}.py
├── templates/{base,quiz,result,history}.html
├── tests/test_{app,flags,history,question,similarity}.py
├── Dockerfile                # マルチステージ（flag-builder → ランタイム）
└── infra/                    # Terraform一式
```

## テスト方針

pytestで`flagquiz/`配下（データロード・pHash距離・出題ロジック）とFlaskルーティング
（test client）を単体〜結合テスト。CIは`.github/workflows/ci.yml`（GitHub Actions）で
lint(`ruff check .`)/test(`python -m pytest`)を自動実行。

## 開発環境

| 観点 | 内容 |
| --- | --- |
| 隔離方式 | Devcontainer（Docker）。Claude Code自身もコンテナ内で実行し、ホストでは動かさない |
| コンテナのベース | `python:3.12-slim` + `git`/`gh`/`tmux`/`jq`/Terraform(`tfswitch`)/AWS CLI、non-rootユーザー`vscode` |
| 外部通信制限 | なし（ファイアウォール・ネイティブサンドボックスは廃止済み） |
| permission.deny/ask | 破壊的操作（`rm -rf`、`git push --force`、`git reset --hard`等）は`deny`、`pip install`等は`ask` |
| `~/.claude`の永続化 | devcontainerの名前付きボリュームでホームディレクトリ配下（セッション履歴・メモリ・認証情報）を永続化。反映には「Rebuild Container」が必要 |

## 本番インフラ

| 観点 | 内容 |
| --- | --- |
| ホスティング | AWS Lambda（コンテナイメージ、arm64） + [Lambda Web Adapter](https://github.com/aws/aws-lambda-web-adapter) |
| リージョン | `ap-northeast-1` |
| 公開経路 | API Gateway (HTTP API) + カスタムドメイン（`flag-similarity.nimowagukari.net`） |
| Lambda設定 | `memory_size=512`, `timeout=30`, `reserved_concurrent_executions=20` |
| レート制限 | API Gatewayスロットリング（`throttling_rate_limit=10`, `throttling_burst_limit=20`） |
| IaC | Terraform（`infra/`配下）。state管理はS3 + ネイティブロック(`use_lockfile`)、DynamoDBは不使用 |
| 履歴ストア | Turso（libSQL）。DB作成・トークン発行はTerraform管理対象外（`turso` CLIで手動、`infra/README.md`参照）。`TURSO_DATABASE_URL`/`TURSO_AUTH_TOKEN`をLambda環境変数として注入 |
| CI/CD（コード） | GitHub Actionsでlint/test（`ci.yml`）。本番反映は手動`docker build`→ECR push→`aws lambda update-function-code`（`deploy.yml`は未整備） |
| CI/CD（インフラ） | Terraformは手動apply（devcontainer内でAWS SSO一時トークンを使用） |
| 認証 | GitHub Actions→AWSはOIDC（長期アクセスキー不使用）。IAM OIDCプロバイダ自体はこのTerraformの管理対象外で、既存プロバイダのARNを変数で受け取る |
| 監視 | CloudWatch Alarm・AWS Budgetは別リポジトリで整備済み（本リポジトリのTerraform管理対象外） |
| ログ | アプリログ: `/aws/lambda/${project_name}`（Lambdaランタイム経由）。API Gatewayアクセスログ: `/aws/apigateway/${project_name}`（ともにretention 14日）。いずれもCloudWatch Logs Insightsでのアドホック分析用で、常設ダッシュボード・アラートは対象外（下記「監視」欄参照）。API GatewayのCloudWatch Logsロール（アカウント単位の設定）は本リポジトリの管理対象外で、社内共通基盤用の別Terraformリポジトリで管理している（IAM OIDCプロバイダと同じ考え方） |

## 既知の論点

今は対応しない・様子見でよいと判断済みの、現在の設計についての注記。

- セッションCookieへの`Secure`属性の明示（現状`HttpOnly`のみ。常時HTTPS運用のため実害は小さい）
- `app.py`末尾の`app.run(debug=True)`の環境変数化（本番のgunicorn経路では通らないため実害はないが、事故防止のため）
- 出題（`GET /`）のみで未回答の場合、その出題は履歴に残らない（`POST /answer`側でのみ保存する設計のため）
- `TURSO_DATABASE_URL`/`TURSO_AUTH_TOKEN`未設定時、本番でもLambdaインスタンス単位でしか履歴が保持されない（実運用非推奨。デプロイ前に必ず設定すること）

---

今後の作業候補は [`ROADMAP.md`](ROADMAP.md) を参照。過去の意思決定の詳細な経緯
（背景・検討した代替案・本番反映時に判明した問題など）は [`docs/adr/`](docs/adr/README.md) を参照。
