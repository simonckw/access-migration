"""Jinja2 template loader factory resolving app templates + shared ui_shell/templates."""

from __future__ import annotations

from pathlib import Path

from fastapi.templating import Jinja2Templates
from jinja2 import ChoiceLoader, FileSystemLoader

from .. import TEMPLATES_DIR as UI_SHELL_TEMPLATES_DIR


def build_app_templates(app_dir: Path) -> Jinja2Templates:
    app_tpl_dir = app_dir / "templates"
    loaders = [
        FileSystemLoader(str(app_tpl_dir)),
        FileSystemLoader(str(UI_SHELL_TEMPLATES_DIR)),
    ]
    templates = Jinja2Templates(directory=str(app_tpl_dir))
    templates.env.loader = ChoiceLoader(loaders)
    return templates
