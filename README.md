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

# One-time OAuth setup
uv run hatenabookmark auth setup

# Add a bookmark
uv run hatenabookmark add <url> --comment "..." --tag tech

# List your bookmarks
uv run hatenabookmark list

# Get information about a specific bookmark
uv run hatenabookmark get <url>

# Delete a bookmark
uv run hatenabookmark delete <url>

# Show configuration
uv run hatenabookmark config show
```

## Configuration

Configuration is stored in TOML at:

- Linux: `~/.config/hatenabookmark/config.toml`
- macOS: `~/Library/Application Support/hatenabookmark/config.toml`

File permissions are set to `0600` (owner read/write only).

## Development

```bash
uv sync
uv run pytest
uv run ruff check
uv run ruff format
```

## Status

🚧 Under development. Only the CLI structure is in place; functionality is stubbed.
