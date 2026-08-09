# 0022. 回答履歴のTurso永続化と、それに伴う「共有ストアは避ける」方針の転換

- Status: Accepted
- Date: 2026-08-09

## Context

ROADMAP「利用者個人の識別＆回答履歴の表示機能の追加」に対応する。ADR-0021の時点で
明示的にスコープ外とされていた機能で、今回初めて着手した。要件は次の3点:

- 利用ブラウザを特定し、利用実績を保存する（ログイン等の個人識別は後の課題とし、あくまで
  ブラウザ単位の匿名識別でスコープを小さくする）
- 直近の出題・選択肢・回答の履歴を保存しつつ、別途閲覧画面を表示する
- 保存するデータは将来の分析・仕様変更（出題ごとの選択肢の偏りやpHash範囲の調整、忘却曲線に
  基づいた出題・選択肢選定ロジックの検討・実装）がしやすい構造にする

現状のアプリはLambda上で完全にstateless（サーバー側に何も保持しない）設計になっている。
これはADR-0007（「まず動くものをリリースすることを優先し、追加インフラは慎重に」という
方針）と、ADR-0012（正解コードをサーバー側共有ストアに置く案を「Lambdaが複数インスタンスに
分散するため追加インフラ・コストが必要になる」という理由で不採用にし、Cookie自体をFernet
暗号化する方式を採用した判断）で明確に選び取られたものだった。

回答履歴を「保存して後から参照できる」ようにするには、この2つのADRが避けてきた「複数の
Lambdaインスタンス間で共有できる永続ストア」が本質的に必要になる。今回はこの方針を意図的に
転換する。

なお、識別ID（`user_id`）そのものは共有ストアを必要としない。CookieはブラウザがLambdaへの
リクエストのたびに毎回送ってくる値なので、どのLambdaインスタンスが処理しても、Lambda全
インスタンス共通の`SECRET_KEY`でCookieを検証できれば足りる（ADR-0012の`correct_token`と
同じ理屈）。共有ストアが必要になるのは「複数リクエスト・複数インスタンスをまたいで蓄積される
履歴データ本体」の方である。

## Decision

### 永続化ストア: Turso（libSQL/SQLite互換のマネージドDB）を新規導入する

DynamoDBではなくTursoを選んだ理由:

- コスト（無料枠が大きく、本アプリの想定規模では実質無料で運用できる）
- SQLでの柔軟な集計・分析が、将来の分析要件（選択肢の偏り・pHash範囲調整）や忘却曲線
  ロジック（`user_id`×出題された国での時系列絞り込み）に有利。DynamoDBの単一パーティション
  設計より素直にクエリを組める
- Terraform側の変更もIAM/VPCの変更が一切不要で、環境変数2つ（DB URL・認証トークン）を
  Lambdaに渡すだけで済む。これはADR-0009（IAM OIDCプロバイダはARNだけ変数で受け取り、この
  Terraformでは作らない）と同じパターンを踏襲できる

DB自体の作成・トークン発行はこのTerraformの管理対象外とし、`turso` CLIで事前に手動作成する
（`infra/README.md`「回答履歴の永続化（Turso）」参照）。`infra/variables.tf`に
`turso_database_url`/`turso_auth_token`（ともにデフォルト空文字）を追加し、
`infra/lambda.tf`の環境変数として`TURSO_DATABASE_URL`/`TURSO_AUTH_TOKEN`を渡す。

### ブラウザ識別: 既存のFlask sessionにuser_idを同居させる（専用Cookieは発行しない）

`session["user_id"]`（`uuid4().hex`）を`before_request`で発行し、`session.permanent = True`・
`app.permanent_session_lifetime = timedelta(days=365)`でCookie自体を長期化する。出題用の
一時データ（`correct_token`等）と同じCookieに同居するが、毎リクエスト上書きされるだけで
実害はない。専用Cookieを別途発行する案より実装コストが小さく、既存の`flagquiz/crypto.py`の
資産（`SECRET_KEY`ベースの署名・暗号化）をそのまま使える。

### データモデル

`flagquiz/history.py`に`users`/`answers`の2テーブルを定義する。将来の2つの分析軸
（①選択肢の偏り・pHash範囲調整、②忘却曲線ロジックでの時系列絞り込み）に直接効く列だけを
スカラーで正規化し、4択の中身（コード・pHash距離・正誤）はJSON列にまとめるハイブリッド
構成にした。完全正規化（questions/choicesテーブル分割）は書き込みが複数INSERTの
トランザクションになる割に今の規模で利点が薄く、完全JSON化は②のクエリが非効率になるため
避けている。

```sql
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    first_seen_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE TABLE IF NOT EXISTS answers (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       TEXT NOT NULL REFERENCES users(id),
    difficulty    TEXT NOT NULL,
    correct_code  TEXT NOT NULL,
    selected_code TEXT,
    is_correct    INTEGER NOT NULL CHECK (is_correct IN (0, 1)),
    choices       TEXT NOT NULL,        -- JSON配列: [{"code","phash_distance","is_correct"}, ...]
    asked_at      TEXT NOT NULL,
    answered_at   TEXT NOT NULL,
    created_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

CREATE INDEX IF NOT EXISTS idx_answers_user_asked_at ON answers(user_id, asked_at DESC);
CREATE INDEX IF NOT EXISTS idx_answers_user_flag ON answers(user_id, correct_code, asked_at DESC);
```

「出題（`GET /`）したが未回答」のケースは記録しない。`POST /answer`側の1回のINSERTに書き込みを
閉じ、トランザクション設計を単純に保つための割り切り。

