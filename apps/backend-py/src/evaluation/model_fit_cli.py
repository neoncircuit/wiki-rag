"""Click command for optional llmfit hardware-suitability checks."""

from __future__ import annotations

import json

import click

from src.evaluation.model_fit import DEFAULT_MAX_CONTEXT, ModelFitError, assess_models


@click.command("model-fit")
@click.argument("models", nargs=-1, required=True)
@click.option(
    "--max-context",
    type=int,
    default=DEFAULT_MAX_CONTEXT,
    show_default=True,
    help="Context cap passed to llmfit memory estimation.",
)
def model_fit(models: tuple[str, ...], max_context: int) -> None:
    """Check whether candidate models fit this machine's hardware.

    This command reports llmfit suitability only. It does not score RAG
    answers. Use eval or analyze-quality for wiki answer quality.
    """
    try:
        rows = assess_models(models, max_context=max_context)
    except ModelFitError as exc:
        raise click.ClickException(str(exc)) from exc

    click.echo("Hardware suitability from llmfit. This is not a RAG quality score.\n")
    for row in rows:
        click.echo(f"{row['requested']} -> {row['catalog_name']}")
        click.echo(f"  fit: {row['fit_level']}  run_mode: {row['run_mode']}")
        click.echo(
            f"  memory: {row['memory_required_gb']} / {row['memory_available_gb']} GB ({row['utilization_pct']}%)"
        )
        click.echo(f"  context: native {row['context_length']}, estimated at {row['effective_context_length']}")
        click.echo(f"  estimated tok/s: {row['estimated_tps']}")
        click.echo()
    click.echo(json.dumps(rows, indent=2))


def register_model_fit_command(cli: click.Group) -> None:
    """Register the model-fit command on the root Click group.

    Args:
        cli: Root CLI group from ``main.py``.
    """
    cli.add_command(model_fit)
