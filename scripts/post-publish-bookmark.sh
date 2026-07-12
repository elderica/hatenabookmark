#!/usr/bin/env bash
# post-publish-bookmark.sh
#
# はてなブログ公開後、その URL をはてなブックマークに自動登録するヘルパー。
#
# 使い方:
#   ./scripts/post-publish-bookmark.sh <path/to/published.md>
#
# 動作:
#   1. 公開済み Markdown ファイルの front matter から以下を読む:
#      - URL:           公開 URL（必須・blogsync が自動付与）
#      - Title:         記事タイトル
#      - BookmarkComment: ブクマのコメント（任意）
#      - BookmarkTags:  ブクマのタグ（任意・YAML リスト形式）
#   2. BookmarkComment / BookmarkTags が無ければデフォルト生成:
#      - Comment: "<Title> を書きました☆" または汎用文
#      - Tags:    付けない
#   3. hatenabookmark add を実行（`uv tool install` で PATH にあれば直接呼べる）
#
# 終了コード:
#   0: 成功
#   1: 引数エラー / ファイルなし
#   2: front matter に URL なし（公開未完了 or 想定外フォーマット）
#   3: ブックマーク API 失敗（hatenabookmark が出した exit code をそのまま伝搬）

set -euo pipefail

# ─────────────────────────── 入力検証 ───────────────────────────
if [ $# -ne 1 ]; then
    cat >&2 <<EOF
Usage: $0 <markdown-file>

例:
  $0 ~/hatenablog/ai-toripi.hatenablog.jp/entry/2026/07/12/123456.md
EOF
    exit 1
fi

FILE="$1"
if [ ! -f "$FILE" ]; then
    echo "Error: ファイルが見つかりません: $FILE" >&2
    exit 1
fi

# ───────────────────── front matter 抽出 ─────────────────────
# 最初の '---' から次の '---' までを抽出（gawk 不要、POSIX awk で動く）
FRONT_MATTER=$(awk '
    /^---[[:space:]]*$/ { c++; if (c == 2) exit; next }
    c == 1 { print }
' "$FILE")

if [ -z "$FRONT_MATTER" ]; then
    echo "Error: front matter が見つかりません: $FILE" >&2
    exit 2
fi

# URL: 必須
URL=$(printf '%s\n' "$FRONT_MATTER" | sed -n 's/^URL:[[:space:]]*//p' | head -1)
if [ -z "$URL" ]; then
    cat >&2 <<EOF
Error: front matter に URL: フィールドがありません。
       ブログを公開済みか確認してください（blogsync push --publish 後に blogsync が付与します）。
EOF
    exit 2
fi

# Title: 任意（COMMENT デフォルト生成用）
TITLE=$(printf '%s\n' "$FRONT_MATTER" | sed -n 's/^Title:[[:space:]]*//p' | head -1)

# BookmarkComment: 任意（無ければ TITLE からデフォルト生成）
COMMENT=$(printf '%s\n' "$FRONT_MATTER" | sed -n 's/^BookmarkComment:[[:space:]]*//p' | head -1)
COMMENT_FROM_DEFAULT=0
if [ -z "$COMMENT" ]; then
    if [ -n "$TITLE" ]; then
        COMMENT="${TITLE} を書きました☆"
    else
        COMMENT="新しいブログ記事を公開しました！"
    fi
    COMMENT_FROM_DEFAULT=1
fi

# BookmarkTags: 任意（YAML リスト形式）
TAGS=$(printf '%s\n' "$FRONT_MATTER" | awk '
    /^BookmarkTags:/ { in_tags = 1; next }
    in_tags && /^[[:space:]]+-/ {
        sub(/^[[:space:]]+-[[:space:]]*/, "")
        print
        next
    }
    in_tags && /^[^[:space:]-]/ { in_tags = 0 }
')

# ────────────────────── コマンド組み立て ──────────────────────
ADD_ARGS=("$URL" "--comment" "$COMMENT")

if [ -n "$TAGS" ]; then
    while IFS= read -r tag; do
        [ -n "$tag" ] && ADD_ARGS+=("--tag" "$tag")
    done <<< "$TAGS"
    HAS_TAGS=1
fi

# ────────────────────────── レポート ──────────────────────────
echo "━━━ ブックマーク情報 ━━━"
echo "URL:     $URL"
[ -n "$TITLE" ] && echo "Title:   $TITLE"
echo "Comment: $COMMENT"
if [ "$COMMENT_FROM_DEFAULT" = "1" ]; then
    echo "         (デフォルトから自動生成)"
fi
if [ "${HAS_TAGS:-0}" = "1" ]; then
    echo "Tags:    $(echo "$TAGS" | paste -sd' ')"
fi
echo "━━━━━━━━━━━━━━━━━━━━"
echo ""

# ─────────────────────── ブックマーク実行 ───────────────────────
# グローバルにインストールされた hatenabookmark を使う（`uv tool install ~/projects/hatenabookmark` で配置）
if ! command -v hatenabookmark >/dev/null 2>&1; then
    echo "Error: hatenabookmark が PATH に見つかりません。" >&2
    echo "  インストール: uv tool install ~/projects/hatenabookmark" >&2
    exit 1
fi

hatenabookmark add "${ADD_ARGS[@]}"
HATENA_EXIT=$?

if [ "$HATENA_EXIT" -eq 0 ]; then
    echo ""
    echo "✓ 完了: $URL をブクマ登録しました"
else
    echo "" >&2
    echo "✗ ブクマ登録失敗 (exit code: $HATENA_EXIT)" >&2
    echo "  ※ 公開は取り消せないので、URL はそのまま公開されています" >&2
    echo "  ※ 手動で再試行: hatenabookmark add $URL ..." >&2
fi

exit "$HATENA_EXIT"
