"""CartPilot CLI entry point.

Usage:
    python -m cli.main --help
    python -m cli.main db init
    python -m cli.main db reset
    python -m cli.main db status
"""

from __future__ import annotations

import typer
from rich.console import Console
from rich.table import Table

app = typer.Typer(
    name="cartpilot",
    help="CartPilot — administrative CLI",
    add_completion=False,
)
db_app = typer.Typer(help="Database commands")
scrape_app = typer.Typer(help="Scraping commands")
app.add_typer(db_app, name="db")
app.add_typer(scrape_app, name="scrape")

console = Console()


# ── DB Commands ───────────────────────────────────────────────────────────────

@db_app.command("init")
def db_init() -> None:
    """Create all database tables."""
    from app.core.config import get_settings
    from app.db.session import create_all_tables
    from app.logging import setup_logging

    settings = get_settings()
    setup_logging(settings.log_dir, settings.log_level)

    console.print("[bold cyan]CartPilot[/] — initialising database…")
    create_all_tables()
    console.print("[green]✓[/] Database tables created successfully.")


@db_app.command("reset")
def db_reset(
    confirm: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation prompt"),
) -> None:
    """Drop and recreate all tables. DESTRUCTIVE."""
    if not confirm:
        typer.confirm(
            "⚠️  This will DELETE all data. Are you sure?",
            abort=True,
        )
    from app.core.config import get_settings
    from app.db.session import create_all_tables, drop_all_tables
    from app.logging import setup_logging

    settings = get_settings()
    setup_logging(settings.log_dir, settings.log_level)

    console.print("[bold red]Dropping all tables…[/]")
    drop_all_tables()
    console.print("[bold cyan]Recreating tables…[/]")
    create_all_tables()
    console.print("[green]✓[/] Database reset complete.")


@db_app.command("status")
def db_status() -> None:
    """Check database connectivity."""
    from app.db.session import health_check

    ok = health_check()
    if ok:
        console.print("[green]✓[/] Database is reachable.")
    else:
        console.print("[red]✗[/] Database is NOT reachable. Check DATABASE_URL in .env")
        raise typer.Exit(code=1)


# ── Config Command ────────────────────────────────────────────────────────────

@app.command("config")
def show_config() -> None:
    """Display current configuration (secrets redacted)."""
    from app.core.config import get_settings

    settings = get_settings()
    table = Table(title="CartPilot Configuration", show_header=True, header_style="bold cyan")
    table.add_column("Key", style="cyan", no_wrap=True)
    table.add_column("Value")

    safe_items = {
        "app_name": settings.app_name,
        "app_env": settings.app_env,
        "app_version": settings.app_version,
        "app_debug": str(settings.app_debug),
        "database_url": settings.database_url,
        "log_level": settings.log_level,
        "log_dir": settings.log_dir,
        "openai_model": settings.openai_model,
        "openai_api_key": "*** SET ***" if settings.openai_api_key else "(not set)",
        "ai_configured": str(settings.ai_configured),
        "scraper_headless": str(settings.scraper_headless),
    }

    for key, value in safe_items.items():
        table.add_row(key, value)

    console.print(table)


# ── Scrape Commands ───────────────────────────────────────────────────────────

@scrape_app.command("list")
def scrape_list() -> None:
    """List all registered scraper providers."""
    from app.scrapers.providers.manager import ProviderManager

    manager = ProviderManager()
    providers = manager.list_providers()

    if not providers:
        console.print("[yellow]No providers registered yet.[/] (Add providers in Phase 4)")
        return

    table = Table(
        title="Registered Scraper Providers",
        show_header=True,
        header_style="bold cyan",
    )
    table.add_column("Chain Slug", style="cyan")
    table.add_column("Country")
    table.add_column("Fetcher")
    table.add_column("Req/s")
    table.add_column("Class")

    for p in providers:
        table.add_row(
            p["chain_slug"],
            p["country_code"],
            p["fetcher_type"],
            str(p["requests_per_second"]),
            p["class"],
        )

    console.print(table)


