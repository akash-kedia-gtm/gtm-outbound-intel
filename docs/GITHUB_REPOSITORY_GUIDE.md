# GitHub repository guide

This repository is the code and architecture checkpoint for **System
Intelligence — Company Intelligence v1**. It is not a dump of every local
working file.

## Intended repository contents

- `src/company_intelligence/` — validated schemas, storage, reasoning,
  campaign planning, and the manual Clay handoff boundary.
- `tests/` — unit and synthetic workflow checks.
- `data/catalogue/` — the versioned canonical X catalogue and dated AI model
  cost reference used for planning.
- `data/templates/` — beginner-auditable JSON contract templates.
- `docs/` — architecture-facing workflow and operating guidance.
- Selected `outputs/` — dated, reviewable campaign plans and audit reports.

## Intentionally local / not automatically staged

- `sources/` — synced reference material governed by the project instructions.
- `tmp/` and SQLite databases — local runtime state and scratch material.
- Private client documents, working context, retrospectives, test records, and exports. These belong in the relevant client workspace even when this reusable repository is private.
- Prototype helper scripts whose ownership and intended publication have not
  been reviewed.

The `.gitignore` protects these categories from accidental future staging. It
does not delete them and does not remove files that are already tracked.

## Current verification status

The architecture checkpoint has 100 passing unit/synthetic
checks. No Clay action, AI call, or live enrichment is part of this repository
checkpoint. The new post-E commands were tested with synthetic returned
evidence only; they do not establish a real-company Step 11 decision.

## GitHub handoff sequence

1. Review the tracked-file list and remove or add files deliberately.
2. Create the GitHub repository under the user's chosen account/name.
3. Add the GitHub remote and push the selected branch.
4. Keep future campaign outputs dated and keep private client material out of
   the public repository unless explicitly approved.

Creating a GitHub repository and pushing it are separate actions from running
Clay. This checkpoint performs neither external GitHub action.
