"""Command-line interface for PromptForge (standard library only).

Usage examples::

    promptforge list --category coding --language en
    promptforge search "code review"
    promptforge show code-review-checklist
    promptforge render code-review-checklist --var language=Python --var code="..."
    promptforge lint
    promptforge stats
    promptforge export --output CATALOG.md
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional, Sequence

from . import __version__
from .core import (
    CATEGORIES,
    LANGUAGES,
    PromptTemplate,
    export_markdown,
    filter_templates,
    find_template,
    lint_templates,
    load_templates,
    render_template,
    search_templates,
    template_stats,
)


def _parse_vars(pairs: Sequence[str]) -> dict[str, str]:
    """Parse ``key=value`` pairs; raise ``ValueError`` on malformed input."""
    values: dict[str, str] = {}
    for pair in pairs:
        if "=" not in pair:
            raise ValueError(f"expected key=value, got {pair!r}")
        key, value = pair.split("=", 1)
        if not key.strip():
            raise ValueError(f"empty variable name in {pair!r}")
        values[key.strip()] = value
    return values


def _print_table(templates: Sequence[PromptTemplate]) -> None:
    """Print templates as an aligned plain-text table."""
    if not templates:
        print("No templates matched.")
        return
    width = max(len(t.id) for t in templates)
    for template in templates:
        print(
            f"{template.id:<{width}}  {template.category:<14} "
            f"{template.language}  {template.title}"
        )
    print(f"\n{len(templates)} template(s).")


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser for the ``promptforge`` CLI."""
    parser = argparse.ArgumentParser(
        prog="promptforge",
        description="Bilingual (English/Persian) prompt library and toolkit.",
    )
    parser.add_argument("--version", action="version",
                        version=f"promptforge {__version__}")
    parser.add_argument(
        "--prompts-dir",
        default=None,
        help="path to the prompts/ directory (default: auto-detect)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="list templates, optionally filtered")
    p_list.add_argument("--category", choices=CATEGORIES, default=None)
    p_list.add_argument("--language", choices=LANGUAGES, default=None)
    p_list.add_argument("--tag", default=None)

    p_search = sub.add_parser("search", help="keyword search over templates")
    p_search.add_argument("query", help="one or more keywords")

    p_show = sub.add_parser("show", help="show one template in detail")
    p_show.add_argument("id")

    p_render = sub.add_parser("render", help="render a template with variables")
    p_render.add_argument("id")
    p_render.add_argument(
        "--var", action="append", default=[], metavar="KEY=VALUE",
        help="variable value (repeatable)",
    )
    p_render.add_argument(
        "--allow-unknown", action="store_true",
        help="warn about unknown variables instead of failing",
    )

    p_lint = sub.add_parser("lint", help="lint templates for prompt quality")
    p_lint.add_argument("id", nargs="?", default=None,
                        help="lint only this template id (default: all)")

    sub.add_parser("stats", help="show counts by category/language/tag")

    p_export = sub.add_parser("export", help="export a Markdown catalog")
    p_export.add_argument("--output", "-o", default=None,
                          help="write to this file instead of stdout")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entry point. Returns a process exit code."""
    args = build_parser().parse_args(argv)
    try:
        templates = load_templates(args.prompts_dir)
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    try:
        if args.command == "list":
            _print_table(
                filter_templates(
                    templates,
                    category=args.category,
                    language=args.language,
                    tag=args.tag,
                )
            )
        elif args.command == "search":
            _print_table(search_templates(templates, args.query))
        elif args.command == "show":
            template = find_template(templates, args.id)
            print(f"{template.title}  [{template.id}]")
            print(f"Category: {template.category}   Language: {template.language}")
            print(f"Tags: {', '.join(template.tags)}")
            print(f"\n{template.description}\n")
            print("Variables:")
            for variable in template.variables:
                req = "required" if variable.required else "optional"
                default = (
                    f", default={variable.default!r}"
                    if variable.default is not None
                    else ""
                )
                print(f"  {variable.name} ({req}{default}) — {variable.description}")
            print("\nTemplate:\n")
            print(template.template)
        elif args.command == "render":
            template = find_template(templates, args.id)
            values = _parse_vars(args.var)
            if args.allow_unknown:
                declared = {v.name for v in template.variables}
                for name in sorted(set(values) - declared):
                    print(f"warning: ignoring unknown variable {name!r}",
                          file=sys.stderr)
                values = {k: v for k, v in values.items() if k in declared}
            print(render_template(template, values))
        elif args.command == "lint":
            selected = (
                [find_template(templates, args.id)] if args.id else templates
            )
            findings = lint_templates(selected)
            if not findings:
                print(f"OK: {len(selected)} template(s) passed all lint rules.")
            else:
                total = 0
                for template_id in sorted(findings):
                    for issue in findings[template_id]:
                        total += 1
                        print(
                            f"{template_id}: [{issue.severity}] "
                            f"{issue.code}: {issue.message}"
                        )
                print(f"\n{total} issue(s) in {len(findings)} template(s).")
                return 1
        elif args.command == "stats":
            stats = template_stats(templates)
            print(f"Total: {stats['total']}")
            print("By category:")
            for name, count in stats["by_category"].items():
                print(f"  {name}: {count}")
            print("By language:")
            for name, count in stats["by_language"].items():
                print(f"  {name}: {count}")
            print(f"Tags: {len(stats['by_tag'])} distinct")
        elif args.command == "export":
            catalog = export_markdown(templates)
            if args.output:
                Path(args.output).write_text(catalog, encoding="utf-8")
                print(f"Wrote {args.output} ({len(templates)} templates).")
            else:
                print(catalog, end="")
    except KeyError as exc:
        print(f"error: {exc.args[0]}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
