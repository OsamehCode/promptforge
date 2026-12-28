"""Core data model, loading, rendering, search, linting, and export logic.

Everything here uses only the Python standard library. Prompt templates are
stored as one JSON file per template under ``prompts/<category>/<slug>.json``
in the repository root.
"""

from __future__ import annotations

import json
import os
import re
import string
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional, Sequence

CATEGORIES: tuple[str, ...] = (
    "coding",
    "debugging",
    "data-analysis",
    "ml-cv",
    "writing",
    "business",
    "research",
)
LANGUAGES: tuple[str, ...] = ("en", "fa")

_REQUIRED_FIELDS = (
    "id",
    "title",
    "category",
    "language",
    "description",
    "template",
    "variables",
    "tags",
    "example",
)
_ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


@dataclass(frozen=True)
class Variable:
    """A single declared template variable."""

    name: str
    description: str
    required: bool = True
    default: Optional[str] = None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Variable":
        """Build a :class:`Variable` from its JSON mapping."""
        return cls(
            name=str(data["name"]),
            description=str(data.get("description", "")),
            required=bool(data.get("required", True)),
            default=None if data.get("default") is None else str(data["default"]),
        )

    def to_dict(self) -> dict[str, Any]:
        """Return the JSON-serialisable form of this variable."""
        return {
            "name": self.name,
            "description": self.description,
            "required": self.required,
            "default": self.default,
        }


@dataclass(frozen=True)
class PromptTemplate:
    """One structured, renderable prompt template."""

    id: str
    title: str
    category: str
    language: str
    description: str
    template: str
    variables: tuple[Variable, ...] = ()
    tags: tuple[str, ...] = ()
    example: Mapping[str, str] = field(default_factory=dict)
    source_path: Optional[Path] = None

    @classmethod
    def from_dict(
        cls, data: Mapping[str, Any], source_path: Optional[Path] = None
    ) -> "PromptTemplate":
        """Validate a raw mapping and build a :class:`PromptTemplate`.

        Raises:
            ValueError: if a required field is missing or malformed.
        """
        missing = [name for name in _REQUIRED_FIELDS if name not in data]
        if missing:
            where = f" in {source_path}" if source_path else ""
            raise ValueError(f"missing field(s) {missing}{where}")
        template_id = str(data["id"])
        if not _ID_RE.match(template_id):
            raise ValueError(f"invalid template id: {template_id!r}")
        if data["category"] not in CATEGORIES:
            raise ValueError(
                f"{template_id}: unknown category {data['category']!r}; "
                f"expected one of {CATEGORIES}"
            )
        if data["language"] not in LANGUAGES:
            raise ValueError(
                f"{template_id}: unknown language {data['language']!r}; "
                f"expected one of {LANGUAGES}"
            )
        if not str(data["template"]).strip():
            raise ValueError(f"{template_id}: template text is empty")
        variables = tuple(Variable.from_dict(v) for v in data["variables"])
        names = [v.name for v in variables]
        if len(names) != len(set(names)):
            raise ValueError(f"{template_id}: duplicate variable names {names}")
        return cls(
            id=template_id,
            title=str(data["title"]),
            category=str(data["category"]),
            language=str(data["language"]),
            description=str(data["description"]),
            template=str(data["template"]),
            variables=variables,
            tags=tuple(str(t) for t in data["tags"]),
            example={str(k): str(v) for k, v in dict(data["example"]).items()},
            source_path=source_path,
        )

    @property
    def placeholders(self) -> tuple[str, ...]:
        """Variable names referenced by ``{placeholders}`` in the template."""
        return placeholders_in(self.template)

    def to_dict(self) -> dict[str, Any]:
        """Return the JSON-serialisable form of this template."""
        return {
            "id": self.id,
            "title": self.title,
            "category": self.category,
            "language": self.language,
            "description": self.description,
            "template": self.template,
            "variables": [v.to_dict() for v in self.variables],
            "tags": list(self.tags),
            "example": dict(self.example),
        }


@dataclass(frozen=True)
class LintIssue:
    """A single prompt-lint finding."""

    code: str
    message: str
    severity: str = "warning"
    template_id: str = ""


def placeholders_in(template: str) -> tuple[str, ...]:
    """Return unique ``{name}`` placeholders in order of first appearance."""
    seen: list[str] = []
    for _literal, field_name, _spec, _conversion in string.Formatter().parse(template):
        if field_name is None:
            continue
        root = field_name.split(".")[0].split("[")[0]
        if root and root not in seen:
            seen.append(root)
    return tuple(seen)


