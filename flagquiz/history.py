"""回答履歴の永続化。

将来の分析（出題ごとの選択肢の偏り・pHash範囲の調整）と、出題ロジックからの利用（忘却曲線に
基づく出題・選択肢選定）の両方をしやすくするため、「回答」を単位としたレコードを保存する。
本番はTurso（libSQL/SQLite互換）に永続化し、`TURSO_DATABASE_URL`/`TURSO_AUTH_TOKEN`が
未設定のローカル開発・テストではインメモリ実装にフォールバックする（`app.py`の`SECRET_KEY`と
同じdev-fallbackパターン）。
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

import turso_serverless

# usersはid(=セッションのuser_id)のみを持つ最小限のテーブル。first_seen_atがあるだけで
# 「ユニーク利用者数」がCOUNT(*)で把握できるため残す。
# answersは1回answerごとに1行。将来の分析軸(①選択肢の偏り・pHash範囲調整、②忘却曲線での
# user_id×correct_codeでの時系列絞り込み)に直接効く列だけをスカラーで正規化し、
# 4択の中身(コード・pHash距離・正誤)はJSON列にまとめるハイブリッド構成にしている。
# 完全正規化は書き込みが複数INSERTのトランザクションになる割に今の規模で利点が薄く、
# 完全JSON化は②のクエリが非効率になるため避けた。
_DDL_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS users (
        id TEXT PRIMARY KEY,
        first_seen_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS answers (
        id            INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id       TEXT NOT NULL REFERENCES users(id),
        difficulty    TEXT NOT NULL,
        correct_code  TEXT NOT NULL,
        selected_code TEXT,
        is_correct    INTEGER NOT NULL CHECK (is_correct IN (0, 1)),
        choices       TEXT NOT NULL,
        asked_at      TEXT NOT NULL,
        answered_at   TEXT NOT NULL,
        created_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_answers_user_asked_at ON answers(user_id, asked_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_answers_user_flag ON answers(user_id, correct_code, asked_at DESC)",
]


@dataclass(frozen=True)
class ChoicePresented:
    """出題時に提示された選択肢の1件。正解自身も含む(phash_distance=0, is_correct=True)。"""

    code: str
    phash_distance: int
    is_correct: bool


@dataclass(frozen=True)
class AnswerRecord:
    """1回の回答を表す、保存前のレコード。"""

    user_id: str
    difficulty: str
    correct_code: str
    selected_code: str | None
    is_correct: bool
    choices: list[ChoicePresented]
    asked_at: datetime
    answered_at: datetime


@dataclass(frozen=True)
class HistoryEntry(AnswerRecord):
    """保存後、IDが払い出された回答履歴。閲覧画面(GET /history)の表示に使う。"""

    id: int


class HistoryStore(Protocol):
    """回答履歴の永続化インターフェース。"""

    def save_answer(self, record: AnswerRecord) -> None: ...

    def recent_answers(self, user_id: str, limit: int = 20) -> list[HistoryEntry]: ...


class InMemoryHistoryStore:
    """ローカル開発・テスト用のインメモリ実装。プロセスを跨いだ永続化はしない。

    本番でTurso未設定のままだとLambdaインスタンスごとに履歴が分断され実運用に耐えない点に注意
    （SPEC.mdの「既知の論点」参照）。
    """

    def __init__(self) -> None:
        self._by_user: dict[str, list[HistoryEntry]] = {}
        self._next_id = 1

    def save_answer(self, record: AnswerRecord) -> None:
        entry = HistoryEntry(id=self._next_id, **vars(record))
        self._next_id += 1
        self._by_user.setdefault(record.user_id, []).append(entry)

    def recent_answers(self, user_id: str, limit: int = 20) -> list[HistoryEntry]:
        entries = self._by_user.get(user_id, [])
        return sorted(entries, key=lambda e: e.asked_at, reverse=True)[:limit]


class TursoHistoryStore:
    """Turso(libSQL)による永続化実装。

    `turso_serverless`（Pure Python・依存パッケージなし。`urllib.request`でTursoの
    SQL over HTTPプロトコルに直接接続する、sqlite3ライクなDB-API 2.0クライアント）を使う。
    tursodatabase/libsql-python（PyPI: `libsql`）はネイティブ拡張(Rust/PyO3)でLinux arm64向け
    wheelが無く、本番Lambda(arm64)でソースビルドが必要になるため採用しなかった。
    `isolation_level=None`で接続し、暗黙のトランザクション(BEGIN/COMMIT)を使わず各SQL文を
    その場で確定させる(Lambdaが複数インスタンスに分散する前提で、トランザクションを
    インスタンス間・リクエスト間で持ち越さないようにするため)。
    """

    def __init__(self, url: str, auth_token: str) -> None:
        self._conn = turso_serverless.connect(url, auth_token=auth_token, isolation_level=None)
        # sqlite3同様、row_factory未設定だとfetchall()は素のtupleを返す(列名アクセス不可)。
        # _row_to_entry()が列名で読むためRowを明示指定する。
        self._conn.row_factory = turso_serverless.Row
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        # CREATE TABLE/INDEX IF NOT EXISTSは冪等なので、複数インスタンスが同時に
        # コールドスタートしても競合エラーにはならない。列の追加・変更(ALTER TABLE相当)は
        # ここではカバーしないため、その場合はturso db shellでの手動実行が必要
        # (docs/adr/0022参照)。
        for stmt in _DDL_STATEMENTS:
            self._conn.execute(stmt)

    def save_answer(self, record: AnswerRecord) -> None:
        self._conn.execute(
            "INSERT INTO users (id) VALUES (?) ON CONFLICT(id) DO NOTHING",
            [record.user_id],
        )
        self._conn.execute(
            """
            INSERT INTO answers (
                user_id, difficulty, correct_code, selected_code, is_correct,
                choices, asked_at, answered_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                record.user_id,
                record.difficulty,
                record.correct_code,
                record.selected_code,
                int(record.is_correct),
                json.dumps([_choice_to_dict(c) for c in record.choices]),
                record.asked_at.isoformat(),
                record.answered_at.isoformat(),
            ],
        )

    def recent_answers(self, user_id: str, limit: int = 20) -> list[HistoryEntry]:
        cursor = self._conn.execute(
            """
            SELECT id, user_id, difficulty, correct_code, selected_code, is_correct,
                   choices, asked_at, answered_at
            FROM answers
            WHERE user_id = ?
            ORDER BY asked_at DESC
            LIMIT ?
            """,
            [user_id, limit],
        )
        return [_row_to_entry(row) for row in cursor.fetchall()]


