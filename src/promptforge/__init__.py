"""PromptForge: a bilingual (English/Persian) prompt engineering library and toolkit."""

from .core import (
    LintIssue,
    PromptTemplate,
    Variable,
    export_markdown,
    find_template,
    lint_template,
    load_templates,
    render_template,
    search_templates,
    template_stats,
)

__version__ = "0.1.0"

__all__ = [
    "LintIssue",
    "PromptTemplate",
    "Variable",
    "__version__",
    "export_markdown",
    "find_template",
    "lint_template",
    "load_templates",
    "render_template",
    "search_templates",
    "template_stats",
]
