#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "jinja2>=3.1.6,<4",
#     "jsonschema>=4.25,<5",
#     "pydantic>=2.10,<3",
#     "pyyaml>=6.0.2,<7",
#     "typer>=0.15,<1",
#     "typing-extensions>=4.12,<5",
# ]
# ///

# ─── How to run ───
# 1. Install uv (if not installed):
#      curl -LsSf https://astral.sh/uv/install.sh | sh
# 2. Run directly (no venv, no pip install needed):
#      uv run render_document.py TEMPLATE.md.j2 DATA.yaml OUTPUT.pdf
# 3. Or make executable and run:
#      chmod +x render_document.py
#      ./render_document.py TEMPLATE.md.j2 DATA.yaml OUTPUT.pdf
# ──────────────────

"""Render strict Jinja Markdown templates as draft Markdown and PDF."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
from document_preflight import MissingDocumentDataError, missing_data_yaml
from document_renderer import RenderRequest, render_document
from selection_inputs import SelectionProjectError
from workspace_bootstrap import ensure_workspace


def main(
    template: Path,
    data: Path,
    output: Path,
    profile: Annotated[
        str | None,
        typer.Option("--profile"),
    ] = None,
    markdown_output: Annotated[
        Path | None,
        typer.Option("--markdown-output"),
    ] = None,
    replace: Annotated[
        bool,
        typer.Option("--replace"),
    ] = False,
    keep_sidecars: Annotated[
        bool,
        typer.Option("--keep-sidecars"),
    ] = False,
) -> None:
    """Render TEMPLATE with DATA into OUTPUT and a sibling Markdown file."""
    try:
        request = RenderRequest(
            template=template,
            data=data,
            pdf=output,
            workspace=ensure_workspace(profile),
            markdown_output=markdown_output,
            replace=replace,
            keep_sidecars=keep_sidecars,
        )
        selection = render_document(request)
    except MissingDocumentDataError as error:
        typer.echo(missing_data_yaml(error), err=True)
        raise typer.Exit(code=2) from None
    except SelectionProjectError as error:
        raise typer.BadParameter(str(error)) from None
    typer.echo(f"Markdown: {request.markdown}")
    if selection is not None:
        typer.echo(f"Selection: {selection}")
    if request.preserve_sidecars:
        typer.echo(f"Provenance: {request.provenance}")
    typer.echo(f"PDF: {request.pdf}")


if __name__ == "__main__":
    _ = typer.run(main)
