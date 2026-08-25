"""
Regenerate docs/crux-er-diagram.html from the live SQLAlchemy metadata.

Produces a self-contained page - a Mermaid ER diagram plus a grouped table
reference - so the documentation can never drift from the models.

    python scripts/generate_docs.py

The SQL reference (docs/crux-schema.sql) is generated separately, from a real
migration run:

    alembic upgrade head && pg_dump --schema-only
"""
import html
import os
import sys
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND = REPO_ROOT / "crux-backend"
sys.path.insert(0, str(BACKEND))
os.environ.setdefault("SECRET_KEY", "doc-generation-only-not-a-real-secret-key")

from sqlalchemy import inspect  # noqa: E402

import app.models  # noqa: F401,E402
from app.db.base import Base  # noqa: E402

OUT = REPO_ROOT / "docs" / "crux-er-diagram.html"

# How the tables group in the story the platform tells.
GROUPS = {
    "Identity & Profile": [
        "users", "skills", "user_skills", "interests", "user_interests",
        "user_looking_for", "connections", "auth_tokens",
    ],
    "Problems": [
        "domains", "problems", "problem_skills", "saved_problems",
    ],
    "Teams": [
        "teams", "team_members", "join_requests", "team_invites",
    ],
    "Workspace": [
        "milestones", "tasks", "task_assignees", "notes", "files",
        "chat_channels", "chat_messages", "message_reactions",
    ],
    "Discussion": [
        "discussions", "comments", "comment_votes",
    ],
    "Outcomes & Reputation": [
        "showcases", "showcase_images", "reputation_events", "badges",
        "user_badges", "reviews",
    ],
    "AI Matching": [
        "user_embeddings", "problem_embeddings", "ai_match_cache",
    ],
    "Platform": [
        "notifications", "reports", "audit_logs",
    ],
}

GROUP_COLORS = {
    "Identity & Profile": "#0B6E88",
    "Problems": "#FF6B57",
    "Teams": "#534AB7",
    "Workspace": "#0F6E56",
    "Discussion": "#BA7517",
    "Outcomes & Reputation": "#A32D2D",
    "AI Matching": "#1a9dbf",
    "Platform": "#5A6C80",
}

metadata = Base.metadata
tables = dict(sorted(metadata.tables.items()))

group_of = {}
for group, names in GROUPS.items():
    for name in names:
        group_of[name] = group
ungrouped = [name for name in tables if name not in group_of]
if ungrouped:
    GROUPS.setdefault("Other", []).extend(ungrouped)
    GROUP_COLORS.setdefault("Other", "#5A6C80")
    for name in ungrouped:
        group_of[name] = "Other"


def short_type(column) -> str:
    """A compact, Mermaid-safe type name."""
    try:
        name = type(column.type).__name__.lower()
    except Exception:
        return "text"
    mapping = {
        "uuid": "uuid", "string": "varchar", "text": "text", "integer": "int",
        "biginteger": "bigint", "smallinteger": "smallint", "boolean": "bool",
        "datetime": "timestamptz", "float": "float", "jsonb": "jsonb",
        "vector": "vector384", "inet": "inet", "enum": "enum",
    }
    return mapping.get(name, name[:12])


# -- Mermaid ER diagram -----------------------------------------
lines = ["erDiagram"]
for name, table in tables.items():
    lines.append(f"    {name} {{")
    for column in table.columns:
        marker = ""
        if column.primary_key:
            marker = " PK"
        elif column.foreign_keys:
            marker = " FK"
        lines.append(f"        {short_type(column)} {column.name}{marker}")
    lines.append("    }")

seen_edges = set()
for name, table in tables.items():
    for column in table.columns:
        for fk in column.foreign_keys:
            target = fk.column.table.name
            edge = (target, name, column.name)
            if edge in seen_edges:
                continue
            seen_edges.add(edge)
            # Optional FK => zero-or-more, required FK => one-or-more.
            left = "||" if not column.nullable else "|o"
            lines.append(f'    {target} {left}--o{{ {name} : "{column.name}"')

mermaid = "\n".join(lines)

# -- Table reference --------------------------------------------
fk_targets = defaultdict(list)
for name, table in tables.items():
    for column in table.columns:
        for fk in column.foreign_keys:
            fk_targets[name].append((column.name, fk.column.table.name))

cards = []
for group, names in GROUPS.items():
    colour = GROUP_COLORS[group]
    group_tables = [n for n in names if n in tables]
    if not group_tables:
        continue
    cards.append(
        f'<h3 class="group-heading" style="border-left-color:{html.escape(colour)}">'
        f"{html.escape(group)} "
        f'<span class="count">{len(group_tables)} tables</span></h3>'
    )
    cards.append('<div class="grid">')
    for name in group_tables:
        table = tables[name]
        rows = []
        for column in table.columns:
            flags = []
            if column.primary_key:
                flags.append('<span class="flag pk">PK</span>')
            if column.foreign_keys:
                target = list(column.foreign_keys)[0].column.table.name
                flags.append(f'<span class="flag fk">FK &rarr; {html.escape(target)}</span>')
            if column.unique:
                flags.append('<span class="flag uq">UQ</span>')
            if not column.nullable and not column.primary_key:
                flags.append('<span class="flag nn">NOT NULL</span>')
            rows.append(
                "<tr>"
                f"<td class=\"col\">{html.escape(column.name)}</td>"
                f"<td class=\"type\">{html.escape(short_type(column))}</td>"
                f"<td class=\"flags\">{''.join(flags)}</td>"
                "</tr>"
            )
        cards.append(
            f'<section class="card" id="{html.escape(name)}">'
            f'<header style="background:{html.escape(colour)}">{html.escape(name)}</header>'
            f"<table>{''.join(rows)}</table>"
            "</section>"
        )
    cards.append("</div>")

