"""
HEIMDALL OMS — Normalized 3NF SQLite Schema & Credential-Only Seed Engine
Organization: Valad Infotech (Valad_Systems_and_Processes_V2.1)
Tagline: THE GUARDIAN THAT SEES ALL
"""

from __future__ import annotations

from typing import Dict

from config import (
    AUTHORIZED_USERS,
    DB_PATH,
    get_db_connection,
    hash_password,
    utc_now_iso,
)

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL,
    role_title TEXT NOT NULL,
    access_level TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS user_preferences (
    user_id INTEGER PRIMARY KEY,
    theme_key TEXT NOT NULL DEFAULT 'theme-obsidian',
    updated_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE ON UPDATE CASCADE
);

CREATE TABLE IF NOT EXISTS accounts (
    account_id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_name TEXT NOT NULL UNIQUE,
    vessel_fleet_count INTEGER NOT NULL DEFAULT 0 CHECK (vessel_fleet_count >= 0),
    flag_state TEXT NOT NULL,
    tier TEXT NOT NULL DEFAULT 'WARM' CHECK (tier IN ('HOT', 'WARM', 'COLD')),
    recheck_date TEXT,
    contact_person TEXT NOT NULL,
    contact_email TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    created_by INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (created_by) REFERENCES users(user_id) ON DELETE RESTRICT ON UPDATE CASCADE
);

