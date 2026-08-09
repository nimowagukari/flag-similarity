import json
import logging

import pytest

from app import FERNET, HISTORY, app


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


def test_index_returns_200_and_four_choices(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert resp.data.count(b'name="choice"') == 4


def test_answer_with_correct_choice_shows_correct_message(client):
    client.get("/")
    with client.session_transaction() as sess:
        correct_code = FERNET.decrypt(sess["correct_token"].encode()).decode()

    resp = client.post("/answer", data={"choice": correct_code})
    assert resp.status_code == 200
    assert "正解！".encode() in resp.data


def test_answer_with_wrong_choice_shows_incorrect_message(client):
    client.get("/")
    with client.session_transaction() as sess:
        correct_code = FERNET.decrypt(sess["correct_token"].encode()).decode()

    wrong_code = "jp" if correct_code != "jp" else "us"
    resp = client.post("/answer", data={"choice": wrong_code})
    assert resp.status_code == 200
    assert "不正解".encode() in resp.data


def test_answer_logs_difficulty_and_correctness(client, caplog):
    client.get("/")
    with client.session_transaction() as sess:
        correct_code = FERNET.decrypt(sess["correct_token"].encode()).decode()

    with caplog.at_level(logging.INFO, logger="app"):
        client.post("/answer", data={"choice": correct_code})

    payloads = [json.loads(r.message) for r in caplog.records if r.name == "app"]
    answer_log = next(p for p in payloads if p["path"] == "/answer")
    assert answer_log["difficulty"] == "normal"
    assert answer_log["is_correct"] is True


def test_answer_logs_incorrect_choice(client, caplog):
    client.get("/")
    with client.session_transaction() as sess:
        correct_code = FERNET.decrypt(sess["correct_token"].encode()).decode()

    wrong_code = "jp" if correct_code != "jp" else "us"
    with caplog.at_level(logging.INFO, logger="app"):
        client.post("/answer", data={"choice": wrong_code})

    payloads = [json.loads(r.message) for r in caplog.records if r.name == "app"]
    answer_log = next(p for p in payloads if p["path"] == "/answer")
    assert answer_log["is_correct"] is False


def test_answer_with_unknown_choice_code_is_treated_as_incorrect(client):
    client.get("/")
    resp = client.post("/answer", data={"choice": "not-a-real-code"})
    assert resp.status_code == 200
    assert "不正解".encode() in resp.data


def test_session_cookie_does_not_expose_plaintext_answer(client):
    resp = client.get("/")
    with client.session_transaction() as sess:
        correct_code = FERNET.decrypt(sess["correct_token"].encode()).decode()

    set_cookie = resp.headers.get("Set-Cookie", "")
    # HttpOnly/Path/SameSite等のCookie属性名には無関係の2文字が偶然含まれうる
    # (例: "th"は"Path"の部分文字列)ため、Cookieの値部分のみを比較対象にする
    cookie_value = set_cookie.split(";", 1)[0].split("=", 1)[1]
    assert correct_code not in cookie_value
    assert "correct_code" not in cookie_value


def test_index_stores_choices_and_asked_at_in_session(client):
    client.get("/")
    with client.session_transaction() as sess:
        assert len(sess["choices"]) == 4
        assert sess["asked_at"]


def test_user_id_persists_across_requests(client):
    client.get("/")
    with client.session_transaction() as sess:
        user_id_1 = sess["user_id"]

    client.get("/")
    with client.session_transaction() as sess:
        user_id_2 = sess["user_id"]

    assert user_id_1 == user_id_2


def test_answer_saves_history_record(client):
    client.get("/")
    with client.session_transaction() as sess:
        correct_code = FERNET.decrypt(sess["correct_token"].encode()).decode()
        user_id = sess["user_id"]

    client.post("/answer", data={"choice": correct_code})

    entries = HISTORY.recent_answers(user_id)
    assert len(entries) == 1
    assert entries[0].correct_code == correct_code
    assert entries[0].selected_code == correct_code
    assert entries[0].is_correct is True
    assert len(entries[0].choices) == 4


def test_history_route_is_empty_for_new_client(client):
    resp = client.get("/history")
    assert resp.status_code == 200
    assert "まだ回答履歴がありません".encode() in resp.data


def test_history_route_shows_recent_answer(client):
    client.get("/")
    with client.session_transaction() as sess:
        correct_code = FERNET.decrypt(sess["correct_token"].encode()).decode()

    client.post("/answer", data={"choice": correct_code})

    resp = client.get("/history")
    assert resp.status_code == 200
    assert "まだ回答履歴がありません".encode() not in resp.data
