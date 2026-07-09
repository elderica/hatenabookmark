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

import json
import sys
import webbrowser

import typer
from rich.console import Console
from rich.table import Table

from hatenabookmark import __version__
from hatenabookmark.api import (
    APIError,
    NotAuthenticatedError,
    add_bookmark,
    delete_bookmark,
    get_entry,
    list_bookmarks,
)
from hatenabookmark.auth import (
    AuthenticationError,
    get_access_token,
    get_authorize_url,
    get_request_token,
)
from hatenabookmark.config import Config

app = typer.Typer(
    name="hatenabookmark",
    help="CLI tool to manage Hatena bookmarks via the REST API",
    no_args_is_help=True,
    add_completion=False,
)
console = Console(stderr=True)


def _exit_with_error(message: str, *, code: int = 1) -> None:
    """Print a styled error to stderr and exit non-zero."""
    console.print(f"[red]error:[/red] {message}")
    raise typer.Exit(code)


# ---------- auth (subcommand group) ----------
auth_app = typer.Typer(help="OAuth 1.0a authentication setup")
app.add_typer(auth_app, name="auth")


@auth_app.command("setup")
def auth_setup(
    no_browser: bool = typer.Option(
        False,
        "--no-browser",
        help="Don't open the browser automatically; print the URL instead.",
    ),
    consumer_key: str | None = typer.Option(
        None,
        "--consumer-key",
        envvar="HATENA_CONSUMER_KEY",
        help="Hatena OAuth consumer key (or HATENA_CONSUMER_KEY).",
    ),
    consumer_secret: str | None = typer.Option(
        None,
        "--consumer-secret",
        envvar="HATENA_CONSUMER_SECRET",
        help="Hatena OAuth consumer secret (or HATENA_CONSUMER_SECRET).",
    ),
) -> None:
    """Run OAuth 1.0a setup flow (opens browser for authorization)."""
    config = Config.load()
    # CLI flags / env vars win over file values for one-off overrides
    if consumer_key:
        config.consumer_key = consumer_key
    if consumer_secret:
        config.consumer_secret = consumer_secret
    if not config.has_consumer:
        _exit_with_error(
            "Consumer key/secret not set. Pass --consumer-key/--consumer-secret, "
            "set HATENA_CONSUMER_KEY/HATENA_CONSUMER_SECRET, "
            "or put them in your config file."
        )

    try:
        request_token = get_request_token(
            config.consumer_key,
            config.consumer_secret,
            user_agent=config.user_agent,
        )
    except AuthenticationError as exc:
        _exit_with_error(f"Request token failed: {exc}")

    authorize_url = get_authorize_url(request_token.key)
    console.print(
        f"[bold]1.[/bold] Open this URL in your browser and click '許可' (Allow):\n"
        f"   [cyan]{authorize_url}[/cyan]"
    )
    if not no_browser:
        try:
            webbrowser.open(authorize_url)
            console.print("   (browser opened automatically)")
        except webbrowser.Error:
            console.print("   (could not open browser; please open it manually)")

    verifier = typer.prompt("\n2. Paste the verifier (PIN) shown on the authorization page").strip()
    if not verifier:
        _exit_with_error("verifier must not be empty")

    try:
        access_token = get_access_token(
            config.consumer_key,
            config.consumer_secret,
            request_token,
            verifier,
            user_agent=config.user_agent,
        )
    except AuthenticationError as exc:
        _exit_with_error(f"Access token failed: {exc}")

    config.access_token = access_token.key
    config.access_token_secret = access_token.secret
    config.save()
    console.print(
        f"\n[green]✓ Authentication complete.[/green] Tokens saved to {config.config_path}"
    )


@auth_app.command("status")
def auth_status() -> None:
    """Show current OAuth configuration status."""
    config = Config.load()
    table = Table(title="Authentication status", show_header=False)
    table.add_column("Field", style="bold")
    table.add_column("Status")
    table.add_row(
        "config path",
        str(config.config_path) + (" (missing)" if not config.config_path.exists() else ""),
    )
    table.add_row(
        "consumer key",
        "[green]set[/green]" if config.has_consumer else "[red]missing[/red]",
    )
    table.add_row(
        "access token",
        "[green]set[/green]" if config.has_access_token else "[red]missing[/red]",
    )
    table.add_row(
        "ready to use",
        "[green]yes[/green]"
        if config.is_fully_authenticated
        else "[yellow]no[/yellow] — run `hatenabookmark auth setup`",
    )
    console.print(table)


