"""CLI entry point for hatenabookmark.

Subcommands:
  auth      OAuth 1.0a authentication setup
  add       Add or update a bookmark
  list      List your bookmarks
  get       Get information about a bookmark
  delete    Delete a bookmark
  config    Manage configuration
  version   Show version
"""

from __future__ import annotations

from typing import Optional

import typer

from hatenabookmark import __version__

app = typer.Typer(
    name="hatenabookmark",
    help="CLI tool to manage Hatena bookmarks via the REST API",
    no_args_is_help=True,
    add_completion=False,
)

# ---------- auth (subcommand group) ----------
auth_app = typer.Typer(help="OAuth 1.0a authentication setup")
app.add_typer(auth_app, name="auth")


@auth_app.command("setup")
def auth_setup() -> None:
    """Run OAuth 1.0a setup flow (opens browser for authorization)."""
    typer.echo("OAuth setup: not yet implemented")


@auth_app.command("status")
def auth_status() -> None:
    """Show current OAuth configuration status."""
    typer.echo("Auth status: not yet implemented")


# ---------- config (subcommand group) ----------
config_app = typer.Typer(help="Manage configuration")
app.add_typer(config_app, name="config")


@config_app.command("show")
def config_show() -> None:
    """Show current configuration (secrets masked)."""
    typer.echo("Config show: not yet implemented")


@config_app.command("path")
def config_path() -> None:
    """Show the configuration file path."""
    typer.echo("Config path: not yet implemented")


# ---------- bookmark CRUD ----------
@app.command()
def add(
    url: str = typer.Argument(..., help="URL to bookmark"),
    comment: Optional[str] = typer.Option(
        None, "--comment", "-c", help="Bookmark comment"
    ),
    tags: Optional[list[str]] = typer.Option(
        None, "--tag", "-t", help="Tag (repeatable)"
    ),
    private: bool = typer.Option(
        False, "--private", help="Bookmark as private (not public)"
    ),
) -> None:
    """Add or update a bookmark."""
    typer.echo(f"Add: {url} (not yet implemented)")


@app.command("list")
def list_bookmarks(
    tag: Optional[str] = typer.Option(None, "--tag", "-t", help="Filter by tag"),
    limit: int = typer.Option(20, "--limit", "-n", help="Maximum number of bookmarks"),
) -> None:
    """List your bookmarks."""
    typer.echo("List: not yet implemented")


@app.command()
def get(
    url: str = typer.Argument(..., help="URL to look up"),
) -> None:
    """Get information about a bookmark."""
    typer.echo(f"Get: {url} (not yet implemented)")


@app.command()
def delete(
    url: str = typer.Argument(..., help="URL to delete"),
) -> None:
    """Delete a bookmark."""
    typer.echo(f"Delete: {url} (not yet implemented)")


# ---------- meta ----------
@app.command()
def version() -> None:
    """Show version information."""
    typer.echo(f"hatenabookmark {__version__}")
