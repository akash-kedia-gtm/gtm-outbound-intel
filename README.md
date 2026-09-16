# System Intelligence v1

This repository currently contains the first working checkpoint of the
**Company Intelligence** engine. It establishes the durable records that the
later reasoning loop will use:

`Company -> Campaign -> Run -> Y -> C -> Evidence Requirement -> X -> E -> Assessment -> Assurance`

It also records every material run-state change as a transition event. The
implementation deliberately does not include People Intelligence, signals,
audiences, sequencing, CRM connections, LLM reasoning, or a Clay integration.

## First checkpoint

The new package is in `src/company_intelligence/`:

- `schemas.py` defines the shared, validated data contracts.
- `storage.py` creates a local SQLite database and persists the contracts.
- `tests/` demonstrates a complete saved foundation for a single run.

Run the checks with:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Run the controlled end-to-end demonstration with:

```bash
PYTHONPATH=src python3 -m company_intelligence demo --output-dir outputs/company_intelligence_demo
```

It creates a local SQLite database, a JSON run export, and a human-readable
Markdown report. The demo uses controlled mock facts and is not live company research.

The existing HireVeda prototype files remain in place and are not used by this
new package.