def _choice_to_dict(choice: ChoicePresented) -> dict:
    return {
        "code": choice.code,
        "phash_distance": choice.phash_distance,
        "is_correct": choice.is_correct,
    }


def _row_to_entry(row: turso_serverless.Row) -> HistoryEntry:
    data = {key: row[key] for key in row.keys()}
    choices = [
        ChoicePresented(
            code=c["code"], phash_distance=c["phash_distance"], is_correct=c["is_correct"]
        )
        for c in json.loads(data["choices"])
    ]
    return HistoryEntry(
        id=data["id"],
        user_id=data["user_id"],
        difficulty=data["difficulty"],
        correct_code=data["correct_code"],
        selected_code=data["selected_code"],
        is_correct=bool(data["is_correct"]),
        choices=choices,
        asked_at=datetime.fromisoformat(data["asked_at"]),
        answered_at=datetime.fromisoformat(data["answered_at"]),
    )


def build_history_store() -> HistoryStore:
    """`TURSO_DATABASE_URL`/`TURSO_AUTH_TOKEN`が両方設定されていればTurso、
    そうでなければインメモリにフォールバックする（`SECRET_KEY`のdev-fallbackと同じ考え方）。
    """
    url = os.environ.get("TURSO_DATABASE_URL")
    token = os.environ.get("TURSO_AUTH_TOKEN")
    if url and token:
        return TursoHistoryStore(url, token)
    return InMemoryHistoryStore()
