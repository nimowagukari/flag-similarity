#!/usr/bin/env bash
# SessionStart hook: SPEC.md（現在の仕様・過去の意思決定履歴の保存場所）を
# 毎セッション開始時に自動でコンテキストへ注入する。
set -euo pipefail

repo_root="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$repo_root"

if [ ! -f SPEC.md ]; then
  exit 0
fi

content="$(cat SPEC.md)"
jq -n --arg content "$content" \
  '{hookSpecificOutput: {hookEventName: "SessionStart", additionalContext: $content}}'
