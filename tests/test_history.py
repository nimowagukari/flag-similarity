from datetime import datetime, timedelta, timezone

import pytest

from flagquiz.history import (
    AnswerRecord,
    ChoicePresented,
    InMemoryHistoryStore,
    build_history_store,
)


def _make_record(user_id: str = "u1", *, asked_at: datetime | None = None) -> AnswerRecord:
    now = asked_at or datetime.now(timezone.utc)
    return AnswerRecord(
        user_id=user_id,
        difficulty="normal",
        correct_code="jp",
        selected_code="jp",
        is_correct=True,
        choices=[
            ChoicePresented(code="jp", phash_distance=0, is_correct=True),
            ChoicePresented(code="kr", phash_distance=4, is_correct=False),
            ChoicePresented(code="cn", phash_distance=10, is_correct=False),
            ChoicePresented(code="tw", phash_distance=15, is_correct=False),
        ],
        asked_at=now,
        answered_at=now + timedelta(seconds=3),
    )


def test_save_and_recent_answers_returns_newest_first():
    store = InMemoryHistoryStore()
    base = datetime.now(timezone.utc)
    store.save_answer(_make_record(asked_at=base))
    store.save_answer(_make_record(asked_at=base + timedelta(seconds=10)))
    store.save_answer(_make_record(asked_at=base + timedelta(seconds=5)))

    entries = store.recent_answers("u1")

    assert [e.asked_at for e in entries] == sorted(
        (e.asked_at for e in entries), reverse=True
    )


def test_recent_answers_respects_limit():
    store = InMemoryHistoryStore()
    for _ in range(5):
        store.save_answer(_make_record())

    assert len(store.recent_answers("u1", limit=3)) == 3


def test_recent_answers_is_isolated_per_user():
    store = InMemoryHistoryStore()
    store.save_answer(_make_record(user_id="u1"))
    store.save_answer(_make_record(user_id="u2"))

    entries = store.recent_answers("u1")

    assert len(entries) == 1
    assert entries[0].user_id == "u1"


def test_recent_answers_is_empty_for_unknown_user():
    store = InMemoryHistoryStore()
    assert store.recent_answers("nobody") == []


def test_save_answer_assigns_incrementing_ids():
    store = InMemoryHistoryStore()
    store.save_answer(_make_record())
    store.save_answer(_make_record())

    entries = store.recent_answers("u1", limit=10)

    assert {e.id for e in entries} == {1, 2}


def test_build_history_store_falls_back_to_memory_when_turso_env_vars_are_unset(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.delenv("TURSO_DATABASE_URL", raising=False)
    monkeypatch.delenv("TURSO_AUTH_TOKEN", raising=False)

    assert isinstance(build_history_store(), InMemoryHistoryStore)
