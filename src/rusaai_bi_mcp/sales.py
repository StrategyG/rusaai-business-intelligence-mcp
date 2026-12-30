"""S17. Server-bound tenant, one SQLite transaction per call."""

from contextlib import closing
from datetime import date, datetime, timezone, timedelta
from functools import partial
from pathlib import Path
import os
import sqlite3
from uuid import uuid4

from .seller_tools import (
    record,
    validate,
    need,
    integer,
    POS,
    COUNT,
    inventory_demand_forecast,
    contribution_margin,
)

SALES = {}
REF = dict(type="string", pattern="^[A-Za-z][A-Za-z0-9_-]{0,63}$")
DAY = dict(type="string", pattern="^[0-9]{4}-[0-9]{2}-[0-9]{2}$")


def choice(*values):
    return dict(type="string", enum=list(values))


def tool(write=False, **fields):
    def register(fn):
        SALES["sales_" + fn.__name__] = (fn.__doc__, record(**fields), write, fn)
        return fn

    return register


# V1. All entity keys are scoped to tenant. No global sequence exposed.
TABLES = {
    "accounts": "profile TEXT",
    "contacts": "account_id TEXT",
    "leads": "account_id TEXT, qualified INTEGER, owner TEXT",
    "opportunities": "lead_id TEXT, amount INTEGER, stage TEXT, version INTEGER",
    "activities": "lead_id TEXT, kind TEXT, logged_at TEXT",
    "followups": "lead_id TEXT, due TEXT",
    "price_books": "sku TEXT, price INTEGER",
    "quotes": "opportunity_id TEXT, total INTEGER, state TEXT, version INTEGER",
    "quote_lines": "quote_id TEXT, sku TEXT, qty INTEGER, price INTEGER",
    "orders": "account_id TEXT, amount INTEGER, cost INTEGER, sold_on TEXT",
    "targets": "period TEXT, amount INTEGER",
    "forecasts": "as_of TEXT, mode TEXT",
}


def migrate(db):
    for table, columns in TABLES.items():
        db.execute(
            f"CREATE TABLE IF NOT EXISTS sales_{table} (tenant TEXT NOT NULL,id TEXT NOT NULL,{columns}, PRIMARY KEY(tenant,id))"
        )
    db.execute(
        "CREATE TABLE IF NOT EXISTS sales_audit (tenant TEXT, actor TEXT, tool TEXT, status TEXT, occurred_at TEXT DEFAULT CURRENT_TIMESTAMP)"
    )


class Store:
    def __init__(self, db, tenant):
        self.db = db
        self.tenant = tenant

    def rows(self, table, fields, where="1", *params):
        # SQL fragments are constants owned by handlers. All user values are bound.
        return [
            dict(row)
            for row in self.db.execute(
                f"SELECT {fields} FROM sales_{table} WHERE tenant=? AND {where}",
                (self.tenant, *params),
            )
        ]

    def get(self, table, key):
        rows = self.rows(table, "*", "id=?", key)
        if not rows:
            raise ValueError("record_not_found")
        row = rows[0]
        del row["tenant"]
        return row

    def add(self, table, *values, key=None):
        key = key or "s" + uuid4().hex
        args = (self.tenant, key, *values)
        self.db.execute(
            f"INSERT INTO sales_{table} VALUES ({','.join('?' for _ in args)})", args
        )
        return key

    def change(self, table, key, clause, *params):
        cursor = self.db.execute(
            f"UPDATE sales_{table} SET {clause} WHERE tenant=? AND id=?",
            (*params, self.tenant, key),
        )
        if cursor.rowcount != 1:
            raise ValueError("record_not_found")


