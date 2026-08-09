import json
import logging
import os
import time
import uuid
from datetime import datetime, timedelta, timezone

from cryptography.fernet import InvalidToken
from flask import Flask, abort, g, render_template, request, session

from flagquiz.crypto import build_fernet
from flagquiz.flags import find_flag, get_flag, load_flags
from flagquiz.history import AnswerRecord, ChoicePresented, build_history_store
from flagquiz.question import DIFFICULTY_BANDS, generate_question
from flagquiz.similarity import distance, load_hashes

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key")
FERNET = build_fernet(app.secret_key)
# 利用ブラウザ識別用のuser_idを長期間保持するため、セッションCookie自体を長期化する
# (docs/adr/0022参照)。出題用の一時データ(correct_token等)も同じCookieに同居するが、
# 毎リクエスト上書きされるだけなので実害はない。
app.permanent_session_lifetime = timedelta(days=365)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

FLAGS = load_flags()
HASHES = load_hashes()
HISTORY = build_history_store()

DEFAULT_DIFFICULTY = "normal"


@app.before_request
def _start_timer():
    g.start_time = time.perf_counter()


@app.before_request
def _ensure_user_id():
    if "user_id" not in session:
        session["user_id"] = uuid.uuid4().hex
    session.permanent = True


@app.after_request
def _log_request(response):
    duration_ms = (time.perf_counter() - g.start_time) * 1000
    payload = {
        "path": request.path,
        "method": request.method,
        "status": response.status_code,
        "duration_ms": round(duration_ms, 1),
    }
    payload.update(g.get("answer_log_fields", {}))
    logger.info(json.dumps(payload))
    return response


def _resolve_difficulty(value: str | None) -> str:
    if value in DIFFICULTY_BANDS:
        return value
    return DEFAULT_DIFFICULTY


@app.route("/")
def index():
    difficulty = _resolve_difficulty(request.args.get("difficulty"))
    question = generate_question(FLAGS, HASHES, difficulty=difficulty)

    session["correct_token"] = FERNET.encrypt(question.correct_code.encode()).decode()
    session["difficulty"] = question.difficulty
    session["choices"] = question.choices
    session["asked_at"] = datetime.now(timezone.utc).isoformat()

    correct_flag = get_flag(question.correct_code, FLAGS)
    choice_flags = [get_flag(code, FLAGS) for code in question.choices]

    return render_template(
        "quiz.html",
        correct_flag=correct_flag,
        choice_flags=choice_flags,
        difficulty=question.difficulty,
        difficulties=list(DIFFICULTY_BANDS),
    )


@app.route("/answer", methods=["POST"])
def answer():
    correct_token = session.get("correct_token")
    choices = session.get("choices")
    asked_at = session.get("asked_at")
    difficulty = session.get("difficulty", DEFAULT_DIFFICULTY)
    if correct_token is None or choices is None or asked_at is None:
        abort(400)

    try:
        correct_code = FERNET.decrypt(correct_token.encode()).decode()
    except InvalidToken:
        abort(400)

    selected_code = request.form.get("choice")

    correct_flag = get_flag(correct_code, FLAGS)
    selected_flag = find_flag(selected_code, FLAGS)
    is_correct = selected_flag is not None and selected_code == correct_code

    g.answer_log_fields = {"difficulty": difficulty, "is_correct": is_correct}

    _save_history(
        difficulty=difficulty,
        correct_code=correct_code,
        selected_code=selected_code,
        is_correct=is_correct,
        choices=choices,
        asked_at=asked_at,
    )

    return render_template(
        "result.html",
        is_correct=is_correct,
        correct_flag=correct_flag,
        selected_flag=selected_flag,
        difficulty=difficulty,
    )


def _save_history(
    *,
    difficulty: str,
    correct_code: str,
    selected_code: str | None,
    is_correct: bool,
    choices: list[str],
    asked_at: str,
) -> None:
    presented = [
        ChoicePresented(
            code=code,
            phash_distance=distance(HASHES[correct_code], HASHES[code]),
            is_correct=(code == correct_code),
        )
        for code in choices
        if code in HASHES
    ]
    record = AnswerRecord(
        user_id=session["user_id"],
        difficulty=difficulty,
        correct_code=correct_code,
        selected_code=selected_code,
        is_correct=is_correct,
        choices=presented,
        asked_at=datetime.fromisoformat(asked_at),
        answered_at=datetime.now(timezone.utc),
    )
    try:
        HISTORY.save_answer(record)
    except Exception as e:
        # 履歴保存の失敗でクイズ本体を壊さない。個人特定情報(user_id等)はログに出さないが
        # (ADR-0021の既存方針を踏襲)、原因調査のため例外の型・メッセージは残す。
        logger.warning(
            json.dumps(
                {
                    "path": request.path,
                    "event": "history_save_failed",
                    "error": f"{type(e).__name__}: {e}",
                }
            )
        )


@app.route("/history")
def history():
    entries = HISTORY.recent_answers(session["user_id"], limit=20)
    view_entries = [
        {
            "entry": entry,
            "correct_flag": get_flag(entry.correct_code, FLAGS),
            "selected_flag": find_flag(entry.selected_code, FLAGS),
            "choice_flags": [(find_flag(c.code, FLAGS), c) for c in entry.choices],
        }
        for entry in entries
    ]
    return render_template("history.html", view_entries=view_entries)


if __name__ == "__main__":
    app.run(debug=True)
