"""SheetGuard: locally validate a small-business invoice CSV before reporting."""
import csv
import io
import json
import re
from collections import Counter
from datetime import date
from decimal import Decimal, InvalidOperation
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

FIELDS = ("invoice_id", "date", "customer", "amount", "status")
MAX_BYTES = 2_000_000
MAX_ROWS = 10_000
STATUSES = {"paid", "pending", "overdue"}
BASE = Path(__file__).resolve().parent


def inspect_csv(payload):
    reader = csv.DictReader(io.StringIO(payload.lstrip("\ufeff"), newline=""), strict=True)
    if not reader.fieldnames or len(reader.fieldnames) != len(FIELDS) or set(reader.fieldnames) != set(FIELDS):
        raise ValueError("Expected exactly these columns: " + ", ".join(FIELDS))
    records = []
    for row in reader:
        if len(records) >= MAX_ROWS:
            raise ValueError(f"Limit: {MAX_ROWS:,} records per file.")
        if None in row or any(v is None for v in row.values()):
            raise ValueError(f"Unexpected column count near source line {reader.line_num}.")
        records.append((reader.line_num, {k: v.strip() for k, v in row.items()}))
    counts = Counter(row["invoice_id"].casefold() for _, row in records)
    issues, good = [], []
    amounts = {s: Decimal(0) for s in sorted(STATUSES)}
    for line, row in records:
        reasons = []
        ident = row["invoice_id"]
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,49}", ident):
            reasons.append("Invalid invoice ID")
        if ident and counts[ident.casefold()] > 1:
            reasons.append("Duplicate invoice ID")
        try:
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", row["date"]):
                raise ValueError
            date.fromisoformat(row["date"])
        except ValueError:
            reasons.append("Invalid date (YYYY-MM-DD)")
        if not row["customer"]:
            reasons.append("Missing customer")
        elif len(row["customer"]) > 200 or any(ord(c) < 32 for c in row["customer"]):
            reasons.append("Invalid customer text")
        try:
            if not re.fullmatch(r"\d{1,10}(?:\.\d{1,2})?", row["amount"]):
                raise InvalidOperation
            amount = Decimal(row["amount"])
            if amount <= 0:
                raise InvalidOperation
        except InvalidOperation:
            amount = Decimal(0)
            reasons.append("Invalid positive amount (max 2 decimals)")
        row["status"] = row["status"].lower()
        if row["status"] not in STATUSES:
            reasons.append("Unknown status")
        if reasons:
            issues.extend({"line": line, "invoice_id": ident, "reason": reason} for reason in reasons)
        else:
            row["amount"] = f"{amount:.2f}"
            good.append(row)
            amounts[row["status"]] += amount
    return {"rows": len(records), "valid": len(good), "rejected": len(records) - len(good),
            "totals": {k: f"{v:.2f}" for k, v in amounts.items()},
            "total": f"{sum(amounts.values()):.2f}", "issues": issues, "clean": good}


class Handler(BaseHTTPRequestHandler):
    def respond(self, body, content_type="application/json", status=200):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            self.respond((BASE / "index.html").read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/sample":
            self.respond((BASE / "sample.csv").read_bytes(), "text/csv; charset=utf-8")
        else:
            self.respond(b'{"error":"Not found"}', status=404)

    def do_POST(self):
        if self.path != "/inspect":
            return self.respond(b'{"error":"Not found"}', status=404)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= MAX_BYTES:
                raise ValueError("Choose a nonempty UTF-8 CSV under 2 MB.")
            body = self.rfile.read(size).decode("utf-8-sig")
            result = inspect_csv(body)
            self.respond(json.dumps(result, ensure_ascii=False).encode("utf-8"))
        except (ValueError, csv.Error) as exc:
            self.respond(json.dumps({"error": str(exc)}).encode(), status=400)


if __name__ == "__main__":
    print("SheetGuard running at http://127.0.0.1:8766")
    ThreadingHTTPServer(("127.0.0.1", 8766), Handler).serve_forever()
