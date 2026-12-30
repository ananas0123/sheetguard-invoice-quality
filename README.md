# SheetGuard — Invoice data quality & reporting

A compact local-first prototype for small businesses that send recurring CSV exports to a finance or reporting team. It demonstrates a practical quality gate: accept valid rows, quarantine errors with source-line evidence, aggregate amounts only from clean records, and export both outputs for review.

## Run locally
Python 3.10+; no third-party Python libraries.

```sh
python app.py
```

Open http://127.0.0.1:8766 in your browser and click **Run demo data** or select a UTF-8 CSV. Stop with Ctrl+C. Run on a trusted computer; this is not a production multi-user server.

## Sample & rules
The supplied sample has 16 entirely fictional invoices: 10 pass, 6 are rejected, and 7 validation issues are listed. Accepted total: 4,260.75 in the sample's single assumed currency. No real client or government data is included.

Required headers: `invoice_id,date,customer,amount,status`. Exact column set; valid ISO dates; nonempty customer; positive decimal amount with at most two decimals; status paid/pending/overdue; unique case-insensitive invoice IDs. All duplicates are quarantined. The parser trims values and normalizes status, but never invents missing data. Row count and amounts exclude rejected records.

Exports are CSV (use Excel or LibreOffice). Excel-style formula-prefix values are prefixed with an apostrophe to reduce formula injection risk when opened in spreadsheets. Inspect any exported data before distribution. Amounts assume a single currency; no FX conversion is performed. UTF-8, 2 MB, max 10,000 records. The UI shows up to 500 validation issues; exception export includes all.

## Architecture
Browser UI → localhost Python HTTP endpoint → CSV parser → deterministic validation → exception report and exact Decimal aggregates → browser CSV export. No API keys, accounts, telemetry, LLM calls, or cloud upload. No persistence.

## Test
```sh
python -m unittest -v
```

Tests cover fixture reconciliation, case-insensitive duplicates, quoted CSV fields, exact decimal addition, nonfinite/invalid amounts, malformed columns, empty data, and live localhost HTTP behavior. Review and run the project yourself before presenting it to a client.

## Portfolio positioning
This portfolio prototype is an AI-assisted build, not a paid client engagement. Good potential follow-on work: configurable validation rules, scheduled repeat processing, database ingestion, and a client-specific BI export. AI can later summarize the deterministic exception output but should not replace the rule-based quality checks.
