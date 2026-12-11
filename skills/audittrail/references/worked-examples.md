# Worked Examples — Audit Without Tears (`/audittrail`)

## Example 1: Primary synthetic workflow (`incomplete_measure.json`)

```bash
python skills/audittrail/scripts/audittrail.py run --fixture fixtures/incomplete_measure.json --verbose
```

- Verifies tenant isolation and SHA-256 source record provenance.
- Builds typed KG nodes and role-labelled `QualifiedRelation` hyperedges.
- Returns explicit gate status (`draft` or `review`) with owner accountability.

## Example 2: JSON-LD dry-run export

```bash
python skills/audittrail/scripts/audittrail.py export --fixture fixtures/review_quarter.json --format jsonld --dry-run
```

- Emits local-context JSON-LD 1.1 (`@context` + `@graph`) validated against `ontology/shapes.ttl`.