def invoke(tenant, actor, name, args, *, read_only=False):
    if not tenant or not tenant.strip():
        raise PermissionError("authenticated_tenant_required")
    path = os.getenv("RUSA_BI_SALES_DB")
    if not path or not os.path.isabs(path):
        raise PermissionError("sales_db_not_configured")
    _, schema, writes, fn = SALES[name]
    if read_only:
        if writes:
            raise PermissionError("pilot_read_only")
        missing = validate(args, schema)
        if missing:
            raise ValueError("missing " + missing[0])
        with closing(sqlite3.connect(Path(path).as_uri() + "?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            return {"status": "ok", **fn(Store(db, tenant), **args)}
    with closing(sqlite3.connect(path)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN IMMEDIATE")
        migrate(db)
        db.execute("SAVEPOINT operation")
        try:
            missing = validate(args, schema)
            if missing:
                raise ValueError("missing " + missing[0])
            result = {"status": "ok", **fn(Store(db, tenant), **args)}
        except ValueError as exc:
            db.execute("ROLLBACK TO operation")
            error = exc
            result = {"status": "rejected"}
        db.execute(
            "INSERT INTO sales_audit(tenant,actor,tool,status) VALUES(?,?,?,?)",
            (tenant, actor, name, result["status"]),
        )
    if result["status"] == "rejected":
        raise error
    return result


def sales_handlers(tenant, actor, *, read_only=False):
    return {name: partial(invoke, tenant, actor, name, read_only=read_only) for name in SALES}


@tool(query=REF)
def customer_search(s, query):
    """Cari awalan kode akun, maksimal 50."""
    return dict(
        accounts=s.rows(
            "accounts", "id,profile", "instr(id,?)=1 ORDER BY id LIMIT 50", query
        )
    )


@tool(account_id=REF)
def customer_360(s, account_id):
    """Profil, lead, peluang dan transaksi terakhir akun."""
    return dict(
        account=s.get("accounts", account_id),
        leads=s.rows(
            "leads",
            "id,qualified,owner",
            "account_id=? ORDER BY rowid DESC LIMIT 50",
            account_id,
        ),
        opportunities=s.rows(
            "opportunities",
            "id,stage,amount,version",
            "lead_id IN (SELECT id FROM sales_leads WHERE tenant=? AND account_id=?) ORDER BY rowid DESC LIMIT 50",
            s.tenant,
            account_id,
        ),
        orders=s.rows(
            "orders",
            "id,amount,sold_on",
            "account_id=? ORDER BY sold_on DESC,id LIMIT 50",
            account_id,
        ),
    )


@tool(
    True,
    account_id=REF,
    lead_id=REF,
    profile=choice("Direct B2B", "B2C", "Marketplace Seller"),
)
def lead_create(s, account_id, lead_id, profile):
    """Daftarkan akun dan lead dengan kode sumber stabil."""
    accounts = s.rows("accounts", "profile", "id=?", account_id)
    if not accounts:
        s.add("accounts", profile, key=account_id)
    elif accounts[0]["profile"] != profile:
        raise ValueError("profile_conflict")
    existing = s.rows("leads", "account_id", "id=?", lead_id)
    if existing and existing[0]["account_id"] != account_id:
        raise ValueError("lead_conflict")
    if not existing:
        s.add("leads", account_id, None, None, key=lead_id)
    return dict(lead_id=lead_id, duplicate=bool(existing))


@tool(True, lead_id=REF, decision=choice("qualified", "disqualified"))
def lead_qualify(s, lead_id, decision):
    """Catat keputusan kualifikasi manusia."""
    s.change("leads", lead_id, "qualified=?", int(decision == "qualified"))
    return s.get("leads", lead_id)


@tool(True, lead_id=REF, owner=REF)
def lead_assign(s, lead_id, owner):
    """Tetapkan kode pemilik lead."""
    s.change("leads", lead_id, "owner=?", owner)
    return s.get("leads", lead_id)


@tool(True, lead_id=REF, amount=POS)
def opportunity_create(s, lead_id, amount):
    """Buka peluang IDR untuk lead terkualifikasi."""
    if not s.get("leads", lead_id)["qualified"]:
        return need("qualified_lead")
    return s.get("opportunities", s.add("opportunities", lead_id, amount, "open", 1))


@tool(
    True,
    opportunity_id=REF,
    version=POS,
    stage=choice("open", "proposal", "won", "lost"),
    amount=POS,
)
def opportunity_update(s, opportunity_id, version, stage, amount):
    """Ubah peluang aktif dengan versi saat ini."""
    row = s.get("opportunities", opportunity_id)
    if row["version"] != version:
        raise ValueError("version_conflict")
    if row["stage"] in ("won", "lost"):
        raise ValueError("closed")
    s.change(
        "opportunities",
        opportunity_id,
        "stage=?,amount=?,version=version+1",
        stage,
        amount,
    )
    return s.get("opportunities", opportunity_id)


@tool()
def pipeline_report(s):
    """Jumlah dan nilai IDR per tahap."""
    return dict(
        stages=s.rows(
            "opportunities",
            "stage,count(*) AS n,sum(amount) AS amount",
            "1 GROUP BY stage ORDER BY stage",
        )
    )


@tool(True, lead_id=REF, kind=choice("call", "meeting", "email"), due=DAY)
def activity_log(s, lead_id, kind, due):
    """Catat interaksi dan jadwal tindak lanjut ISO."""
    s.get("leads", lead_id)
    date.fromisoformat(due)
    return dict(
        activity_id=s.add(
            "activities", lead_id, kind, datetime.now(timezone.utc).isoformat()
        ),
        followup_id=s.add("followups", lead_id, due),
    )


@tool(through=DAY)
def followup_queue(s, through):
    """Maksimal 50 jadwal sampai tanggal ISO inklusif."""
    date.fromisoformat(through)
    return dict(
        items=s.rows(
            "followups", "id,lead_id,due", "due<=? ORDER BY due,id LIMIT 50", through
        )
    )


@tool(followup_id=REF)
def followup_draft(s, followup_id):
    """Susun draf tanpa mengirim."""
    row = s.get("followups", followup_id)
    return dict(
        execute=False,
        due=row["due"],
        draft="Terima kasih atas waktu Anda. Apakah ada pertanyaan yang bisa kami bantu?",
    )


@tool(lead_id=REF)
def next_best_action(s, lead_id):
    """Saran internal berdasarkan penugasan, kualifikasi dan jadwal."""
    lead = s.get("leads", lead_id)
    if not lead["owner"]:
        action = "assign"
    elif lead["qualified"] is None:
        action = "qualify"
    elif not lead["qualified"]:
        action = "stop"
    else:
        rows = s.rows(
            "followups", "id,due", "lead_id=? ORDER BY due,id LIMIT 1", lead_id
        )
        if not rows:
            return need("followup_schedule")
        return dict(action="review_followup", execute=False, **rows[0])
    return dict(action=action, execute=False)


@tool(True, opportunity_id=REF, sku=REF, qty=integer(1, 1000000), price=POS)
def quote_draft(s, opportunity_id, sku, qty, price):
    """Draf satu SKU, harga satuan IDR."""
    opp = s.get("opportunities", opportunity_id)
    if opp["stage"] in ("won", "lost"):
        raise ValueError("closed")
    total = qty * price
    if total > POS["maximum"]:
        raise ValueError("total_out_of_range")
    key = s.add("quotes", opportunity_id, total, "draft", opp["version"])
    s.add("quote_lines", key, sku, qty, price)
    return dict(quote_id=key, total=total, execute=False)


@tool(quote_id=REF)
def quote_validate(s, quote_id):
    """Periksa baris, versi dan nilai peluang sebelum review."""
    q = s.get("quotes", quote_id)
    opp = s.get("opportunities", q["opportunity_id"])
    lines = s.rows("quote_lines", "sku,price,qty", "quote_id=?", quote_id)
    valid = (
        q["state"] == "draft"
        and q["version"] == opp["version"]
        and opp["stage"] not in ("won", "lost")
        and len(lines) == 1
        and lines[0]["price"] * lines[0]["qty"] == q["total"] == opp["amount"]
    )
    return dict(valid=valid, lines=lines, total=q["total"], state=q["state"])


@tool(True, quote_id=REF)
def quote_request_approval(s, quote_id):
    """Ajukan sekali untuk review manusia, tanpa persetujuan otomatis."""
    if not quote_validate(s, quote_id)["valid"]:
        raise ValueError("invalid_or_already_requested")
    s.change("quotes", quote_id, "state='pending'")
    return dict(quote_id=quote_id, state="pending", execute=False)


def today():
    return datetime.now(timezone.utc).date()


@tool(True, order_id=REF, account_id=REF, amount=POS, cost=COUNT, sold_on=DAY)
def order_import(s, order_id, account_id, amount, cost, sold_on):
    """Impor transaksi IDR dengan biaya variabel dan kode sumber stabil."""
    s.get("accounts", account_id)
    if date.fromisoformat(sold_on) > today():
        raise ValueError("future_order")
    rows = s.rows("orders", "account_id,amount,cost,sold_on", "id=?", order_id)
    if rows:
        if rows[0] != dict(
            account_id=account_id, amount=amount, cost=cost, sold_on=sold_on
        ):
            raise ValueError("order_conflict")
    else:
        s.add("orders", account_id, amount, cost, sold_on, key=order_id)
    return dict(order_id=order_id, duplicate=bool(rows))


@tool(order_id=REF, expected_amount=POS)
def order_reconcile(s, order_id, expected_amount):
    """Bandingkan nilai transaksi dengan bukti eksternal IDR."""
    rows = s.rows("orders", "amount", "id=?", order_id)
    if not rows:
        return need("order")
    delta = rows[0]["amount"] - expected_amount
    return dict(matched=delta == 0, difference=delta)


@tool()
def forecast(s):
    """Estimasi jumlah order tujuh hari dari hari lengkap berurutan (UTC)."""
    end = today()
    rows = s.rows(
        "orders",
        "sold_on,count(*) AS n",
        "sold_on<? GROUP BY sold_on ORDER BY sold_on DESC LIMIT 84",
        end.isoformat(),
    )
    days = []
    for i, row in enumerate(rows, 1):
        if row["sold_on"] != (end - timedelta(days=i)).isoformat():
            break
        days.append(row["n"])
    estimate = inventory_demand_forecast(days[::-1], 7, 0, 0)
    if "next_week" not in estimate:
        return dict(
            **need("14 consecutive observed days"),
            mode="BASELINE_ONLY",
            observed_days=len(days),
        )
    return dict(
        mode="WEEKDAY_MEAN", observed_days=len(days), next_week=estimate["next_week"]
    )


@tool()
def performance_report(s):
    """Jumlah dan omzet seluruh order impor dalam IDR."""
    row = s.rows("orders", "count(*) AS orders,sum(amount) AS revenue")[0]
    return row if row["orders"] else need("orders")


@tool()
def margin_report(s):
    """Margin kontribusi IDR seluruh order impor."""
    row = s.rows("orders", "sum(amount) AS revenue,sum(cost) AS cost")[0]
    if row["revenue"] is None:
        return need("orders")
    return dict(**row, margin=contribution_margin(row["revenue"], row["cost"]))
