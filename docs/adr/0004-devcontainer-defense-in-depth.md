# 0004. 開発環境の隔離方式（多層防御の当初計画）

- Status: Superseded by ADR-0006
- Date: 2026-07-11 頃

## Context

AIエージェント(Claude Code)を最大限活用しつつ、セキュリティ観点で安全に使えるよう開発環境を
整備したい。

## Decision

Devcontainer隔離＋iptablesファイアウォール＋ネイティブサンドボックス検討の多層防御を志向する。

| 観点 | 決定 |
| --- | --- |
| 隔離の方式 | Devcontainer（Docker）。Claude Code自身もコンテナ内で実行する（ホストでは動かさない） |
| コンテナのベース | `python:3.12-slim` + `git`/`gh`/`tmux`/`jq`、non-rootユーザー`vscode`、`/workspaces/flag-similarity`で作業 |
| Claude Codeのネイティブサンドボックス | `bubblewrap`/`socat`導入、`seccomp=unconfined`指定 |
| 外部ドメインへの通信制限 | `.devcontainer/init-firewall.sh`によるドメイン許可リスト方式 |
| permission.deny/ask | 破壊的操作（`rm -rf`、`git push --force`、`git reset --hard`等）は`deny`、`pip install`等は`ask`（要確認） |

## Consequences

- **ファイアウォール・ネイティブサンドボックスを採用した理由**: ホスト環境を汚染・破壊する
  リスクを避けつつ、外部への不要な通信も遮断する多層防御を志向した。
- **permission.denyとaskを使い分ける理由**: 破壊的・復元困難な操作は問答無用で拒否(`deny`)する
  一方、`pip install`等の通常の開発操作まで拒否すると生産性を損なうため、確認(`ask`)に留めた。
  この区分はADR-0006以降も維持される。
- 本番リリース作業（AWS SSO、Terraform、各種AWS APIアクセス）を進める中で、ドメイン許可
  リストの追随コストが開発速度のボトルネックとなり、ADR-0006でファイアウォール・ネイティブ
  サンドボックスは廃止された。
