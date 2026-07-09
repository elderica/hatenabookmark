# hatenabookmark

CLI tool to manage Hatena bookmarks via the REST API.

## Installation

```bash
uv sync
```

## Usage

```bash
# Show help
uv run hatenabookmark --help

# One-time OAuth setup (opens browser for authorization)
uv run hatenabookmark auth setup

# Setup without opening a browser (e.g. for headless environments)
uv run hatenabookmark auth setup --no-browser

# Check authentication status
uv run hatenabookmark auth status

# Add or update a bookmark
uv run hatenabookmark add <url> --comment "..." --tag tech --tag python

# List your bookmarks (default limit: 20, max 100)
uv run hatenabookmark list
uv run hatenabookmark list --tag python --limit 5
uv run hatenabookmark list --json

# Get bookmark info for a URL (public endpoint, no auth required)
uv run hatenabookmark get <url>

# Delete a bookmark
uv run hatenabookmark delete <url>            # prompts for confirmation
uv run hatenabookmark delete <url> --yes      # skip prompt

# Show configuration (secrets masked)
uv run hatenabookmark config show
uv run hatenabookmark config path
```

## Configuration

Configuration is stored in TOML at:

- Linux: `~/.config/hatenabookmark/config.toml`
- macOS: `~/Library/Application Support/hatenabookmark/config.toml`

File permissions are set to `0600` (owner read/write only).

Environment variables override config file values:

| Variable | Description |
| --- | --- |
| `HATENA_CONSUMER_KEY` | OAuth consumer key |
| `HATENA_CONSUMER_SECRET` | OAuth consumer secret |
| `HATENA_ACCESS_TOKEN` | OAuth access token |
| `HATENA_ACCESS_TOKEN_SECRET` | OAuth access token secret |
| `HATENA_USER_AGENT` | Custom User-Agent string |

## Development

```bash
uv sync
uv run pytest
uv run ruff check
uv run ruff format
```

## Status

✅ Working: OAuth setup, add/list/get/delete, JSON output, public entry lookup.
