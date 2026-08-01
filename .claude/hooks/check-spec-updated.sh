#!/usr/bin/env bash
# Stop hook: コード/インフラに未コミット変更があるのにSPEC.md/docs/adr/ROADMAP.mdの
# いずれも更新されていない場合、一度だけ気づかせて作業終了をブロックする。
set -euo pipefail

input="$(cat)"
stop_hook_active="$(printf '%s' "$input" | jq -r '.stop_hook_active // false')"

# ループ防止: 直前にこのhookがブロックした結果としての2回目の停止試行は必ず許可する。
if [ "$stop_hook_active" = "true" ]; then
  exit 0
fi

repo_root="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$repo_root"

watched_changed=false
docs_changed=false

while IFS= read -r line; do
  [ -z "$line" ] && continue
  # "XY path" or "XY orig -> new" (rename)。ステータス2文字+空白を除去し、
  # renameの場合は新しいパス側を見る。
  path="${line:3}"
  case "$path" in
    *" -> "*)
      path="${path#*" -> "}"
      ;;
  esac

  case "$path" in
    SPEC.md | ROADMAP.md | docs/adr/*)
      docs_changed=true
      ;;
    CLAUDE.md | tests/* | .claude/* | uv.lock | .devcontainer/devcontainer-lock.json)
      ;;
    *)
      watched_changed=true
      ;;
  esac
done <<<"$(git status --porcelain)"

if [ "$watched_changed" = "true" ] && [ "$docs_changed" = "false" ]; then
  reason='コード/インフラに未コミットの変更がありますが、SPEC.md・docs/adr/・ROADMAP.mdのいずれも更新されていません。変更内容に応じてこれらのドキュメントを更新するか、更新不要と判断した場合はその旨を明示してから作業を終えてください。'
  jq -n --arg reason "$reason" \
    '{decision: "block", reason: $reason, systemMessage: $reason}'
fi

exit 0
