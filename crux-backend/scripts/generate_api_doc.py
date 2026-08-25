"""
Regenerate docs/API.md from the live OpenAPI document.

Start the API, then:

    python scripts/generate_api_doc.py [--base-url http://localhost:8000]

Keeping this generated means the reference can never drift from the routes that
actually exist.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT = REPO_ROOT / "docs" / "API.md"

# The order a reader should meet the API in, rather than alphabetical.
TAG_ORDER = [
    "Auth", "Users", "Connections", "Reputation", "Problems", "Discussions",
    "Teams", "Showcase", "AI Matches", "Notifications", "Moderation", "Admin",
    "Lookups", "Search", "Health",
]

PREAMBLE = """\
**Base URL:** `/api/v1`

**Auth:** `Authorization: Bearer <access_token>`. Tokens come from
`/auth/register`, `/auth/login`, `/auth/refresh` or `/auth/google/callback`.

**Errors** all share one envelope:

```json
{"error": {"code": "NOT_FOUND", "message": "Problem not found"}}
```

Validation failures (422) add `details: [{"field": "...", "message": "..."}]`.

**Lists** all share one page envelope:

```json
{"total": 42, "page": 1, "page_size": 20, "items": []}
```

**Rate limits** (per IP, fixed window): 10/min on auth, 40/min on writes,
120/min on reads. Responses carry `X-RateLimit-Limit` and
`X-RateLimit-Remaining`; a 429 carries `Retry-After`.
"""

NOTES = """\
## Notes

**Identifiers.** Problem, team and showcase routes accept either a slug or a
UUID, so links survive a rename.

**Pagination.** `?page=1&page_size=20`, capped at 100 per page.

**Filtering.** `/problems` accepts `q`, `domain`, `status`, `impact`,
`duration`, `skills` (comma-separated slugs), `is_remote`, `saved`, `mine`
and `sort` (`recent` | `popular` | `saved` | `oldest`).

**Match scores** are `0.0`-`1.0` and always carry `match_reasons`, so any
recommendation can explain itself.
"""


def main(base_url: str) -> int:
    try:
        spec = httpx.get(f"{base_url}/openapi.json", timeout=30).json()
    except Exception as exc:
        print(f"Could not read {base_url}/openapi.json - is the API running?\n  {exc}")
        return 2

    by_tag: dict[str, list[dict]] = defaultdict(list)
    for path, operations in spec.get("paths", {}).items():
        for method, operation in operations.items():
            if method.upper() not in {"GET", "POST", "PATCH", "PUT", "DELETE"}:
                continue
            tag = (operation.get("tags") or ["Other"])[0]
            description = (operation.get("description") or "").strip().split("\n")[0]
            by_tag[tag].append(
                {
                    "method": method.upper(),
                    "path": path,
                    "text": description or operation.get("summary", ""),
                }
            )

    tags = [t for t in TAG_ORDER if t in by_tag]
    tags += sorted(t for t in by_tag if t not in TAG_ORDER)
    total = sum(len(v) for v in by_tag.values())

    lines = [
        "# CRUX - API Reference",
        "",
        f"{total} endpoints across {len(tags)} areas. Generated from the live OpenAPI",
        "document; the interactive version is at `/docs` when the server is running.",
        "",
        PREAMBLE,
        "---",
        "",
    ]

    for tag in tags:
        lines.append(f"## {tag}")
        lines.append("")
        lines.append("| Method | Path | Description |")
        lines.append("|--------|------|-------------|")
        for endpoint in sorted(by_tag[tag], key=lambda e: (e["path"], e["method"])):
            text = endpoint["text"].replace("|", r"\|")
            lines.append(f"| `{endpoint['method']}` | `{endpoint['path']}` | {text} |")
        lines.append("")

    lines += ["---", "", NOTES]

    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {OUT} - {total} endpoints, {len(tags)} tags")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Regenerate docs/API.md")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    raise SystemExit(main(parser.parse_args().base_url.rstrip("/")))
