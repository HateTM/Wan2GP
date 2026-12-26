"""Starter workflow templates on Studio native IR (v1), adapted to the installed WanGP models and processors."""
from __future__ import annotations

import copy
from typing import Any

from .adapt import Adapter
from .pipelines import pipeline_templates
from .starters import starter_templates

CATEGORY_LABELS = {"basics": "Basics", "pipelines": "Pipelines"}


def build_templates(
    models: list[dict[str, Any]] | None = None,
    model_defs: dict[str, dict[str, Any]] | None = None,
    processes: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Every template with its models and processors resolved against this installation.

    ``ready`` is False when a role found no installed model or a stage found no enabled processor; ``missing``
    says what, ``notes`` lists the inputs that were left out for lack of a model port. Without ``models`` every
    generation node keeps its default model and nothing is ready: the structural shape of the templates only.
    """
    adapter = Adapter(models=models or [], model_defs=model_defs or {}, processes=processes or [])
    templates = []
    for template in copy.deepcopy(starter_templates() + pipeline_templates()):
        adapter.bound = {}
        adapter.missing = []
        adapter.notes = []
        template = adapter.finish(template)
        template.update({
            "category_label": CATEGORY_LABELS.get(template["category"], template["category"].title()),
            "models": dict(adapter.bound),
            "ready": not adapter.missing,
            "missing": list(adapter.missing),
            "notes": list(adapter.notes),
            "steps": [node["title"] for node in template["graph"]["nodes"]],
        })
        templates.append(template)
    return templates


__all__ = ["build_templates", "CATEGORY_LABELS"]
