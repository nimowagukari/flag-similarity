# 0010. Pythonライブラリ管理をuvへ移行

- Status: Accepted
- Date: 2026-07-19

## Context

Pythonライブラリ管理は`requirements.txt`ベースで運用していた。

## Decision

`requirements.txt`から`uv`（`pyproject.toml` + `uv.lock`）に移行する。devcontainer/
`Dockerfile`/CIすべてでuvバージョンを固定し（0.11.29）、`uv sync --frozen`で常に同じ断面を
再現できるようにする。

## Consequences

- ローカル・CI・本番Dockerビルドで依存関係の断面が一致することを保証できる
- 以降の依存追加は`uv add`（例: `cryptography`, `cairosvg`）で行う運用に統一