CREATE TABLE IF NOT EXISTS leads (
    lead_id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL,
    lead_title TEXT NOT NULL,
    stage TEXT NOT NULL DEFAULT 'Contacted' CHECK (
        stage IN (
            'Contacted',
            'Reached Concerned Person',
            'Interested',
            'Specific Discussions',
            'Quotations',
            'Negotiation',
            'Final Agreement',
            'Deal Closed'
        )
    ),
    estimated_value REAL NOT NULL DEFAULT 0.0 CHECK (estimated_value >= 0.0),
    currency TEXT NOT NULL DEFAULT 'USD' CHECK (currency IN ('USD', 'EUR', 'INR', 'AED')),
    next_action TEXT NOT NULL DEFAULT '',
    created_by INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (account_id) REFERENCES accounts(account_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (created_by) REFERENCES users(user_id) ON DELETE RESTRICT ON UPDATE CASCADE
);

CREATE TABLE IF NOT EXISTS deals (
    deal_id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL,
    lead_id INTEGER,
    deal_name TEXT NOT NULL,
    stage TEXT NOT NULL DEFAULT 'Quotations' CHECK (
        stage IN ('Quotations', 'Negotiation', 'Final Agreement', 'Deal Closed')
    ),
    win_probability INTEGER NOT NULL DEFAULT 50 CHECK (win_probability BETWEEN 0 AND 100),
    amount REAL NOT NULL DEFAULT 0.0 CHECK (amount >= 0.0),
    currency TEXT NOT NULL DEFAULT 'USD' CHECK (currency IN ('USD', 'EUR', 'INR', 'AED')),
    service_line TEXT NOT NULL DEFAULT 'PMS' CHECK (
        service_line IN ('PMS', 'INVENTORY', 'DRYDOCK', 'KPO')
    ),
    created_by INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (account_id) REFERENCES accounts(account_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (lead_id) REFERENCES leads(lead_id) ON DELETE SET NULL ON UPDATE CASCADE,
    FOREIGN KEY (created_by) REFERENCES users(user_id) ON DELETE RESTRICT ON UPDATE CASCADE
);

CREATE TABLE IF NOT EXISTS quotes (
    quote_id INTEGER PRIMARY KEY AUTOINCREMENT,
    deal_id INTEGER NOT NULL,
    account_id INTEGER NOT NULL,
    quote_code TEXT NOT NULL UNIQUE,
    version_no INTEGER NOT NULL DEFAULT 1 CHECK (version_no >= 1),
    amount REAL NOT NULL DEFAULT 0.0 CHECK (amount >= 0.0),
    currency TEXT NOT NULL DEFAULT 'USD' CHECK (currency IN ('USD', 'EUR', 'INR', 'AED')),
    approval_status TEXT NOT NULL DEFAULT 'Pending Approval' CHECK (
        approval_status IN ('Pending Approval', 'Approved', 'Rejected')
    ),
    scope_summary TEXT NOT NULL DEFAULT '',
    created_by INTEGER NOT NULL,
    approved_by INTEGER,
    approved_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (deal_id) REFERENCES deals(deal_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (account_id) REFERENCES accounts(account_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (created_by) REFERENCES users(user_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (approved_by) REFERENCES users(user_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CHECK (approved_by IS NULL OR approved_by <> created_by)
);

CREATE TABLE IF NOT EXISTS projects (
    project_id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL,
    deal_id INTEGER NOT NULL,
    quote_id INTEGER NOT NULL,
    project_code TEXT NOT NULL UNIQUE,
    project_name TEXT NOT NULL,
    service_line TEXT NOT NULL CHECK (
        service_line IN ('PMS', 'INVENTORY', 'DRYDOCK', 'KPO')
    ),
    contract_value REAL NOT NULL DEFAULT 0.0 CHECK (contract_value >= 0.0),
    currency TEXT NOT NULL DEFAULT 'USD' CHECK (currency IN ('USD', 'EUR', 'INR', 'AED')),
    start_clearance_status TEXT NOT NULL DEFAULT 'Pending Approval' CHECK (
        start_clearance_status IN ('Pending Approval', 'Approved', 'Rejected')
    ),
    delivery_status TEXT NOT NULL DEFAULT 'Awaiting Clearance' CHECK (
        delivery_status IN (
            'Awaiting Clearance',
            'In Execution',
            'QA Review',
            'Delivered',
            'Closed'
        )
    ),
    created_by INTEGER NOT NULL,
    approved_by INTEGER,
    approved_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (account_id) REFERENCES accounts(account_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (deal_id) REFERENCES deals(deal_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (quote_id) REFERENCES quotes(quote_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (created_by) REFERENCES users(user_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (approved_by) REFERENCES users(user_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CHECK (approved_by IS NULL OR approved_by <> created_by)
);

CREATE TABLE IF NOT EXISTS change_orders (
    change_order_id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    account_id INTEGER NOT NULL,
    co_code TEXT NOT NULL UNIQUE,
    scope_title TEXT NOT NULL,
    extra_amount REAL NOT NULL DEFAULT 0.0 CHECK (extra_amount >= 0.0),
    currency TEXT NOT NULL DEFAULT 'USD' CHECK (currency IN ('USD', 'EUR', 'INR', 'AED')),
    approval_status TEXT NOT NULL DEFAULT 'Pending Approval' CHECK (
        approval_status IN ('Pending Approval', 'Approved', 'Rejected')
    ),
    created_by INTEGER NOT NULL,
    approved_by INTEGER,
    approved_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (account_id) REFERENCES accounts(account_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (created_by) REFERENCES users(user_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (approved_by) REFERENCES users(user_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CHECK (approved_by IS NULL OR approved_by <> created_by)
);

CREATE TABLE IF NOT EXISTS qa_releases (
    qa_release_id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    change_order_id INTEGER,
    release_tag TEXT NOT NULL UNIQUE,
    critical_defects INTEGER NOT NULL DEFAULT 0 CHECK (critical_defects >= 0),
    verification_notes TEXT NOT NULL DEFAULT '',
    release_status TEXT NOT NULL DEFAULT 'Pending Approval' CHECK (
        release_status IN ('Pending Approval', 'Approved', 'Rejected')
    ),
    created_by INTEGER NOT NULL,
    approved_by INTEGER,
    approved_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (change_order_id) REFERENCES change_orders(change_order_id) ON DELETE SET NULL ON UPDATE CASCADE,
    FOREIGN KEY (created_by) REFERENCES users(user_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (approved_by) REFERENCES users(user_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CHECK (approved_by IS NULL OR approved_by <> created_by)
);

CREATE TABLE IF NOT EXISTS invoices (
    invoice_id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    account_id INTEGER NOT NULL,
    quote_id INTEGER,
    invoice_code TEXT NOT NULL UNIQUE,
    milestone_label TEXT NOT NULL,
    amount REAL NOT NULL DEFAULT 0.0 CHECK (amount >= 0.0),
    currency TEXT NOT NULL DEFAULT 'USD' CHECK (currency IN ('USD', 'EUR', 'INR', 'AED')),
    billing_status TEXT NOT NULL DEFAULT 'Pending Approval' CHECK (
        billing_status IN (
            'Pending Approval',
            'Approved for Billing',
            'Issued',
            'Paid',
            'Rejected'
        )
    ),
    due_date TEXT NOT NULL,
    created_by INTEGER NOT NULL,
    approved_by INTEGER,
    approved_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (account_id) REFERENCES accounts(account_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (quote_id) REFERENCES quotes(quote_id) ON DELETE SET NULL ON UPDATE CASCADE,
    FOREIGN KEY (created_by) REFERENCES users(user_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (approved_by) REFERENCES users(user_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CHECK (approved_by IS NULL OR approved_by <> created_by)
);

CREATE TABLE IF NOT EXISTS operational_gates (
    gate_record_id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER NOT NULL,
    deal_id INTEGER,
    quote_id INTEGER,
    project_id INTEGER,
    stage_name TEXT NOT NULL CHECK (
        stage_name IN (
            'Quotation Approval',
            'Order & Commercial Sign-Off',
            'Project Start Clearance',
            'Extra Scope Change Approval',
            'QA Verification & Delivery Release',
            'Milestone Invoice Approval',
            'Project Closure Sign-Off'
        )
    ),
    workflow_status TEXT NOT NULL DEFAULT 'Pending Approval' CHECK (
        workflow_status IN ('Pending Approval', 'Approved', 'Rejected')
    ),
    priority TEXT NOT NULL DEFAULT 'Standard' CHECK (
        priority IN ('Standard', 'High', 'Critical')
    ),
    notes TEXT NOT NULL DEFAULT '',
    submitted_by INTEGER NOT NULL,
    approved_by INTEGER,
    approved_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (account_id) REFERENCES accounts(account_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (deal_id) REFERENCES deals(deal_id) ON DELETE SET NULL ON UPDATE CASCADE,
    FOREIGN KEY (quote_id) REFERENCES quotes(quote_id) ON DELETE SET NULL ON UPDATE CASCADE,
    FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE SET NULL ON UPDATE CASCADE,
    FOREIGN KEY (submitted_by) REFERENCES users(user_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (approved_by) REFERENCES users(user_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    CHECK (approved_by IS NULL OR approved_by <> submitted_by)
);

CREATE TABLE IF NOT EXISTS governance_items (
    governance_id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id INTEGER,
    project_id INTEGER,
    category TEXT NOT NULL CHECK (
        category IN ('Exception / Waiver', 'Control Test', 'WMM Action')
    ),
    control_area TEXT NOT NULL,
    baseline_controls INTEGER NOT NULL DEFAULT 102 CHECK (baseline_controls > 0),
    status TEXT NOT NULL DEFAULT 'Open' CHECK (
        status IN ('Open', 'In Review', 'Approved', 'Closed', 'Rejected')
    ),
    target_date TEXT NOT NULL,
    summary TEXT NOT NULL DEFAULT '',
    owner_id INTEGER NOT NULL,
    approved_by INTEGER,
    approved_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (account_id) REFERENCES accounts(account_id) ON DELETE SET NULL ON UPDATE CASCADE,
    FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE SET NULL ON UPDATE CASCADE,
    FOREIGN KEY (owner_id) REFERENCES users(user_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    FOREIGN KEY (approved_by) REFERENCES users(user_id) ON DELETE RESTRICT ON UPDATE CASCADE
);

CREATE TABLE IF NOT EXISTS audit_trail (
    audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
    utc_timestamp TEXT NOT NULL,
    actor_id INTEGER NOT NULL,
    action TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id INTEGER,
    reference TEXT NOT NULL,
    details TEXT NOT NULL,
    FOREIGN KEY (actor_id) REFERENCES users(user_id) ON DELETE RESTRICT ON UPDATE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_leads_account_id ON leads(account_id);
CREATE INDEX IF NOT EXISTS idx_deals_account_id ON deals(account_id);
CREATE INDEX IF NOT EXISTS idx_deals_lead_id ON deals(lead_id);
CREATE INDEX IF NOT EXISTS idx_quotes_deal_id ON quotes(deal_id);
CREATE INDEX IF NOT EXISTS idx_quotes_account_id ON quotes(account_id);
CREATE INDEX IF NOT EXISTS idx_projects_quote_id ON projects(quote_id);
CREATE INDEX IF NOT EXISTS idx_projects_deal_id ON projects(deal_id);
CREATE INDEX IF NOT EXISTS idx_projects_account_id ON projects(account_id);
CREATE INDEX IF NOT EXISTS idx_change_orders_project_id ON change_orders(project_id);
CREATE INDEX IF NOT EXISTS idx_qa_releases_project_id ON qa_releases(project_id);
CREATE INDEX IF NOT EXISTS idx_invoices_project_id ON invoices(project_id);
CREATE INDEX IF NOT EXISTS idx_operational_gates_account_id ON operational_gates(account_id);
CREATE INDEX IF NOT EXISTS idx_governance_account_id ON governance_items(account_id);
CREATE INDEX IF NOT EXISTS idx_governance_project_id ON governance_items(project_id);
CREATE INDEX IF NOT EXISTS idx_audit_trail_actor_id ON audit_trail(actor_id);
"""


def seed_database(db_path: str = DB_PATH) -> Dict[str, int]:
    """
    Create normalized schema if absent, clear any pre-existing domain/audit
    rows so all operational tables stay empty, and seed ONLY syed.gm and akshay.agm.
    """
    conn = get_db_connection(db_path)
    try:
        conn.executescript(SCHEMA_SQL)
        now_iso = utc_now_iso()

        # Clear any pre-existing domain and audit records in FK-safe order
        for tbl in (
            "audit_trail",
            "governance_items",
            "operational_gates",
            "invoices",
            "qa_releases",
            "change_orders",
            "projects",
            "quotes",
            "deals",
            "leads",
            "accounts",
        ):
            conn.execute(f"DELETE FROM {tbl}")

        # Seed ONLY Syed (syed.gm) and Akshay (akshay.agm)
        for u in AUTHORIZED_USERS:
            existing = conn.execute(
                "SELECT user_id FROM users WHERE username = ?", (u["username"],)
            ).fetchone()
            if existing:
                user_id = int(existing["user_id"])
            else:
                cur = conn.execute(
                    """
                    INSERT INTO users (
                        username, password_hash, full_name, role_title,
                        access_level, is_active, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, 1, ?, ?)
                    """,
                    (
                        u["username"],
                        hash_password(u["default_password"]),
                        u["full_name"],
                        u["role_title"],
                        u["access_level"],
                        now_iso,
                        now_iso,
                    ),
                )
                user_id = int(cur.lastrowid)

            conn.execute(
                """
                INSERT OR IGNORE INTO user_preferences (user_id, theme_key, updated_at)
                VALUES (?, 'theme-obsidian', ?)
                """,
                (user_id, now_iso),
            )

        # Purge any accidental non-authorized user accounts if ever present
        conn.execute(
            "DELETE FROM users WHERE username NOT IN ('syed.gm', 'akshay.agm')"
        )

        conn.commit()
        return {
            "users": conn.execute("SELECT COUNT(*) FROM users").fetchone()[0],
            "accounts": conn.execute("SELECT COUNT(*) FROM accounts").fetchone()[0],
            "leads": conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0],
            "deals": conn.execute("SELECT COUNT(*) FROM deals").fetchone()[0],
            "quotes": conn.execute("SELECT COUNT(*) FROM quotes").fetchone()[0],
            "projects": conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0],
            "change_orders": conn.execute("SELECT COUNT(*) FROM change_orders").fetchone()[0],
            "qa_releases": conn.execute("SELECT COUNT(*) FROM qa_releases").fetchone()[0],
            "invoices": conn.execute("SELECT COUNT(*) FROM invoices").fetchone()[0],
            "operational_gates": conn.execute("SELECT COUNT(*) FROM operational_gates").fetchone()[0],
            "governance_items": conn.execute("SELECT COUNT(*) FROM governance_items").fetchone()[0],
            "audit_trail": conn.execute("SELECT COUNT(*) FROM audit_trail").fetchone()[0],
        }
    finally:
        conn.close()


if __name__ == "__main__":
    counts = seed_database()
    print("HEIMDALL OMS database seeded:", counts)
