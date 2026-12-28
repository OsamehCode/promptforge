<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:000000,100:1a1a1a&height=200&section=header&text=PromptForge&fontSize=64&fontColor=ffffff&animation=fadeIn&fontAlignY=38&desc=Bilingual%20prompt%20engineering%20library%20%2B%20toolkit&descAlignY=58&descSize=17" width="100%" alt="PromptForge header"/>

<a href="https://git.io/typing-svg"><img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=600&size=20&pause=900&color=D4D4D4&center=true&vCenter=true&width=640&lines=44+production+prompt+templates;English+%2B+Persian+%28%D9%81%D8%A7%D8%B1%D8%B3%DB%8C%29;Render+%C2%B7+Search+%C2%B7+Lint+%C2%B7+Export;Stdlib-only+Python+CLI" alt="Typing SVG"/></a>

<br/>

![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12-333333?style=for-the-badge&logo=python&logoColor=white&labelColor=000000)
![Templates](https://img.shields.io/badge/Templates-44-333333?style=for-the-badge&labelColor=000000)
![Languages](https://img.shields.io/badge/Languages-EN%20%7C%20FA-333333?style=for-the-badge&labelColor=000000)
![Dependencies](https://img.shields.io/badge/Dependencies-stdlib%20only-333333?style=for-the-badge&labelColor=000000)
![License](https://img.shields.io/badge/License-MIT-333333?style=for-the-badge&labelColor=000000)

**Structured, original prompt templates you can list, search, render with
validated variables, lint for quality, and export as a catalog — in English
and Persian.**

</div>

---

## Why PromptForge?

Most prompt collections are walls of copy-paste text: no variables, no
validation, no way to check quality. PromptForge treats prompts as
**structured data**:

- Every template is a JSON file with declared variables, defaults, tags, and
  example values — rendering fails loudly on missing or unknown variables
  instead of silently sending `{placeholder}` to a model.
- A **prompt linter** checks each template for a role/persona cue,
  constraints, an output-format specification, and variable consistency.
- **Bilingual by design:** 32 English and 12 Persian templates written in
  natural Persian (proper ZWNJ usage), across coding, debugging, data
  analysis, ML/CV, writing, business, and research.
- **Zero dependencies:** the library and CLI use only the Python standard
  library (3.11+).

All 44 templates are original to this repository, written for production use:
each one sets a role, states constraints, and specifies an output format.

## Categories

| Category | Templates | English | Persian | Examples |
|---|---:|---:|---:|---|
| `coding` | 7 | 5 | 2 | code review, refactoring, unit tests, توضیح کد |
| `debugging` | 6 | 5 | 1 | root-cause analysis, stack-trace triage, flaky tests |
| `data-analysis` | 6 | 4 | 2 | EDA plan, SQL builder, data-quality audit, تحلیل اکسل |
| `ml-cv` | 6 | 5 | 1 | experiment plan, CV model selection, error analysis |
| `writing` | 7 | 4 | 3 | docs, README, release notes, ایمیل رسمی |
| `business` | 6 | 4 | 2 | PRD brief, competitor analysis, پیشنهاد همکاری |
| `research` | 6 | 5 | 1 | literature matrix, paper critique, خلاصهٔ مقاله |
| **Total** | **44** | **32** | **12** | |

## Quickstart

```bash
git clone https://github.com/OsamehCode/promptforge.git
cd promptforge
pip install -e .
```

> The templates live in the repository's `prompts/` directory. The CLI finds
> them automatically when run from the repo root (or from an editable
> install); elsewhere, point `PROMPTFORGE_PROMPTS` or `--prompts-dir` at the
> `prompts/` folder.

```bash
promptforge stats
```

```text
Total: 44
By category:
  business: 6
  coding: 7
  data-analysis: 6
  debugging: 6
  ml-cv: 6
  research: 6
  writing: 7
By language:
  en: 32
  fa: 12
Tags: 108 distinct
```

```bash
promptforge list --category coding --language fa
promptforge search "stack trace"
```

```text
stack-trace-triage  debugging      en  Stack Trace Triage

1 template(s).
```

Render a template with validated variables (defaults are applied for optional
ones — here `dialect` defaults to PostgreSQL):

```bash
promptforge render sql-query-builder \
  --var "schema=orders(id, user_id, total, created_at), users(id, city)" \
  --var "question=top 5 cities by revenue last month"
```

```text
You are a SQL expert who writes readable, safe queries.
Schema: orders(id, user_id, total, created_at), users(id, city)
Question: top 5 cities by revenue last month
Dialect: PostgreSQL

Constraints: use explicit column names, never SELECT *; handle NULLs
deliberately and say how; ...
```

Persian templates render the same way:

```bash
promptforge render fa-code-explainer \
  --var language=Python \
  --var "code=squares = [x*x for x in range(5)]"
```

Lint every bundled template, and export a Markdown catalog:

```bash
promptforge lint
# OK: 44 template(s) passed all lint rules.

promptforge export --output CATALOG.md
# Wrote CATALOG.md (44 templates).
```

Missing a required variable is an error, not a silent blank:

```bash
promptforge render code-review-checklist
# error: missing required variable(s) for code-review-checklist: language, purpose, code
```

## CLI reference

| Command | Description |
|---|---|
| `promptforge list [--category C] [--language en\|fa] [--tag T]` | List templates, optionally filtered |
| `promptforge search "<keywords>"` | Keyword search over title, description, tags, template |
| `promptforge show <id>` | Show one template with its variables |
| `promptforge render <id> --var key=value ...` | Render with substitution + validation (`--allow-unknown` downgrades unknown vars to a warning) |
| `promptforge lint [id]` | Lint all templates (or one) for prompt quality |
| `promptforge stats` | Counts by category, language, and tag |
| `promptforge export [-o FILE]` | Generate a Markdown catalog |

`python -m promptforge ...` works as an alias for the `promptforge` command.

## Python API

```python
from promptforge import load_templates, search_templates, render_template, lint_template

templates = load_templates()                      # validates every JSON file
hits = search_templates(templates, "code review")
template = hits[0]
print(render_template(template, {
    "language": "Python",
    "purpose": "validate uploaded CSV rows",
    "code": "def parse(rows): ...",
}))
print(lint_template(template))                    # [] when the prompt is clean
```

## Prompt linting rules

| Code | Severity | Meaning |
|---|---|---|
| `missing-role` | warning | No role/persona cue (e.g. "You are …", «تو یک … هستی») |
| `no-constraints` | warning | No constraints (must / do not / only / «نباید» / «فقط») |
| `no-output-format` | warning | No output-format specification (table, JSON, sections, «قالب خروجی») |
| `undeclared-variable` | error | `{name}` used in the template but not declared |
| `unused-variable` | warning | Variable declared but never used in the template |
| `too-short` | warning | Template under 80 characters — add context and format |

Cue detection works for both English and Persian templates.

## Template format

One JSON file per template at `prompts/<category>/<slug>.json`:

```json
{
  "id": "sql-query-builder",
  "title": "SQL Query Builder with Explanation",
  "category": "data-analysis",
  "language": "en",
  "description": "Write a correct, readable SQL query from a schema and a question.",
  "template": "You are a SQL expert...\nSchema: {schema}\nQuestion: {question}\nDialect: {dialect}\n\nConstraints: ...\n\nOutput format: ...",
  "variables": [
    {"name": "schema", "description": "Tables and columns", "required": true, "default": null},
    {"name": "question", "description": "Business question to answer", "required": true, "default": null},
    {"name": "dialect", "description": "SQL dialect", "required": false, "default": "PostgreSQL"}
  ],
  "tags": ["sql", "queries", "database"],
  "example": {"schema": "orders(id, total)", "question": "revenue by month"}
}
```

Rules enforced by the loader and tests:

- `id` is a unique kebab-case slug and matches the file name; the file lives
  in its category directory.
- `category` is one of the seven above; `language` is `en` or `fa`.
- Declared variables exactly match the `{placeholders}` in the template.
- Optional variables must declare a `default`; `example` values must render
  the template successfully.

## Contributing a prompt

1. Write an **original** template — do not copy from other prompt collections.
2. Give it a role, explicit constraints, and an output-format specification
   (the linter checks all three, in English or Persian).
3. Add `prompts/<category>/<your-slug>.json` following the format above,
   including realistic `example` values.
4. Verify before opening a PR:

   ```bash
   pip install -e ".[dev]"
   pytest -q
   promptforge lint
   ```

Persian templates are especially welcome — write natural Persian, use ZWNJ
(نیم‌فاصله) correctly, and keep technical terms in English where that is how
practitioners actually write.

## یادداشت دوزبانه

پرامپت‌فورج یک کتابخانهٔ دوزبانهٔ پرامپت است: ۳۲ قالب انگلیسی و ۱۲ قالب فارسی
برای برنامه‌نویسی، رفع اشکال، تحلیل داده، یادگیری ماشین و بینایی ماشین،
نویسندگی، کسب‌وکار و پژوهش. قالب‌های فارسی با فارسیِ روان و نیم‌فاصلهٔ درست
نوشته شده‌اند و مثل قالب‌های انگلیسی با همان ابزار جستجو، رندر و بررسی کیفیت
(لینت) می‌شوند. اگر قالب فارسی خوبی دارید، مشارکت شما بسیار ارزشمند است.

## Development

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q                 # 32 tests, no network
promptforge lint          # all bundled templates must pass
```

CI runs the test suite and the prompt linter on Python 3.11 and 3.12.

## Scope and limitations

- This is a template library and local toolkit — it does not call any LLM API,
  and rendered prompts are yours to paste into the model of your choice.
- Linting is heuristic cue detection, not a guarantee of prompt quality; it
  catches missing structure, not weak thinking.
- Templates are loaded from the repository's `prompts/` directory (see the
  quickstart note); a non-editable install needs `PROMPTFORGE_PROMPTS` set.

## Author

**Osameh Zabihizadeh** — Software Engineer at Vision Vanguard, Qeshm, Iran.
AI/ML, computer vision, and LLM-based agents.

- GitHub: [@OsamehCode](https://github.com/OsamehCode)
- LinkedIn: [osameh-zabihizadeh](https://www.linkedin.com/in/osameh-zabihizadeh)

## License

[MIT](LICENSE) © 2026 Osameh Zabihizadeh

<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:000000,100:1a1a1a&height=120&section=footer" width="100%" alt="footer"/>

</div>
