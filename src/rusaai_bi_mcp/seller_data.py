"""Operator-only seller snapshots. Never accept file paths from MCP."""

import argparse
import csv
import hashlib
import io
import json
import os
import re
import tempfile
from datetime import date
from pathlib import Path

from .semantic import VALID_STATUSES

LIMIT = 16 * 1024 * 1024
MAX_ROWS = 100000
FIELDS = ("tenant_id", "date", "amount_idr", "status", "unit")
CODE = re.compile(r"[A-Za-z0-9_-]{1,64}")


def snapshot(root, tenant):
    if not isinstance(tenant, str) or not CODE.fullmatch(tenant):
        raise ValueError("invalid tenant code")
    return Path(root) / (hashlib.sha256(tenant.encode()).hexdigest() + ".snapshot")


def read_bytes(path):
    with Path(path).open("rb") as f:
        raw = f.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("size limit")
    return raw


def unique_object(pairs):
    obj = dict(pairs)
    return obj if len(obj) == len(pairs) else None


def records(raw, fmt):
    text = raw.decode("utf-8-sig")
    if fmt == "json":
        rows = json.loads(
            text,
            object_pairs_hook=unique_object,
            parse_int=lambda v: int(v) if len(v) <= 13 else None,
        )
        if not isinstance(rows, list):
            raise ValueError("expected array")
        yield from enumerate(rows, 1)
        return
    lines = io.StringIO(text, newline=None)
    header = next(csv.reader([lines.readline()], strict=True))
    if len(header) != len(set(header)) or set(header) not in (
        set(FIELDS),
        set(FIELDS[1:]),
    ):
        raise ValueError("invalid header")
    for n, line in enumerate(lines, 2):
        try:
            values = next(csv.reader([line], strict=True))
            yield n, dict(zip(header, values, strict=True))
        except (csv.Error, ValueError):
            yield n, None


def normalize(row, tenant, fmt):
    if not isinstance(row, dict) or set(row) not in (set(FIELDS), set(FIELDS[1:])):
        raise ValueError("columns")
    if row.get("tenant_id", tenant) != tenant:
        raise ValueError("tenant")
    day = row["date"]
    if not isinstance(day, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day):
        raise ValueError("date")
    try:
        date.fromisoformat(day)
    except ValueError:
        raise ValueError("date") from None
    amount = row["amount_idr"]
    if fmt == "csv" and re.fullmatch("[0-9]{1,13}", amount):
        amount = int(amount)
    if type(amount) != int or not 0 <= amount <= 10**12:
        raise ValueError("amount")
    if not isinstance(row["status"], str) or row["status"] not in VALID_STATUSES:
        raise ValueError("status")
    if not isinstance(row["unit"], str) or not CODE.fullmatch(row["unit"]):
        raise ValueError("unit")
    return tenant, day, amount, row["status"], row["unit"]


def validate(raw, fmt, tenant):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(FIELDS)
    rejected = []
    accepted = 0
    for n, row in records(raw, fmt):
        if accepted + len(rejected) >= MAX_ROWS:
            raise ValueError("row limit")
        try:
            writer.writerow(normalize(row, tenant, fmt))
            accepted += 1
        except ValueError as exc:
            rejected.append({"row": n, "reason": str(exc)})
    data = output.getvalue().encode()
    if not accepted:
        raise ValueError(json.dumps({"accepted": 0, "rejected": rejected}))
    if len(data) > LIMIT:
        raise ValueError("snapshot too large")
    return data, {
        "accepted": accepted,
        "rejected": rejected,
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def write_atomic(path, data, replace):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
            f.close()
            if replace:
                os.replace(tmp, path)
            else:
                os.link(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


def run(action, root, tenant, file, *, digest=None, replace=False):
    if action not in ("import", "backup", "restore"):
        raise ValueError("unknown action")
    target = snapshot(root, tenant)
    file = Path(file)
    if action == "import":
        fmt = file.suffix.lower()[1:]
        if fmt not in ("csv", "json"):
            raise ValueError("expected csv or json")
        data, report = validate(read_bytes(file), fmt, tenant)
    else:
        if action == "backup":
            if file.resolve().is_relative_to(Path(root).resolve()):
                raise ValueError("backup outside dataset directory required")
            target, file = file, target
            replace = False
        raw = read_bytes(file)
        data, report = validate(raw, "csv", tenant)
        if raw != data or (action == "restore" and digest != report["sha256"]):
            raise ValueError("snapshot verification failed")
    write_atomic(target, data, replace)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["import", "backup", "restore"])
    parser.add_argument("tenant")
    parser.add_argument("file")
    parser.add_argument(
        "--root",
        default=os.getenv("RUSA_BI_DATA_DIR"),
        required=not os.getenv("RUSA_BI_DATA_DIR"),
    )
    parser.add_argument("--digest")
    parser.add_argument("--replace", action="store_true")
    try:
        print(json.dumps(run(**vars(parser.parse_args()))))
    except (OSError, csv.Error, UnicodeError, json.JSONDecodeError, RecursionError):
        parser.exit(1, "file unavailable, malformed or destination exists\n")
    except ValueError as exc:
        parser.exit(1, str(exc) + "\n")
