"""Tests for PromptForge: bundled data, rendering, search, lint, and CLI."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from promptforge.cli import main
from promptforge.core import (
    CATEGORIES,
    PromptTemplate,
    export_markdown,
    filter_templates,
    find_template,
    lint_template,
    load_templates,
    placeholders_in,
    render_template,
    search_templates,
    template_stats,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
PROMPTS_DIR = REPO_ROOT / "prompts"


@pytest.fixture(scope="module")
def templates() -> list[PromptTemplate]:
    return load_templates(PROMPTS_DIR)


def make_template(**overrides) -> PromptTemplate:
    data = {
        "id": "sample-template",
        "title": "Sample",
        "category": "coding",
        "language": "en",
        "description": "A sample template for tests.",
        "template": (
            "You are an expert. Write {thing} in {style} style. "
            "You must not add anything else. Output format: a short list."
        ),
        "variables": [
            {"name": "thing", "description": "What to write",
             "required": True, "default": None},
            {"name": "style", "description": "Writing style",
             "required": False, "default": "plain"},
        ],
        "tags": ["sample"],
        "example": {"thing": "a haiku"},
    }
    data.update(overrides)
    return PromptTemplate.from_dict(data)


# --- Bundled template data ---------------------------------------------------


def test_at_least_forty_templates(templates):
    assert len(templates) >= 40


def test_every_category_covered(templates):
    stats = template_stats(templates)
    assert set(stats["by_category"]) == set(CATEGORIES)
    assert all(count >= 5 for count in stats["by_category"].values())


def test_at_least_ten_persian_templates(templates):
    persian = [t for t in templates if t.language == "fa"]
    assert len(persian) >= 10
    # Majority English, per the bilingual design.
    assert len(persian) < len(templates) / 2


def test_unique_ids(templates):
    ids = [t.id for t in templates]
    assert len(ids) == len(set(ids))


def test_all_templates_schema_and_variable_match(templates):
    for template in templates:
        assert template.title.strip()
        assert template.description.strip()
        assert template.tags, template.id
        declared = {v.name for v in template.variables}
        assert set(template.placeholders) == declared, template.id
        for variable in template.variables:
            assert variable.description.strip(), (template.id, variable.name)
            if not variable.required:
                assert variable.default is not None, (template.id, variable.name)


def test_template_files_live_in_category_dirs(templates):
    for template in templates:
        assert template.source_path is not None
        assert template.source_path.parent.name == template.category
        assert template.source_path.stem == template.id


def test_example_values_render_every_template(templates):
    for template in templates:
        rendered = render_template(template, template.example)
        for name in template.placeholders:
            assert "{" + name + "}" not in rendered, template.id
        for value in template.example.values():
            assert value.splitlines()[0] in rendered, template.id


def test_all_bundled_templates_pass_lint(templates):
    for template in templates:
        assert lint_template(template) == [], template.id


def test_invalid_template_rejected():
    with pytest.raises(ValueError, match="unknown category"):
        make_template(category="cooking")
    with pytest.raises(ValueError, match="missing field"):
        PromptTemplate.from_dict({"id": "x"})


def test_duplicate_ids_rejected(tmp_path):
    payload = make_template().to_dict()
    for name in ("a.json", "b.json"):
        (tmp_path / name).write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate template id"):
        load_templates(tmp_path)


# --- Rendering ----------------------------------------------------------------


def test_render_substitution_and_default():
    rendered = render_template(make_template(), {"thing": "a haiku"})
    assert "Write a haiku in plain style." in rendered


def test_render_explicit_value_beats_default():
    rendered = render_template(
        make_template(), {"thing": "a sonnet", "style": "formal"}
    )
    assert "in formal style" in rendered


def test_render_missing_required_variable_errors():
    with pytest.raises(ValueError, match="missing required variable.*thing"):
        render_template(make_template(), {})


def test_render_unknown_variable_errors():
    with pytest.raises(ValueError, match="unknown variable.*bogus"):
        render_template(make_template(), {"thing": "x", "bogus": "y"})


def test_placeholders_in_order():
    assert placeholders_in("{b} then {a} then {b}") == ("b", "a")


def test_persian_template_renders_correctly(templates):
    template = find_template(templates, "fa-code-explainer")
    rendered = render_template(
        template, {"language": "Python", "code": "print('سلام')"}
    )
    assert "تو یک مدرس" in rendered
    assert "print('سلام')" in rendered
    assert "\u200c" in rendered  # ZWNJ preserved
    assert "{language}" not in rendered and "{code}" not in rendered


# --- Search / filter / stats / export -----------------------------------------


def test_search_hits_and_misses(templates):
    hits = search_templates(templates, "code review")
    assert any(t.id == "code-review-checklist" for t in hits)
    assert search_templates(templates, "zzz-no-such-keyword") == []


def test_search_matches_tags(templates):
    hits = search_templates(templates, "sql")
    assert any(t.id == "sql-query-builder" for t in hits)


def test_filter_by_category_language_tag(templates):
    coding_fa = filter_templates(templates, category="coding", language="fa")
    assert coding_fa and all(
        t.category == "coding" and t.language == "fa" for t in coding_fa
    )
    tagged = filter_templates(templates, tag="SQL")
    assert any(t.id == "sql-query-builder" for t in tagged)


def test_stats_counts_add_up(templates):
    stats = template_stats(templates)
    assert stats["total"] == len(templates)
    assert sum(stats["by_category"].values()) == stats["total"]
    assert sum(stats["by_language"].values()) == stats["total"]


def test_export_markdown_catalog(templates):
    catalog = export_markdown(templates)
    assert catalog.startswith("# PromptForge Catalog")
    for category in CATEGORIES:
        assert f"## {category}" in catalog
    assert "`code-review-checklist`" in catalog
    assert "`fa-code-explainer`" in catalog


def test_find_template_missing_raises(templates):
    with pytest.raises(KeyError):
        find_template(templates, "no-such-id")


# --- Lint rules ----------------------------------------------------------------


def test_lint_clean_template_passes():
    assert lint_template(make_template()) == []


def test_lint_flags_missing_role_constraints_format_and_short():
    bad = make_template(
        template="Write about {thing}.",
        variables=[{"name": "thing", "description": "Topic",
                    "required": True, "default": None}],
    )
    codes = {issue.code for issue in lint_template(bad)}
    assert {"missing-role", "no-constraints", "no-output-format",
            "too-short"} <= codes


def test_lint_flags_undeclared_and_unused_variables():
    bad = make_template(
        template=(
            "You are an expert. Write {thing} and {mystery}. You must keep it "
            "short and only use plain words. Output format: a list."
        ),
        variables=[
            {"name": "thing", "description": "Topic",
             "required": True, "default": None},
            {"name": "unused_var", "description": "Never used",
             "required": False, "default": "x"},
        ],
    )
    issues = {issue.code: issue for issue in lint_template(bad)}
    assert issues["undeclared-variable"].severity == "error"
    assert "unused-variable" in issues


def test_lint_persian_cues_recognised(templates):
    for template in templates:
        if template.language == "fa":
            assert lint_template(template) == [], template.id


# --- CLI smoke -------------------------------------------------------------------


def run_cli(capsys, *argv: str) -> tuple[int, str, str]:
    code = main(["--prompts-dir", str(PROMPTS_DIR), *argv])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_cli_list_filter(capsys):
    code, out, _ = run_cli(capsys, "list", "--language", "fa")
    assert code == 0
    assert "fa-code-explainer" in out
    assert "code-review-checklist" not in out


def test_cli_search_and_show(capsys):
    code, out, _ = run_cli(capsys, "search", "stack trace")
    assert code == 0 and "stack-trace-triage" in out
    code, out, _ = run_cli(capsys, "show", "sql-query-builder")
    assert code == 0 and "Variables:" in out and "schema" in out


def test_cli_render_and_missing_var(capsys):
    code, out, _ = run_cli(
        capsys, "render", "code-review-checklist",
        "--var", "language=Python", "--var", "purpose=demo",
        "--var", "code=print(1)",
    )
    assert code == 0 and "print(1)" in out
    code, _out, err = run_cli(capsys, "render", "code-review-checklist")
    assert code == 2 and "missing required" in err


def test_cli_render_unknown_var_and_allow_unknown(capsys):
    code, _out, err = run_cli(
        capsys, "render", "fa-research-summary",
        "--var", "paper=abstract", "--var", "bogus=1",
    )
    assert code == 2 and "unknown variable" in err
    code, out, err = run_cli(
        capsys, "render", "fa-research-summary",
        "--var", "paper=abstract", "--var", "bogus=1", "--allow-unknown",
    )
    assert code == 0 and "abstract" in out and "warning" in err


def test_cli_lint_stats_export(capsys, tmp_path):
    code, out, _ = run_cli(capsys, "lint")
    assert code == 0 and "passed all lint rules" in out
    code, out, _ = run_cli(capsys, "stats")
    assert code == 0 and "Total:" in out and "fa:" in out
    target = tmp_path / "CATALOG.md"
    code, out, _ = run_cli(capsys, "export", "--output", str(target))
    assert code == 0 and target.read_text(encoding="utf-8").startswith(
        "# PromptForge Catalog"
    )


def test_cli_unknown_id(capsys):
    code, _out, err = run_cli(capsys, "show", "nope")
    assert code == 2 and "no template" in err
