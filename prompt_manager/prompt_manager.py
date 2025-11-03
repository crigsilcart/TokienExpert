from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from jinja2 import Environment, FileSystemLoader, TemplateNotFound, StrictUndefined, select_autoescape


class PromptManager:
    """
    Load and render Jinja2 templates stored under the `prompts` folder.

    Default templates directory: `<repo_root>/prompt_manager/prompts` (resolved relative to this file).
    """

    def __init__(
        self,
        templates_dir: Optional[str | Path] = None,
        *,
        auto_reload: bool = True,
        undefined_strict: bool = True,
        enable_autoescape_for: Sequence[str] | None = None,
    ) -> None:
        base_dir = Path(__file__).resolve().parent
        default_templates_dir = base_dir / "prompts"
        self.templates_path: Path = Path(templates_dir).resolve() if templates_dir else default_templates_dir

        # Ensure the directory exists (don't create by default; just validate)
        if not self.templates_path.exists():
            # Allow lazy creation by users; we only raise when attempting to render or list
            pass

        # Configure autoescape only for certain suffixes if provided; off by default for text prompts
        autoescape = select_autoescape(
            enabled_extensions=tuple(enable_autoescape_for or ()),
            default_for_string=False,
            default=False,
        )

        undefined = StrictUndefined if undefined_strict else None  # type: ignore[assignment]

        self.env = Environment(
            loader=FileSystemLoader(str(self.templates_path)),
            autoescape=autoescape,
            enable_async=False,
            auto_reload=auto_reload,
            trim_blocks=True,
            lstrip_blocks=True,
            undefined=undefined,  # raises when a variable is missing if strict
        )

    # -------------------- Public API --------------------
    def set_templates_dir(self, new_dir: str | Path) -> None:
        self.templates_path = Path(new_dir).resolve()
        self.env.loader = FileSystemLoader(str(self.templates_path))

    def add_filter(self, name: str, func: Callable[..., Any]) -> None:
        self.env.filters[name] = func

    def add_global(self, name: str, value: Any) -> None:
        self.env.globals[name] = value

    def template_exists(self, template_name: str) -> bool:
        try:
            self.env.get_template(template_name)
            return True
        except TemplateNotFound:
            return False

    def get_template(self, template_name: str):
        try:
            return self.env.get_template(template_name)
        except TemplateNotFound as err:
            hint = f"Template '{template_name}' not found under '{self.templates_path}'."
            raise FileNotFoundError(hint) from err

    def render(
        self,
        template_name: str,
        context: Optional[Mapping[str, Any]] = None,
        *,
        filters: Optional[Mapping[str, Callable[..., Any]]] = None,
    ) -> str:
        """
        Render a template by name with the given context.

        - template_name: file path relative to the templates directory, e.g. "qa/system_prompt.j2"
        - context: dict of variables for the template
        - filters: optional temporary filters to apply only for this render
        """
        if not self.templates_path.exists():
            raise FileNotFoundError(
                f"Templates directory does not exist: {self.templates_path}. "
                f"Create it and add your Jinja2 templates."
            )

        # Optionally inject per-call filters
        temp_filters: Dict[str, Callable[..., Any]] = {}
        if filters:
            for key, fn in filters.items():
                # Save and override
                if key in self.env.filters:
                    temp_filters[key] = self.env.filters[key]
                self.env.filters[key] = fn

        try:
            template = self.get_template(template_name)
            return template.render(**(context or {}))
        finally:
            # Restore any temporarily overridden filters
            if filters:
                for key in filters.keys():
                    if key in temp_filters:
                        self.env.filters[key] = temp_filters[key]
                    else:
                        # Remove filters that were added only for this render
                        self.env.filters.pop(key, None)

    def list_templates(
        self,
        *,
        include_extensions: Iterable[str] = (".j2", ".jinja2", ".txt", ".md"),
    ) -> List[str]:
        """
        Return template paths (relative to the templates root) filtered by extensions.
        """
        if not self.templates_path.exists():
            return []

        include_exts = tuple(include_extensions)
        root_len = len(str(self.templates_path)) + 1
        results: List[str] = []
        for path in self.templates_path.rglob("*"):
            if path.is_file() and path.suffix in include_exts:
                results.append(str(path)[root_len:])
        results.sort()
        return results


__all__ = ["PromptManager"]