# ---------- config (subcommand group) ----------
config_app = typer.Typer(help="Manage configuration")
app.add_typer(config_app, name="config")


@config_app.command("show")
def config_show() -> None:
    """Show current configuration (secrets masked)."""
    config = Config.load()
    table = Table(title="Configuration", show_header=False)
    for key, value in config.masked_dict().items():
        table.add_row(key, str(value))
    console.print(table)


@config_app.command("path")
def config_path() -> None:
    """Show the configuration file path."""
    typer.echo(str(Config.config_path()))


# ---------- bookmark CRUD ----------
@app.command()
def add(
    url: str = typer.Argument(..., help="URL to bookmark"),
    comment: str | None = typer.Option(None, "--comment", "-c", help="Bookmark comment"),
    tag: list[str] | None = typer.Option(None, "--tag", "-t", help="Tag (repeatable)"),  # noqa: B008
    private: bool = typer.Option(False, "--private", help="Bookmark as private (not public)"),
    no_private: bool = typer.Option(
        False, "--no-private", help="Bookmark as public (override config default)"
    ),
) -> None:
    """Add or update a bookmark."""
    config = Config.load()
    tags = tag if tag is not None else list(config.default_tags)
    use_private = private or (config.default_private and not no_private)
    try:
        result = add_bookmark(
            config,
            url,
            comment=comment,
            tags=tags,
            private=use_private,
        )
    except NotAuthenticatedError as exc:
        _exit_with_error(str(exc))
    except APIError as exc:
        _exit_with_error(str(exc))
    typer.echo(json.dumps(result, ensure_ascii=False, indent=2))


@app.command("list")
def list_bookmarks_cmd(
    tag: str | None = typer.Option(None, "--tag", "-t", help="Filter by tag"),
    limit: int = typer.Option(
        20, "--limit", "-n", help="Maximum number of bookmarks", min=1, max=100
    ),
    json_output: bool = typer.Option(False, "--json", help="Output raw JSON instead of a table"),
) -> None:
    """List your bookmarks."""
    config = Config.load()
    try:
        items = list_bookmarks(config, tag=tag, limit=limit)
    except NotAuthenticatedError as exc:
        _exit_with_error(str(exc))
    except APIError as exc:
        _exit_with_error(str(exc))

    if json_output:
        typer.echo(json.dumps(items, ensure_ascii=False, indent=2))
        return

    if not items:
        typer.echo("(no bookmarks)")
        return

    table = Table(title=f"Bookmarks ({len(items)})")
    table.add_column("Title", style="bold", overflow="fold")
    table.add_column("URL", overflow="fold")
    table.add_column("Count", justify="right")
    table.add_column("Tags")
    for item in items:
        table.add_row(
            item.get("title", ""),
            item.get("url", ""),
            str(item.get("count", "")),
            ", ".join(item.get("tags", []) or []),
        )
    console.print(table)


@app.command()
def get(
    url: str = typer.Argument(..., help="URL to look up"),
) -> None:
    """Get bookmark information for a URL (public endpoint, no auth required)."""
    config = Config.load()
    try:
        data = get_entry(url, config.user_agent)
    except APIError as exc:
        _exit_with_error(str(exc))
    typer.echo(json.dumps(data, ensure_ascii=False, indent=2))


@app.command()
def delete(
    url: str = typer.Argument(..., help="URL to delete"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation prompt"),
) -> None:
    """Delete a bookmark."""
    if not yes:
        typer.confirm(f"Delete bookmark for {url}?", abort=True)
    config = Config.load()
    try:
        delete_bookmark(config, url)
    except NotAuthenticatedError as exc:
        _exit_with_error(str(exc))
    except APIError as exc:
        _exit_with_error(str(exc))
    typer.echo(f"Deleted: {url}")


# ---------- meta ----------
@app.command()
def version() -> None:
    """Show version information."""
    typer.echo(f"hatenabookmark {__version__}")


def main() -> None:
    """Console script entry point."""
    try:
        app()
    except KeyboardInterrupt:
        sys.exit(130)


if __name__ == "__main__":
    main()