@scrape_app.command("run")
def scrape_run(
    provider_slug: str = typer.Argument(..., metavar="PROVIDER", help="Chain slug (e.g. 'lidl')"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Parse and normalize but do NOT write to DB"),
    store_id: int = typer.Option(None, "--store-id", help="Target store DB id (required for live writes)"),
    limit: int = typer.Option(None, "--limit", help="Stop after N products (useful for quick tests)"),
) -> None:
    """Run the scraping pipeline for one provider.

    Dry-run mode (recommended for first-run verification):
        cartpilot scrape run lidl --dry-run

    Live mode (requires --store-id of an existing Store row):
        cartpilot scrape run lidl --store-id 1

    Quick smoke test (10 products only):
        cartpilot scrape run lidl --dry-run --limit 10
    """
    import time
    from app.core.config import get_settings
    from app.db.session import get_session
    from app.logging import setup_logging
    from app.scrapers.providers.manager import ProviderManager
    from app.scrapers.scheduler.runner import ScrapeRunner
    from app.scrapers.writers.noop_writer import NoOpWriter
    from app.scrapers.writers.product_writer import ProductWriter

    settings = get_settings()
    setup_logging(settings.log_dir, settings.log_level)

    manager = ProviderManager(settings=settings)

    # ── Resolve provider ──────────────────────────────────────────────────────
    try:
        provider = manager.get_provider(provider_slug)
    except ValueError as exc:
        console.print(f"[red]✗[/] {exc}")
        available = manager.available_slugs()
        console.print(f"  Registered providers: {', '.join(available) or '(none)'}")
        raise typer.Exit(code=1)

    # ── Validate live-run requirements ────────────────────────────────────────
    if not dry_run and store_id is None:
        console.print(
            "[red]✗[/] Live mode requires [bold]--store-id[/]. "
            "Use [bold]--dry-run[/] to test without writing."
        )
        raise typer.Exit(code=1)

    # ── Pick normalizer (chain-specific or generic) ───────────────────────────
    normalizer = _get_normalizer(provider_slug)
    if normalizer is None:
        console.print(f"[red]✗[/] No normalizer registered for provider {provider_slug!r}.")
        raise typer.Exit(code=1)

    # ── Pick fetcher (chain-specific) ─────────────────────────────────────────
    fetcher = _get_fetcher(provider_slug, settings)

    mode = "[yellow]DRY RUN[/]" if dry_run else "[green]LIVE[/]"
    console.print(
        f"[bold cyan]CartPilot[/] — scraping [cyan]{provider_slug}[/] ({mode})"
    )
    if limit:
        console.print(f"  [dim]limit={limit} products[/]")

    # ── Run pipeline ──────────────────────────────────────────────────────────
    start = time.monotonic()

    with get_session() as session:
        writer = NoOpWriter() if dry_run else ProductWriter(session=session)
        runner = ScrapeRunner(
            session=session,
            provider=provider,
            normalizer=normalizer,
            writer=writer,
            fetcher=fetcher,
            dry_run=dry_run,
            settings=settings,
        )
        result = runner.run(store_id=store_id)

    elapsed = time.monotonic() - start

    # ── Report ────────────────────────────────────────────────────────────────
    status_color = "green" if result.status == "completed" else "red"
    console.print(f"\n  Status:     [{status_color}]{result.status}[/]")
    console.print(f"  Fetched:    {result.total_fetched} pages")
    console.print(f"  Parsed:     {result.total_parsed} products")
    console.print(f"  Normalized: {result.total_normalized} products")
    console.print(f"  Matched:    {result.total_matched} products (to ProductMaster)")
    if not dry_run:
        console.print(f"  Written:    {result.total_written} Price rows")
    console.print(f"  Errors:     {result.error_count}")
    console.print(f"  Duration:   {elapsed:.1f}s")

    if result.errors:
        console.print("\n[yellow]Errors:[/]")
        for err in result.errors[:10]:
            console.print(f"  [{err.stage}] {err.error_type}: {err.message[:120]}")
        if result.error_count > 10:
            console.print(f"  ... and {result.error_count - 10} more (check scraper.log)")

    if result.status != "completed":
        raise typer.Exit(code=1)


def _get_normalizer(slug: str):
    """Return the chain-specific normalizer for the given slug."""
    if slug == "lidl":
        from app.scrapers.providers.greece.lidl.normalizer import LidlNormalizer
        return LidlNormalizer()
    if slug == "ab":
        from app.scrapers.providers.greece.ab.normalizer import ABNormalizer
        return ABNormalizer()
    return None


def _get_fetcher(slug: str, settings=None):
    """Return the chain-specific fetcher for the given slug, or None for default."""
    if slug == "lidl":
        from app.scrapers.providers.greece.lidl.fetcher import LidlFetcher
        return LidlFetcher(settings=settings)
    if slug == "ab":
        from app.scrapers.providers.greece.ab.fetcher import ABFetcher
        return ABFetcher(settings=settings)
    return None


@scrape_app.command("status")
def scrape_status() -> None:
    """Show the status of recent scrape jobs from the database."""
    from app.db.session import get_session
    from app.db.models.scrape_job import ScrapeJob

    table = Table(
        title="Recent Scrape Jobs",
        show_header=True,
        header_style="bold cyan",
    )
    table.add_column("ID")
    table.add_column("Provider")
    table.add_column("Status")
    table.add_column("Started")
    table.add_column("Found")
    table.add_column("Updated")
    table.add_column("Errors")

    with get_session() as session:
        jobs = (
            session.query(ScrapeJob)
            .order_by(ScrapeJob.started_at.desc())
            .limit(20)
            .all()
        )

        if not jobs:
            console.print("[yellow]No scrape jobs found.[/]")
            return

        for job in jobs:
            started = job.started_at.strftime("%Y-%m-%d %H:%M") if job.started_at else "—"
            status_color = {
                "completed": "green",
                "running": "cyan",
                "failed": "red",
                "cancelled": "yellow",
            }.get(job.status, "white")

            table.add_row(
                str(job.id),
                job.provider or "—",
                f"[{status_color}]{job.status}[/]",
                started,
                str(job.products_found or 0),
                str(job.products_updated or 0),
                str(job.errors_count or 0),
            )

    console.print(table)


if __name__ == "__main__":
    app()
