# System Map Schema

Closed node types for `map/`. Slugs are kebab-case. Source files remain the source of truth; cards cite `path:line` and never duplicate specs.

## Node types

| Type | Location | Template | Required frontmatter |
|---|---|---|---|
| `object` | `map/objects/<cluster>/<slug>.md` | [object.md](../_templates/object.md) | `type`, `cluster`, `universe`, `status`, `verified_at`, `commit`, `entity`, `description` |
| `process` | `map/processes/<slug>.md` | [process.md](../_templates/process.md) | `type`, `status`, `verified_at`, `commit`, `consumes`, `produces`, `description` |

## Verification rules

- `status: verified` requires `verified_at` (`YYYY-MM-DD`), git short SHA (`commit`), and verified `path:line` citations in the body.
- `consumes` and `produces` in process cards must be relative paths to object cards under `../objects/`.
- Generated `_index.md` files are written only by `_tools/index.py` and never edited by hand.
