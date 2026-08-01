# 0017. セッションCookieテストのflakiness修正

- Status: Accepted
- Date: 2026-07-25

## Context

`tests/test_app.py::test_session_cookie_does_not_expose_plaintext_answer`が確率的に失敗する
既知の問題があった。原因を調査したところ、テストがランダムに選ばれた2文字の国コード
（`correct_code`）を`Set-Cookie`ヘッダ全体の文字列に対して`not in`チェックしていたため、
Cookie属性名（`HttpOnly`/`Path`/`SameSite`等）自体にたまたま含まれる2文字と偶然一致して
いた（例: `th`はCookie属性`Path`の部分文字列`t`+`h`と一致）。暗号化トークンからの実際の
漏洩ではなく、テストの比較対象が広すぎたことが根本原因と判明。

## Decision

`Set-Cookie`ヘッダ全体ではなく、`session=`以降のCookie値部分のみを抽出して比較するように
修正する（`set_cookie.split(";", 1)[0].split("=", 1)[1]`）。

## Consequences

- Cookie属性名との偶然の部分一致を排除できるため、ローカルで30回連続実行して全て成功する
  ことを確認済み（修正前は5回に1回程度の頻度で失敗していた）
- `pytest`（16件）・`ruff check .`はグリーン