def default_prompts_dir() -> Path:
    """Locate the bundled ``prompts/`` directory.

    Search order: ``$PROMPTFORGE_PROMPTS``, ``./prompts`` (current working
    directory), then ``prompts/`` relative to the repository root inferred
    from this file's location (``src/promptforge/core.py`` -> repo root).
    """
    env = os.environ.get("PROMPTFORGE_PROMPTS")
    if env:
        return Path(env)
    cwd_candidate = Path.cwd() / "prompts"
    if cwd_candidate.is_dir():
        return cwd_candidate
    repo_root = Path(__file__).resolve().parents[2]
    return repo_root / "prompts"


def load_templates(prompts_dir: Optional[Path | str] = None) -> list[PromptTemplate]:
    """Load and validate every ``*.json`` template under ``prompts_dir``.

    Templates are returned sorted by ``(category, id)``.

    Raises:
        FileNotFoundError: if the prompts directory does not exist.
        ValueError: on malformed JSON, schema violations, or duplicate ids.
    """
    root = Path(prompts_dir) if prompts_dir is not None else default_prompts_dir()
    if not root.is_dir():
        raise FileNotFoundError(
            f"prompts directory not found: {root} "
            "(set PROMPTFORGE_PROMPTS or run from the repository root)"
        )
    templates: list[PromptTemplate] = []
    seen_ids: dict[str, Path] = {}
    for path in sorted(root.rglob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid JSON in {path}: {exc}") from exc
        template = PromptTemplate.from_dict(data, source_path=path)
        if template.id in seen_ids:
            raise ValueError(
                f"duplicate template id {template.id!r}: "
                f"{seen_ids[template.id]} and {path}"
            )
        seen_ids[template.id] = path
        templates.append(template)
    templates.sort(key=lambda t: (t.category, t.id))
    return templates


def find_template(
    templates: Sequence[PromptTemplate], template_id: str
) -> PromptTemplate:
    """Return the template with ``template_id`` or raise ``KeyError``."""
    for template in templates:
        if template.id == template_id:
            return template
    raise KeyError(f"no template with id {template_id!r}")


def filter_templates(
    templates: Iterable[PromptTemplate],
    category: Optional[str] = None,
    language: Optional[str] = None,
    tag: Optional[str] = None,
) -> list[PromptTemplate]:
    """Filter templates by category, language, and/or tag (case-insensitive)."""
    result = []
    for template in templates:
        if category and template.category != category.lower():
            continue
        if language and template.language != language.lower():
            continue
        if tag and tag.lower() not in {t.lower() for t in template.tags}:
            continue
        result.append(template)
    return result


def search_templates(
    templates: Iterable[PromptTemplate], query: str
) -> list[PromptTemplate]:
    """Keyword search over title, description, tags, and template text.

    Every whitespace-separated term in ``query`` must appear (case-insensitive
    substring match) somewhere in the searchable text.
    """
    terms = [term.lower() for term in query.split() if term.strip()]
    if not terms:
        return list(templates)
    hits = []
    for template in templates:
        haystack = " ".join(
            [template.title, template.description, template.template, *template.tags]
        ).lower()
        if all(term in haystack for term in terms):
            hits.append(template)
    return hits


def render_template(
    template: PromptTemplate,
    values: Optional[Mapping[str, str]] = None,
    *,
    strict_unknown: bool = True,
) -> str:
    """Substitute ``values`` into ``template``, applying declared defaults.

    Raises:
        ValueError: if a required variable is missing, or (when
            ``strict_unknown``) a supplied value is not a declared variable.
    """
    values = dict(values or {})
    declared = {v.name: v for v in template.variables}
    unknown = sorted(set(values) - set(declared))
    if unknown and strict_unknown:
        raise ValueError(
            f"unknown variable(s) for {template.id}: {', '.join(unknown)} "
            f"(declared: {', '.join(sorted(declared)) or 'none'})"
        )
    resolved: dict[str, str] = {}
    missing: list[str] = []
    for variable in template.variables:
        if variable.name in values:
            resolved[variable.name] = str(values[variable.name])
        elif variable.default is not None:
            resolved[variable.name] = variable.default
        elif variable.required:
            missing.append(variable.name)
        else:
            resolved[variable.name] = ""
    if missing:
        raise ValueError(
            f"missing required variable(s) for {template.id}: {', '.join(missing)}"
        )
    # Any placeholder not declared is a data bug; surface it clearly.
    undeclared = [name for name in template.placeholders if name not in resolved]
    if undeclared:
        raise ValueError(
            f"template {template.id} uses undeclared variable(s): "
            f"{', '.join(undeclared)}"
        )
    return template.template.format(**resolved)


# --- Linting -----------------------------------------------------------------

_ROLE_CUES = (
    "you are", "act as", "your role", "persona", "expert", "specialist",
    "تو یک", "شما یک", "به‌عنوان", "به عنوان", "نقش تو", "متخصص",
)
_CONSTRAINT_CUES = (
    "must", "do not", "don't", "only", "avoid", "limit", "never",
    "constraint", "at most", "no more than",
    "نباید", "فقط", "محدود", "حتماً", "پرهیز", "حداکثر",
)
_FORMAT_CUES = (
    "format", "output", "return", "table", "list", "json", "markdown",
    "structure", "sections", "bullet",
    "قالب", "خروجی", "جدول", "فهرست", "ساختار", "بخش",
)
_MIN_TEMPLATE_CHARS = 80


def lint_template(template: PromptTemplate) -> list[LintIssue]:
    """Run prompt-quality lint rules against one template.

    Rules: ``missing-role``, ``no-constraints``, ``no-output-format``,
    ``undeclared-variable``, ``unused-variable``, ``too-short``.
    """
    issues: list[LintIssue] = []
    text = template.template.lower()

    def add(code: str, message: str, severity: str = "warning") -> None:
        issues.append(
            LintIssue(code=code, message=message, severity=severity,
                      template_id=template.id)
        )

    if not any(cue in text for cue in _ROLE_CUES):
        add("missing-role",
            "no role/persona cue found (e.g. 'You are ...' / «تو یک ... هستی»)")
    if not any(cue in text for cue in _CONSTRAINT_CUES):
        add("no-constraints",
            "no constraints found (e.g. must / do not / only / «نباید» / «فقط»)")
    if not any(cue in text for cue in _FORMAT_CUES):
        add("no-output-format",
            "no output-format specification found (e.g. table, JSON, sections)")
    declared = {v.name for v in template.variables}
    used = set(template.placeholders)
    for name in sorted(used - declared):
        add("undeclared-variable",
            f"{{{name}}} is used in the template but not declared",
            severity="error")
    for name in sorted(declared - used):
        add("unused-variable",
            f"variable {name!r} is declared but never used in the template")
    if len(template.template.strip()) < _MIN_TEMPLATE_CHARS:
        add("too-short",
            f"template is only {len(template.template.strip())} characters "
            f"(< {_MIN_TEMPLATE_CHARS}); add context, constraints, and format")
    return issues


def lint_templates(
    templates: Iterable[PromptTemplate],
) -> dict[str, list[LintIssue]]:
    """Lint many templates; returns ``{template_id: [issues]}`` for hits only."""
    return {
        template.id: issues
        for template in templates
        if (issues := lint_template(template))
    }


def template_stats(templates: Sequence[PromptTemplate]) -> dict[str, Any]:
    """Return counts by category, language, and tag plus a total."""
    return {
        "total": len(templates),
        "by_category": dict(sorted(Counter(t.category for t in templates).items())),
        "by_language": dict(sorted(Counter(t.language for t in templates).items())),
        "by_tag": dict(
            sorted(Counter(tag for t in templates for tag in t.tags).items())
        ),
    }


def export_markdown(templates: Sequence[PromptTemplate]) -> str:
    """Generate a Markdown catalog of all templates, grouped by category."""
    stats = template_stats(templates)
    lines: list[str] = [
        "# PromptForge Catalog",
        "",
        f"{stats['total']} templates "
        f"({stats['by_language'].get('en', 0)} English, "
        f"{stats['by_language'].get('fa', 0)} Persian).",
        "",
    ]
    for category in CATEGORIES:
        group = [t for t in templates if t.category == category]
        if not group:
            continue
        lines += [f"## {category} ({len(group)})", ""]
        for template in group:
            lines += [
                f"### `{template.id}` — {template.title} ({template.language})",
                "",
                template.description,
                "",
                f"- **Tags:** {', '.join(template.tags) or '—'}",
                "- **Variables:** "
                + (
                    ", ".join(
                        f"`{v.name}`" + ("" if v.required else " (optional)")
                        for v in template.variables
                    )
                    or "—"
                ),
                "",
                "```text",
                template.template,
                "```",
                "",
            ]
    return "\n".join(lines).rstrip() + "\n"
