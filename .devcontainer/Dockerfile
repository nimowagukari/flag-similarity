FROM python:3.12-slim

# git, ca-certificates, curl: 依存取得・Claude Codeインストールに必要
# gh: GitHub CLI（PR操作等）, tmux: 長時間ジョブ・複数ペイン作業用
# jq: JSON整形・各種API応答のパース用
# libcairo2: cairosvg（scripts/generate_flag_pngs.pyでのSVG→PNG変換）のランタイム依存
# xz-utils: Turso CLIインストーラがlibsql-server(sqld)同梱物を.tar.xzで展開するのに必要
RUN apt-get update && apt-get install -y --no-install-recommends \
    sudo \
    git \
    ca-certificates \
    curl \
    gh \
    tmux \
    jq \
    libcairo2 \
    xz-utils \
    && rm -rf /var/lib/apt/lists/*

# devcontainer標準のnon-rootユーザー
RUN useradd --create-home --shell /bin/bash vscode

RUN mkdir -p /workspaces/flag-similarity && chown vscode:vscode /workspaces/flag-similarity

# ~/.claude を名前付きボリュームで永続化するため、事前にvscode所有で作成しておく
# (ボリューム初回マウント時、イメージ側の内容・所有権がそのままコピーされる)
RUN mkdir -p /home/vscode/.claude && chown vscode:vscode /home/vscode/.claude

USER vscode
WORKDIR /workspaces/flag-similarity

# Claude Code CLI (Node不要のネイティブバイナリ版インストーラ)
RUN curl -fsSL https://claude.ai/install.sh | bash

# uv (Pythonライブラリ管理。requirements.txtではなくpyproject.toml/uv.lockを使う)
# バージョンはDockerfile/ci.ymlと合わせる
RUN curl -fsSL https://astral.sh/uv/0.11.29/install.sh | sh

# Turso CLI (回答履歴の永続化先DBの作成・管理用。infra/README.md参照)
# 公式devcontainer featureが無いためuv/Claude Code CLIと同様curlインストール。
# インストーラが~/.bashrcにもPATHを追記するが、それはVS Codeの対話ターミナル用。
# Claude Code自身が使うBashツールは非対話シェルで~/.bashrcを読まないため、
# uv/claudeと同じく下記ENV PATHでの明示追加が必要
RUN curl -fsSL https://get.tur.so/install.sh | bash

ENV PATH="/home/vscode/.local/bin:/home/vscode/.turso:${PATH}"