### 実装構成

`flagquiz/history.py`に`AnswerRecord`/`ChoicePresented`/`HistoryEntry`（frozen dataclass）と
`HistoryStore`（Protocol）、本番用`TursoHistoryStore`、ローカル開発・テスト用
`InMemoryHistoryStore`を実装する。`build_history_store()`が`TURSO_DATABASE_URL`/
`TURSO_AUTH_TOKEN`の有無で切り替える（`SECRET_KEY`のdev-fallbackパターンを踏襲）。

テーブルスキーマは`TursoHistoryStore`初期化時に`CREATE TABLE IF NOT EXISTS`で自動作成する
（マイグレーションフレームワーク導入は避ける方針と整合し、追加の手動手順が不要。冪等なので
複数インスタンス同時コールドスタートでも安全）。将来の列追加・変更（ALTER TABLE相当）は
この仕組みではカバーできないため、その場合は`turso db shell`での手動実行が必要になる。

`app.py`の`answer()`は履歴保存を`try/except`で囲み、失敗してもクイズ本体（採点・結果表示）は
壊さない。個人特定情報（`user_id`等）はアプリログには出さない、というADR-0021の既存方針は
維持する。

### Python接続ライブラリ: `turso-serverless`

Pythonからの接続には`turso-serverless`パッケージを`pyproject.toml`の本体依存に追加した。
以下の代替案を検討し、この結論に至った:

- `libsql-client`（当初案）: Turso公式が案内していたPythonクライアントだったが、
  実装中に**PyPI上でarchived（開発終了）** であることが判明し不採用
- `libsql`（tursodatabase/libsql-python。`libsql-client`の後継として案内されている）:
  リモート接続のみのモード（`sync_url`未指定）で動作すること自体は確認したが、ネイティブ拡張
  （Rust/PyO3）実装のためPyPIにLinux **arm64向けのビルド済みwheelが無い**
  （macOS arm64・Linux x86_64のみ）。本番Lambdaは`arm64`アーキテクチャのため、採用すると
  Dockerビルド時にRustツールチェーンを追加してソースビルドする対応が別途必要になり不採用
- `turso-serverless`（採用）: Turso公式ドキュメントが「サーバーレス・リモート接続のみ・
  永続コネクションなし」用途向けに案内している、tursodatabase組織配下の別パッケージ。
  Pure Python実装で依存パッケージがゼロ（標準ライブラリの`urllib.request`のみ使用）のため
  arm64/x86_64を問わずビルド不要で確実に動く。`sqlite3`モジューライクなDB-API 2.0
  （`connect()`/`execute()`/`fetchall()`）で、依存関係を増やしすぎない既存方針にも合う

接続時は`isolation_level=None`を指定し、暗黙のトランザクション（BEGIN/COMMIT）を使わず各SQL文を
その場で確定させる。Lambdaが複数インスタンスに分散し、`HISTORY`（接続）をウォームコンテナ間で
使い回す設計のため、コミットし忘れたトランザクションを次のリクエストに持ち越さないようにする
ための選択。

## Consequences

- ADR-0007/ADR-0012が採用していた「サーバー側に共有ストアを持たない」方針を、回答履歴機能に
  限って転換した。今後、同様に永続化が必要な機能を追加する際は、このADRを踏まえてTursoの
  追加テーブル/DBで対応するか、改めて別の選択肢を検討するかを判断する
- `TursoHistoryStore`は実DB接続が必要なため、CIでは自動テストしない
  （`tests/test_history.py`は`InMemoryHistoryStore`のみを対象とする）。ローカルで実際の
  Turso無料枠DBを使った手動疎通確認を実装時に実施した。この手動疎通確認で、
  `InMemoryHistoryStore`では検出できない実装バグを2件発見・修正した:
  1. `flagquiz/similarity.py`の`distance()`が`imagehash.ImageHash.__sub__`の戻り値
     （`numpy.int64`）をそのまま返しており、`TursoHistoryStore.save_answer`が`choices`を
     `json.dumps`する際に`TypeError`で失敗していた（`users`行は保存されるが`answers`行が
     保存されない状態になっていた）。`distance()`の戻り値を`int()`で明示変換して解消
  2. `turso_serverless`は`sqlite3`同様`row_factory`を明示設定しないと`fetchall()`が
     列名アクセスできない素の`tuple`を返す仕様で、`recent_answers`が
     `AttributeError: 'tuple' object has no attribute 'keys'`で失敗していた（保存はできるが
     `GET /history`の表示が500になる状態）。`TursoHistoryStore`初期化時に
     `connection.row_factory = turso_serverless.Row`を設定して解消

  いずれも「実DBに接続して初めて顕在化する」バグであり、CIやInMemoryHistoryStore経由の
  テストだけでは検出できなかった点を踏まえ、`TursoHistoryStore`側のロジック変更時は
  ローカルでの実DB疎通確認を必須の手順とする
- `TURSO_DATABASE_URL`/`TURSO_AUTH_TOKEN`が未設定のままだと、本番でも`InMemoryHistoryStore`
  にフォールバックし、Lambdaインスタンスごとに履歴が分断され実運用に耐えない。
  API GatewayのCloudWatch Logsロール未設定時と同様の「サイレントな機能低下」パターンのため、
  `infra/README.md`の「注意事項」に明記した
- 忘却曲線に基づく出題・選択肢選定ロジックの検討・実装自体は今回のスコープ外。データを
  溜める構造のみ用意した（`idx_answers_user_flag`インデックスなど）