table_reference = "\n".join(cards)

legend = "".join(
    f'<span class="legend-item"><i style="background:{html.escape(colour)}"></i>{html.escape(group)}</span>'
    for group, colour in GROUP_COLORS.items()
    if any(n in tables for n in GROUPS.get(group, []))
)

document = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CRUX — Entity Relationship Diagram</title>
<style>
  :root {{
    --primary: #0B6E88;
    --secondary: #0D2B52;
    --accent: #FF6B57;
    --bg: #F8FAFC;
    --line: rgba(13,43,82,.10);
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    background: var(--bg);
    color: var(--secondary);
    font: 15px/1.6 Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  }}
  header.page {{
    background: var(--secondary);
    color: #fff;
    padding: 32px 40px;
  }}
  header.page h1 {{ margin: 0 0 6px; font-size: 26px; letter-spacing: -.02em; }}
  header.page p {{ margin: 0; opacity: .7; font-size: 14px; }}
  .stats {{ display: flex; gap: 28px; margin-top: 20px; flex-wrap: wrap; }}
  .stat b {{ display: block; font-size: 22px; }}
  .stat span {{ font-size: 12px; opacity: .6; }}
  main {{ max-width: 1200px; margin: 0 auto; padding: 32px 24px 64px; }}
  h2 {{ font-size: 18px; margin: 40px 0 14px; }}
  .legend {{ display: flex; gap: 16px; flex-wrap: wrap; margin-bottom: 18px; }}
  .legend-item {{ display: flex; align-items: center; gap: 6px; font-size: 12px; color: #5A6C80; }}
  .legend-item i {{ width: 12px; height: 12px; border-radius: 3px; display: inline-block; }}
  .diagram {{
    background: #fff;
    border: 1px solid var(--line);
    border-radius: 14px;
    padding: 16px;
    overflow: auto;
  }}
  .diagram pre {{ margin: 0; }}
  .group-heading {{
    border-left: 4px solid var(--primary);
    padding-left: 12px;
    font-size: 16px;
    margin: 34px 0 12px;
  }}
  .group-heading .count {{ font-size: 12px; font-weight: 400; color: #5A6C80; margin-left: 8px; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 14px; }}
  .card {{
    background: #fff;
    border: 1px solid var(--line);
    border-radius: 12px;
    overflow: hidden;
  }}
  .card header {{
    color: #fff;
    padding: 9px 14px;
    font-weight: 600;
    font-size: 13px;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  }}
  .card table {{ width: 100%; border-collapse: collapse; }}
  .card td {{ padding: 5px 14px; border-bottom: 1px solid rgba(13,43,82,.05); vertical-align: top; }}
  .card tr:last-child td {{ border-bottom: 0; }}
  td.col {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; }}
  td.type {{ font-size: 11px; color: #5A6C80; white-space: nowrap; }}
  td.flags {{ text-align: right; }}
  .flag {{
    display: inline-block;
    font-size: 9px;
    font-weight: 700;
    padding: 1px 5px;
    border-radius: 4px;
    margin-left: 3px;
    white-space: nowrap;
  }}
  .flag.pk {{ background: #E6F4F8; color: var(--primary); }}
  .flag.fk {{ background: #EEEDFE; color: #534AB7; }}
  .flag.uq {{ background: #FAEEDA; color: #BA7517; }}
  .flag.nn {{ background: #F1F4F8; color: #5A6C80; }}
  footer {{ padding: 24px 40px; color: #5A6C80; font-size: 12px; border-top: 1px solid var(--line); }}
  code {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; }}
</style>
<script type="module">
  import mermaid from "https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.esm.min.mjs";
  mermaid.initialize({{
    startOnLoad: true,
    theme: "base",
    themeVariables: {{
      primaryColor: "#E6F4F8",
      primaryBorderColor: "#0B6E88",
      primaryTextColor: "#0D2B52",
      lineColor: "#5A6C80",
      fontFamily: "Inter, sans-serif",
    }},
    er: {{ layoutDirection: "TB", entityPadding: 10, useMaxWidth: false }},
  }});
</script>
</head>
<body>
<header class="page">
  <h1>CRUX — Entity Relationship Diagram</h1>
  <p>Turning Problems into Teams · generated from the SQLAlchemy models</p>
  <div class="stats">
    <div class="stat"><b>{len(tables)}</b><span>Tables</span></div>
    <div class="stat"><b>{sum(len(t.columns) for t in tables.values())}</b><span>Columns</span></div>
    <div class="stat"><b>{len(seen_edges)}</b><span>Foreign keys</span></div>
    <div class="stat"><b>{len(GROUPS)}</b><span>Subsystems</span></div>
  </div>
</header>

<main>
  <h2>Diagram</h2>
  <div class="legend">{legend}</div>
  <div class="diagram">
    <pre class="mermaid">
{html.escape(mermaid)}
    </pre>
  </div>

  <h2>Table reference</h2>
  {table_reference}
</main>

<footer>
  Regenerate with <code>python scripts/generate_docs.py</code> from
  <code>crux-backend/</code>. Never edit this file by hand.
</footer>
</body>
</html>
"""

OUT.write_text(document, encoding="utf-8")
print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")
print(f"  {len(tables)} tables, {len(seen_edges)} foreign keys")
