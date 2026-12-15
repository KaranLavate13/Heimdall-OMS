"""
HEIMDALL OMS — Operational Gates, Maritime Projects, Change Orders, QA, Finance,
Governance, Write-Only Audit Trail & FK-Linked Excel (.xlsx) Export Builders
Organization: Valad Infotech (Valad_Systems_and_Processes_V2.1)
Tagline: THE GUARDIAN THAT SEES ALL
"""

from __future__ import annotations

import sqlite3
from typing import Any, Dict, List, Optional, Sequence, Tuple

from config import (
    CONTROL_BASELINE_COUNT,
    CURRENCIES,
    GOVERNANCE_CATEGORIES,
    GOVERNANCE_STATUSES,
    INVOICE_BILLING_STATUSES,
    OPERATIONAL_GATE_STAGES,
    PRIORITIES,
    PROJECT_DELIVERY_STATUSES,
    SERVICE_LINES,
    add_months_iso,
    build_xlsx_bytes,
    get_db_connection,
    log_audit,
    rows_to_dicts,
    today_iso,
    utc_now_iso,
)
from sales import (
    ConflictError,
    PermissionError,
    ValidationError,
    _ensure_account_exists,
    _ensure_deal_exists,
    _fetch_user_name,
    _parse_non_negative_int,
    _parse_optional_int,
    _parse_positive_float,
    _require_non_empty,
    _validate_choice,
    list_quotes,
)


def _ensure_project_exists(conn: sqlite3.Connection, project_id: int) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM projects WHERE project_id = ?", (project_id,)
    ).fetchone()
    if not row:
        raise ValidationError(f"Project ID {project_id} does not exist.")
    return row


def _ensure_quote_exists(conn: sqlite3.Connection, quote_id: int) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM quotes WHERE quote_id = ?", (quote_id,)
    ).fetchone()
    if not row:
        raise ValidationError(f"Quote ID {quote_id} does not exist.")
    return row


# ==============================================================================
# 1. OPERATIONAL GATE PIPELINE (HOME & DASHBOARDS)
# ==============================================================================


def list_gate_records(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT g.*,
               a.company_name,
               d.deal_name,
               q.quote_code,
               p.project_code,
               p.project_name,
               u_sub.full_name AS submitted_by_name,
               u_sub.username AS submitted_by_username,
               u_app.full_name AS approved_by_name,
               u_app.username AS approved_by_username
        FROM operational_gates g
        JOIN accounts a ON a.account_id = g.account_id
        LEFT JOIN deals d ON d.deal_id = g.deal_id
        LEFT JOIN quotes q ON q.quote_id = g.quote_id
        LEFT JOIN projects p ON p.project_id = g.project_id
        JOIN users u_sub ON u_sub.user_id = g.submitted_by
        LEFT JOIN users u_app ON u_app.user_id = g.approved_by
        ORDER BY g.gate_record_id DESC
        """
    ).fetchall()
    return rows_to_dicts(rows)


def create_gate_record(
    conn: sqlite3.Connection, actor_id: int, payload: Dict[str, Any]
) -> Dict[str, Any]:
    account_id = _parse_optional_int(payload.get("account_id"), "Account ID")
    if account_id is None:
        raise ValidationError("Account ID is required for an operational gate entry.")
    acc = _ensure_account_exists(conn, account_id)

    deal_id = _parse_optional_int(payload.get("deal_id"), "Deal ID")
    if deal_id is not None:
        _ensure_deal_exists(conn, deal_id)

    quote_id = _parse_optional_int(payload.get("quote_id"), "Quote ID")
    if quote_id is not None:
        _ensure_quote_exists(conn, quote_id)

    project_id = _parse_optional_int(payload.get("project_id"), "Project ID")
    if project_id is not None:
        _ensure_project_exists(conn, project_id)

    stage_name = _validate_choice(
        payload.get("stage_name") or payload.get("stage"),
        OPERATIONAL_GATE_STAGES,
        "Operational Stage",
    )
    priority = _validate_choice(
        payload.get("priority"), PRIORITIES, "Priority", default="Standard"
    )
    notes = str(payload.get("notes") or "").strip()
    now_iso = utc_now_iso()

    cur = conn.execute(
        """
        INSERT INTO operational_gates (
            account_id, deal_id, quote_id, project_id, stage_name,
            workflow_status, priority, notes, submitted_by, approved_by,
            approved_at, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, 'Pending Approval', ?, ?, ?, NULL, NULL, ?, ?)
        """,
        (
            int(acc["account_id"]),
            deal_id,
            quote_id,
            project_id,
            stage_name,
            priority,
            notes,
            actor_id,
            now_iso,
            now_iso,
        ),
    )
    gate_id = int(cur.lastrowid)
    log_audit(
        conn=conn,
        actor_id=actor_id,
        action="CREATE_GATE_RECORD",
        entity_type="operational_gate",
        entity_id=gate_id,
        reference=f"GATE-{gate_id}",
        details=(
            f"Submitted operational gate '{stage_name}' (priority={priority}) "
            f"for account #{acc['account_id']}"
        ),
    )
    conn.commit()
    return dict(
        conn.execute(
            "SELECT * FROM operational_gates WHERE gate_record_id = ?", (gate_id,)
        ).fetchone()
    )


def decide_gate_record(
    conn: sqlite3.Connection, checker_id: int, gate_record_id: int, decision: str
) -> Dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM operational_gates WHERE gate_record_id = ?", (gate_record_id,)
    ).fetchone()
    if not row:
        raise ValidationError(f"Gate record #{gate_record_id} does not exist.")
    if int(row["submitted_by"]) == int(checker_id):
        raise PermissionError(
            "Maker-checker rule violation: you cannot approve or reject a gate record you submitted."
        )

    status_val = "Approved" if decision.strip().lower() == "approve" else "Rejected"
    now_iso = utc_now_iso()

    conn.execute(
        """
        UPDATE operational_gates
        SET workflow_status = ?, approved_by = ?, approved_at = ?, updated_at = ?
        WHERE gate_record_id = ?
        """,
        (status_val, checker_id, now_iso, now_iso, gate_record_id),
    )
    log_audit(
        conn=conn,
        actor_id=checker_id,
        action=f"GATE_{status_val.upper()}",
        entity_type="operational_gate",
        entity_id=gate_record_id,
        reference=f"GATE-{gate_record_id}",
        details=(
            f"Gate '{row['stage_name']}' marked {status_val} "
            f"by {_fetch_user_name(conn, checker_id)}"
        ),
    )
    conn.commit()
    return dict(
        conn.execute(
            "SELECT * FROM operational_gates WHERE gate_record_id = ?", (gate_record_id,)
        ).fetchone()
    )


# ==============================================================================
# 2. MARITIME PROJECTS & EXECUTION (PMS, INVENTORY, DRYDOCK, KPO)
# ==============================================================================


def list_projects(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT p.*,
               a.company_name,
               d.deal_name,
               q.quote_code,
               u_mk.full_name AS created_by_name,
               u_mk.username AS created_by_username,
               u_ck.full_name AS approved_by_name,
               u_ck.username AS approved_by_username
        FROM projects p
        JOIN accounts a ON a.account_id = p.account_id
        JOIN deals d ON d.deal_id = p.deal_id
        JOIN quotes q ON q.quote_id = p.quote_id
        JOIN users u_mk ON u_mk.user_id = p.created_by
        LEFT JOIN users u_ck ON u_ck.user_id = p.approved_by
        ORDER BY p.project_id DESC
        """
    ).fetchall()
    return rows_to_dicts(rows)


def create_project(
    conn: sqlite3.Connection, actor_id: int, payload: Dict[str, Any]
) -> Dict[str, Any]:
    quote_id = _parse_optional_int(payload.get("quote_id"), "Quote ID")
    if quote_id is None:
        raise ValidationError("Quote ID is required to initiate a project.")
    quote = _ensure_quote_exists(conn, quote_id)

    deal_id = _parse_optional_int(payload.get("deal_id"), "Deal ID") or int(quote["deal_id"])
    deal = _ensure_deal_exists(conn, deal_id)
    if int(deal["deal_id"]) != int(quote["deal_id"]):
        raise ValidationError("Quote does not belong to the selected deal.")

    account_id = _parse_optional_int(payload.get("account_id"), "Account ID") or int(
        quote["account_id"]
    )
    _ensure_account_exists(conn, account_id)

    project_name = _require_non_empty(
        payload.get("project_name") or payload.get("name"), "Project Name"
    )
    service_line = _validate_choice(
        payload.get("service_line"),
        SERVICE_LINES,
        "Service Line",
        default=str(deal["service_line"]),
    )
    contract_value = _parse_positive_float(
        payload.get("contract_value", quote["amount"]),
        "Contract Value",
        allow_zero=True,
    )
    currency = _validate_choice(
        payload.get("currency"),
        CURRENCIES,
        "Currency",
        default=str(quote["currency"]),
    )

    raw_code = str(payload.get("project_code") or "").strip()
    project_code = raw_code or f"PRJ-{service_line}-Q{quote_id}"
    if conn.execute(
        "SELECT project_id FROM projects WHERE project_code = ?", (project_code,)
    ).fetchone():
        project_code = f"{project_code}-{quote_id}"

    now_iso = utc_now_iso()
    cur = conn.execute(
        """
        INSERT INTO projects (
            account_id, deal_id, quote_id, project_code, project_name,
            service_line, contract_value, currency, start_clearance_status,
            delivery_status, created_by, approved_by, approved_at,
            created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Pending Approval', 'Awaiting Clearance',
                ?, NULL, NULL, ?, ?)
        """,
        (
            account_id,
            deal_id,
            quote_id,
            project_code,
            project_name,
            service_line,
            contract_value,
            currency,
            actor_id,
            now_iso,
            now_iso,
        ),
    )
    project_id = int(cur.lastrowid)
    log_audit(
        conn=conn,
        actor_id=actor_id,
        action="CREATE_PROJECT",
        entity_type="project",
        entity_id=project_id,
        reference=project_code,
        details=(
            f"Created {service_line} project '{project_name}' "
            f"(account_id={account_id}, deal_id={deal_id}, quote_id={quote_id})"
        ),
    )
    conn.commit()
    return dict(
        conn.execute("SELECT * FROM projects WHERE project_id = ?", (project_id,)).fetchone()
    )


def decide_project_clearance(
    conn: sqlite3.Connection, checker_id: int, project_id: int, decision: str
) -> Dict[str, Any]:
    row = _ensure_project_exists(conn, project_id)
    if int(row["created_by"]) == int(checker_id):
        raise PermissionError(
            "Maker-checker rule violation: you cannot approve or reject start clearance for your own project."
        )

    approved = decision.strip().lower() == "approve"
    clearance_val = "Approved" if approved else "Rejected"
    delivery_val = "In Execution" if approved else "Awaiting Clearance"
    now_iso = utc_now_iso()

    conn.execute(
        """
        UPDATE projects
        SET start_clearance_status = ?, delivery_status = ?,
            approved_by = ?, approved_at = ?, updated_at = ?
        WHERE project_id = ?
        """,
        (clearance_val, delivery_val, checker_id, now_iso, now_iso, project_id),
    )
    log_audit(
        conn=conn,
        actor_id=checker_id,
        action=f"PROJECT_CLEARANCE_{clearance_val.upper()}",
        entity_type="project",
        entity_id=project_id,
        reference=str(row["project_code"]),
        details=(
            f"Start clearance for '{row['project_name']}' set to {clearance_val} "
            f"by {_fetch_user_name(conn, checker_id)}"
        ),
    )
    conn.commit()
    return dict(
        conn.execute("SELECT * FROM projects WHERE project_id = ?", (project_id,)).fetchone()
    )


def update_project_delivery_status(
    conn: sqlite3.Connection, actor_id: int, project_id: int, payload: Dict[str, Any]
) -> Dict[str, Any]:
    row = _ensure_project_exists(conn, project_id)
    new_status = _validate_choice(
        payload.get("delivery_status"), PROJECT_DELIVERY_STATUSES, "Delivery Status"
    )
    if new_status != "Awaiting Clearance" and row["start_clearance_status"] != "Approved":
        raise ConflictError(
            "Project start clearance must be Approved before advancing execution status."
        )

    now_iso = utc_now_iso()
    conn.execute(
        """
        UPDATE projects
        SET delivery_status = ?, updated_at = ?
        WHERE project_id = ?
        """,
        (new_status, now_iso, project_id),
    )
    log_audit(
        conn=conn,
        actor_id=actor_id,
        action="UPDATE_PROJECT_STATUS",
        entity_type="project",
        entity_id=project_id,
        reference=str(row["project_code"]),
        details=f"Updated project '{row['project_name']}' status to '{new_status}'",
    )
    conn.commit()
    return dict(
        conn.execute("SELECT * FROM projects WHERE project_id = ?", (project_id,)).fetchone()
    )


# ==============================================================================
# 3. CHANGE ORDERS & QA RELEASES (CRITICAL DEFECT GATE)
# ==============================================================================


def list_change_orders(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT c.*,
               p.project_code,
               p.project_name,
               a.company_name,
               u_mk.full_name AS created_by_name,
               u_mk.username AS created_by_username,
               u_ck.full_name AS approved_by_name,
               u_ck.username AS approved_by_username
        FROM change_orders c
        JOIN projects p ON p.project_id = c.project_id
        JOIN accounts a ON a.account_id = c.account_id
        JOIN users u_mk ON u_mk.user_id = c.created_by
        LEFT JOIN users u_ck ON u_ck.user_id = c.approved_by
        ORDER BY c.change_order_id DESC
        """
    ).fetchall()
    return rows_to_dicts(rows)


def create_change_order(
    conn: sqlite3.Connection, actor_id: int, payload: Dict[str, Any]
) -> Dict[str, Any]:
    project_id = _parse_optional_int(payload.get("project_id"), "Project ID")
    if project_id is None:
        raise ValidationError("Project ID is required for a change order.")
    proj = _ensure_project_exists(conn, project_id)
    account_id = int(proj["account_id"])

    scope_title = _require_non_empty(
        payload.get("scope_title") or payload.get("title"), "Change Scope Title"
    )
    extra_amount = _parse_positive_float(
        payload.get("extra_amount", 0.0), "Extra Scope Amount", allow_zero=True
    )
    currency = _validate_choice(
        payload.get("currency"),
        CURRENCIES,
        "Currency",
        default=str(proj["currency"]),
    )

    raw_code = str(payload.get("co_code") or "").strip()
    co_code = raw_code or f"CO-P{project_id}-{int(utc_now_iso()[-7:-1].replace(':', ''))}"
    if conn.execute(
        "SELECT change_order_id FROM change_orders WHERE co_code = ?", (co_code,)
    ).fetchone():
        co_code = f"CO-P{project_id}-{_parse_non_negative_int(utc_now_iso()[-5:-1].replace(':',''), 'seq')}"

    now_iso = utc_now_iso()
    cur = conn.execute(
        """
        INSERT INTO change_orders (
            project_id, account_id, co_code, scope_title, extra_amount,
            currency, approval_status, created_by, approved_by,
            approved_at, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, 'Pending Approval', ?, NULL, NULL, ?, ?)
        """,
        (
            project_id,
            account_id,
            co_code,
            scope_title,
            extra_amount,
            currency,
            actor_id,
            now_iso,
            now_iso,
        ),
    )
    co_id = int(cur.lastrowid)
    log_audit(
        conn=conn,
        actor_id=actor_id,
        action="CREATE_CHANGE_ORDER",
        entity_type="change_order",
        entity_id=co_id,
        reference=co_code,
        details=(
            f"Created change order '{scope_title}' (+{currency} {extra_amount:,.2f}) "
            f"on project #{project_id}"
        ),
    )
    conn.commit()
    return dict(
        conn.execute(
            "SELECT * FROM change_orders WHERE change_order_id = ?", (co_id,)
        ).fetchone()
    )


def decide_change_order(
    conn: sqlite3.Connection, checker_id: int, change_order_id: int, decision: str
) -> Dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM change_orders WHERE change_order_id = ?", (change_order_id,)
    ).fetchone()
    if not row:
        raise ValidationError(f"Change Order #{change_order_id} does not exist.")
    if int(row["created_by"]) == int(checker_id):
        raise PermissionError(
            "Maker-checker rule violation: you cannot approve or reject your own change order."
        )

    approved = decision.strip().lower() == "approve"
    status_val = "Approved" if approved else "Rejected"
    now_iso = utc_now_iso()

    conn.execute(
        """
        UPDATE change_orders
        SET approval_status = ?, approved_by = ?, approved_at = ?, updated_at = ?
        WHERE change_order_id = ?
        """,
        (status_val, checker_id, now_iso, now_iso, change_order_id),
    )
    if approved:
        conn.execute(
            """
            UPDATE projects
            SET contract_value = ROUND(contract_value + ?, 2), updated_at = ?
            WHERE project_id = ?
            """,
            (float(row["extra_amount"] or 0.0), now_iso, int(row["project_id"])),
        )

    log_audit(
        conn=conn,
        actor_id=checker_id,
        action=f"CHANGE_ORDER_{status_val.upper()}",
        entity_type="change_order",
        entity_id=change_order_id,
        reference=str(row["co_code"]),
        details=(
            f"Change order {row['co_code']} marked {status_val} "
            f"by {_fetch_user_name(conn, checker_id)}"
        ),
    )
    conn.commit()
    return dict(
        conn.execute(
            "SELECT * FROM change_orders WHERE change_order_id = ?", (change_order_id,)
        ).fetchone()
    )


def list_qa_releases(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT q.*,
               p.project_code,
               p.project_name,
               p.account_id,
               a.company_name,
               c.co_code,
               u_mk.full_name AS created_by_name,
               u_mk.username AS created_by_username,
               u_ck.full_name AS approved_by_name,
               u_ck.username AS approved_by_username
        FROM qa_releases q
        JOIN projects p ON p.project_id = q.project_id
        JOIN accounts a ON a.account_id = p.account_id
        LEFT JOIN change_orders c ON c.change_order_id = q.change_order_id
        JOIN users u_mk ON u_mk.user_id = q.created_by
        LEFT JOIN users u_ck ON u_ck.user_id = q.approved_by
        ORDER BY q.qa_release_id DESC
        """
    ).fetchall()
    return rows_to_dicts(rows)


def create_qa_release(
    conn: sqlite3.Connection, actor_id: int, payload: Dict[str, Any]
) -> Dict[str, Any]:
    project_id = _parse_optional_int(payload.get("project_id"), "Project ID")
    if project_id is None:
        raise ValidationError("Project ID is required for a QA release.")
    _ensure_project_exists(conn, project_id)

    change_order_id = _parse_optional_int(
        payload.get("change_order_id"), "Change Order ID"
    )
    if change_order_id is not None:
        co = conn.execute(
            "SELECT change_order_id, project_id FROM change_orders WHERE change_order_id = ?",
            (change_order_id,),
        ).fetchone()
        if not co:
            raise ValidationError(f"Change Order #{change_order_id} does not exist.")
        if int(co["project_id"]) != project_id:
            raise ValidationError("Change order belongs to a different project.")

    release_tag = _require_non_empty(
        payload.get("release_tag") or payload.get("tag"), "Release Tag"
    )
    critical_defects = _parse_non_negative_int(
        payload.get("critical_defects", 0), "Critical Defects"
    )
    verification_notes = str(payload.get("verification_notes") or "").strip()

    if conn.execute(
        "SELECT qa_release_id FROM qa_releases WHERE release_tag = ?", (release_tag,)
    ).fetchone():
        raise ConflictError(f"QA release tag '{release_tag}' already exists.")

    now_iso = utc_now_iso()
    cur = conn.execute(
        """
        INSERT INTO qa_releases (
            project_id, change_order_id, release_tag, critical_defects,
            verification_notes, release_status, created_by, approved_by,
            approved_at, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, 'Pending Approval', ?, NULL, NULL, ?, ?)
        """,
        (
            project_id,
            change_order_id,
            release_tag,
            critical_defects,
            verification_notes,
            actor_id,
            now_iso,
            now_iso,
        ),
    )
    qa_id = int(cur.lastrowid)
    log_audit(
        conn=conn,
        actor_id=actor_id,
        action="CREATE_QA_RELEASE",
        entity_type="qa_release",
        entity_id=qa_id,
        reference=release_tag,
        details=(
            f"Submitted QA release '{release_tag}' for project #{project_id} "
            f"(critical_defects={critical_defects})"
        ),
    )
    conn.commit()
    return dict(
        conn.execute(
            "SELECT * FROM qa_releases WHERE qa_release_id = ?", (qa_id,)
        ).fetchone()
    )


def decide_qa_release(
    conn: sqlite3.Connection, checker_id: int, qa_release_id: int, decision: str
) -> Dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM qa_releases WHERE qa_release_id = ?", (qa_release_id,)
    ).fetchone()
    if not row:
        raise ValidationError(f"QA Release #{qa_release_id} does not exist.")
    if int(row["created_by"]) == int(checker_id):
        raise PermissionError(
            "Maker-checker rule violation: you cannot sign off on a QA release you submitted."
        )

    approved = decision.strip().lower() == "approve"
    if approved and int(row["critical_defects"] or 0) > 0:
        raise ConflictError(
            f"Cannot approve QA release '{row['release_tag']}': "
            f"{row['critical_defects']} unresolved critical defect(s) remain."
        )

    status_val = "Approved" if approved else "Rejected"
    now_iso = utc_now_iso()

    conn.execute(
        """
        UPDATE qa_releases
        SET release_status = ?, approved_by = ?, approved_at = ?, updated_at = ?
        WHERE qa_release_id = ?
        """,
        (status_val, checker_id, now_iso, now_iso, qa_release_id),
    )
    if approved:
        conn.execute(
            """
            UPDATE projects
            SET delivery_status = 'Delivered', updated_at = ?
            WHERE project_id = ?
            """,
            (now_iso, int(row["project_id"])),
        )

    log_audit(
        conn=conn,
        actor_id=checker_id,
        action=f"QA_RELEASE_{status_val.upper()}",
        entity_type="qa_release",
        entity_id=qa_release_id,
        reference=str(row["release_tag"]),
        details=(
            f"QA release '{row['release_tag']}' marked {status_val} "
            f"by {_fetch_user_name(conn, checker_id)}"
        ),
    )
    conn.commit()
    return dict(
        conn.execute(
            "SELECT * FROM qa_releases WHERE qa_release_id = ?", (qa_release_id,)
        ).fetchone()
    )


# ==============================================================================
# 4. INVOICING & FINANCE
# ==============================================================================


def list_invoices(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT i.*,
               p.project_code,
               p.project_name,
               a.company_name,
               q.quote_code,
               u_mk.full_name AS created_by_name,
               u_mk.username AS created_by_username,
               u_ck.full_name AS approved_by_name,
               u_ck.username AS approved_by_username
        FROM invoices i
        JOIN projects p ON p.project_id = i.project_id
        JOIN accounts a ON a.account_id = i.account_id
        LEFT JOIN quotes q ON q.quote_id = i.quote_id
        JOIN users u_mk ON u_mk.user_id = i.created_by
        LEFT JOIN users u_ck ON u_ck.user_id = i.approved_by
        ORDER BY i.invoice_id DESC
        """
    ).fetchall()
    return rows_to_dicts(rows)


def create_invoice(
    conn: sqlite3.Connection, actor_id: int, payload: Dict[str, Any]
) -> Dict[str, Any]:
    project_id = _parse_optional_int(payload.get("project_id"), "Project ID")
    if project_id is None:
        raise ValidationError("Project ID is required for an invoice.")
    proj = _ensure_project_exists(conn, project_id)
    account_id = int(proj["account_id"])
    quote_id = _parse_optional_int(payload.get("quote_id"), "Quote ID") or int(
        proj["quote_id"]
    )
    _ensure_quote_exists(conn, quote_id)

    milestone_label = _require_non_empty(
        payload.get("milestone_label") or payload.get("milestone"), "Milestone"
    )
    amount = _parse_positive_float(
        payload.get("amount"), "Invoice Amount", allow_zero=False
    )
    currency = _validate_choice(
        payload.get("currency"),
        CURRENCIES,
        "Currency",
        default=str(proj["currency"]),
    )
    due_date = str(payload.get("due_date") or "").strip() or add_months_iso(months=1)

    raw_code = str(payload.get("invoice_code") or "").strip()
    invoice_code = raw_code or f"INV-P{project_id}-{int(utc_now_iso()[-7:-1].replace(':', ''))}"
    if conn.execute(
        "SELECT invoice_id FROM invoices WHERE invoice_code = ?", (invoice_code,)
    ).fetchone():
        invoice_code = f"INV-P{project_id}-{_parse_non_negative_int(utc_now_iso()[-5:-1].replace(':',''), 'seq')}"

    now_iso = utc_now_iso()
    cur = conn.execute(
        """
        INSERT INTO invoices (
            project_id, account_id, quote_id, invoice_code, milestone_label,
            amount, currency, billing_status, due_date, created_by,
            approved_by, approved_at, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, 'Pending Approval', ?, ?, NULL, NULL, ?, ?)
        """,
        (
            project_id,
            account_id,
            quote_id,
            invoice_code,
            milestone_label,
            amount,
            currency,
            due_date,
            actor_id,
            now_iso,
            now_iso,
        ),
    )
    inv_id = int(cur.lastrowid)
    log_audit(
        conn=conn,
        actor_id=actor_id,
        action="CREATE_INVOICE",
        entity_type="invoice",
        entity_id=inv_id,
        reference=invoice_code,
        details=(
            f"Created invoice {invoice_code} ({currency} {amount:,.2f}) for "
            f"milestone '{milestone_label}' on project #{project_id}"
        ),
    )
    conn.commit()
    return dict(
        conn.execute("SELECT * FROM invoices WHERE invoice_id = ?", (inv_id,)).fetchone()
    )


def decide_invoice(
    conn: sqlite3.Connection, checker_id: int, invoice_id: int, decision: str
) -> Dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM invoices WHERE invoice_id = ?", (invoice_id,)
    ).fetchone()
    if not row:
        raise ValidationError(f"Invoice #{invoice_id} does not exist.")
    if int(row["created_by"]) == int(checker_id):
        raise PermissionError(
            "Maker-checker rule violation: you cannot approve or reject an invoice you created."
        )

    approved = decision.strip().lower() == "approve"
    status_val = "Approved for Billing" if approved else "Rejected"
    now_iso = utc_now_iso()

    conn.execute(
        """
        UPDATE invoices
        SET billing_status = ?, approved_by = ?, approved_at = ?, updated_at = ?
        WHERE invoice_id = ?
        """,
        (status_val, checker_id, now_iso, now_iso, invoice_id),
    )
    log_audit(
        conn=conn,
        actor_id=checker_id,
        action=f"INVOICE_{'APPROVED' if approved else 'REJECTED'}",
        entity_type="invoice",
        entity_id=invoice_id,
        reference=str(row["invoice_code"]),
        details=(
            f"Invoice {row['invoice_code']} marked '{status_val}' "
            f"by {_fetch_user_name(conn, checker_id)}"
        ),
    )
    conn.commit()
    return dict(
        conn.execute("SELECT * FROM invoices WHERE invoice_id = ?", (invoice_id,)).fetchone()
    )


# ==============================================================================
# 5. CONTROLS & GOVERNANCE (102-CONTROL BASELINE — NO GOV-* CODES IN UI)
# ==============================================================================


def list_governance_items(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT g.*,
               a.company_name,
               p.project_code,
               p.project_name,
               u_own.full_name AS owner_name,
               u_own.username AS owner_username,
               u_ck.full_name AS approved_by_name,
               u_ck.username AS approved_by_username
        FROM governance_items g
        LEFT JOIN accounts a ON a.account_id = g.account_id
        LEFT JOIN projects p ON p.project_id = g.project_id
        JOIN users u_own ON u_own.user_id = g.owner_id
        LEFT JOIN users u_ck ON u_ck.user_id = g.approved_by
        ORDER BY g.governance_id DESC
        """
    ).fetchall()
    return rows_to_dicts(rows)


def create_governance_item(
    conn: sqlite3.Connection, actor_id: int, payload: Dict[str, Any]
) -> Dict[str, Any]:
    account_id = _parse_optional_int(payload.get("account_id"), "Account ID")
    if account_id is not None:
        _ensure_account_exists(conn, account_id)

    project_id = _parse_optional_int(payload.get("project_id"), "Project ID")
    if project_id is not None:
        _ensure_project_exists(conn, project_id)

    category = _validate_choice(
        payload.get("category"), GOVERNANCE_CATEGORIES, "Governance Category"
    )
    control_area = _require_non_empty(
        payload.get("control_area") or payload.get("area"), "Control Area"
    )
    status = _validate_choice(
        payload.get("status"), GOVERNANCE_STATUSES, "Status", default="Open"
    )
    target_date = str(payload.get("target_date") or "").strip() or today_iso()
    summary = str(payload.get("summary") or "").strip()
    now_iso = utc_now_iso()

    cur = conn.execute(
        """
        INSERT INTO governance_items (
            account_id, project_id, category, control_area,
            baseline_controls, status, target_date, summary,
            owner_id, approved_by, approved_at, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL, ?, ?)
        """,
        (
            account_id,
            project_id,
            category,
            control_area,
            CONTROL_BASELINE_COUNT,
            status,
            target_date,
            summary,
            actor_id,
            now_iso,
            now_iso,
        ),
    )
    gov_id = int(cur.lastrowid)
    log_audit(
        conn=conn,
        actor_id=actor_id,
        action="CREATE_GOVERNANCE_ITEM",
        entity_type="governance_item",
        entity_id=gov_id,
        reference=f"CTRL-{gov_id}",
        details=(
            f"Logged {category} under '{control_area}' "
            f"(baseline={CONTROL_BASELINE_COUNT}, status={status})"
        ),
    )
    conn.commit()
    return dict(
        conn.execute(
            "SELECT * FROM governance_items WHERE governance_id = ?", (gov_id,)
        ).fetchone()
    )


# ==============================================================================
# 6. WRITE-ONLY AUDIT TRAIL & HOME DASHBOARD KPIs
# ==============================================================================


def list_audit_trail(conn: sqlite3.Connection, limit: int = 250) -> List[Dict[str, Any]]:
    safe_limit = max(1, min(int(limit or 250), 1000))
    rows = conn.execute(
        """
        SELECT t.*,
               u.full_name AS actor_name,
               u.username AS actor_username,
               u.role_title AS actor_role
        FROM audit_trail t
        JOIN users u ON u.user_id = t.actor_id
        WHERE UPPER(t.action) NOT IN ('LOGIN', 'LOGOUT', 'AUTH_LOGIN', 'AUTH_LOGOUT')
        ORDER BY t.audit_id DESC
        LIMIT ?
        """,
        (safe_limit,),
    ).fetchall()
    return rows_to_dicts(rows)


def get_home_summary(conn: sqlite3.Connection) -> Dict[str, Any]:
    gates = rows_to_dicts(conn.execute("SELECT * FROM operational_gates").fetchall())
    projects = rows_to_dicts(conn.execute("SELECT * FROM projects").fetchall())
    quotes = rows_to_dicts(conn.execute("SELECT * FROM quotes").fetchall())
    invoices = rows_to_dicts(conn.execute("SELECT * FROM invoices").fetchall())

    pending_gates = len([g for g in gates if g["workflow_status"] == "Pending Approval"])
    approved_gates = len([g for g in gates if g["workflow_status"] == "Approved"])
    active_projects = len(
        [p for p in projects if p["delivery_status"] not in ("Delivered", "Closed")]
    )
    pending_quotes = len([q for q in quotes if q["approval_status"] == "Pending Approval"])
    open_invoices = len([i for i in invoices if i["billing_status"] != "Paid"])

    return {
        "kpis": {
            "total_gates": len(gates),
            "pending_gates": pending_gates,
            "approved_gates": approved_gates,
            "active_projects": active_projects,
            "pending_quotes": pending_quotes,
            "open_invoices": open_invoices,
        }
    }


# ==============================================================================
# 7. FULL WORKBOOK & TAB-SPECIFIC FK-LINKED .XLSX BUILDERS
# ==============================================================================


def _home_sheet_tuple(conn: sqlite3.Connection) -> Tuple[str, Sequence[str], Sequence[Sequence[Any]]]:
    rows = list_gate_records(conn)
    headers = [
        "gate_record_id",
        "account_id",
        "deal_id",
        "quote_id",
        "project_id",
        "submitted_by",
        "approved_by",
        "company_name",
        "stage_name",
        "workflow_status",
        "priority",
        "notes",
        "updated_at",
    ]
    data = [
        [
            r["gate_record_id"],
            r["account_id"],
            r["deal_id"],
            r["quote_id"],
            r["project_id"],
            r["submitted_by"],
            r["approved_by"],
            r["company_name"],
            r["stage_name"],
            r["workflow_status"],
            r["priority"],
            r["notes"],
            r["updated_at"],
        ]
        for r in rows
    ]
    return ("Operational Gates", headers, data)


def _crm_sheet_tuples(
    conn: sqlite3.Connection,
) -> List[Tuple[str, Sequence[str], Sequence[Sequence[Any]]]]:
    accounts = rows_to_dicts(
        conn.execute("SELECT * FROM accounts ORDER BY account_id ASC").fetchall()
    )
    leads = rows_to_dicts(
        conn.execute("SELECT * FROM leads ORDER BY lead_id ASC").fetchall()
    )
    deals = rows_to_dicts(
        conn.execute("SELECT * FROM deals ORDER BY deal_id ASC").fetchall()
    )

    acc_headers = [
        "account_id",
        "created_by",
        "company_name",
        "tier",
        "recheck_date",
        "vessel_fleet_count",
        "flag_state",
        "contact_person",
        "contact_email",
        "updated_at",
    ]
    acc_rows = [
        [
            a["account_id"],
            a["created_by"],
            a["company_name"],
            a["tier"],
            a["recheck_date"],
            a["vessel_fleet_count"],
            a["flag_state"],
            a["contact_person"],
            a["contact_email"],
            a["updated_at"],
        ]
        for a in accounts
    ]

    lead_headers = [
        "lead_id",
        "account_id",
        "created_by",
        "lead_title",
        "stage",
        "estimated_value",
        "currency",
        "next_action",
        "updated_at",
    ]
    lead_rows = [
        [
            l["lead_id"],
            l["account_id"],
            l["created_by"],
            l["lead_title"],
            l["stage"],
            l["estimated_value"],
            l["currency"],
            l["next_action"],
            l["updated_at"],
        ]
        for l in leads
    ]

    deal_headers = [
        "deal_id",
        "account_id",
        "lead_id",
        "created_by",
        "deal_name",
        "stage",
        "win_probability",
        "amount",
        "currency",
        "service_line",
        "updated_at",
    ]
    deal_rows = [
        [
            d["deal_id"],
            d["account_id"],
            d["lead_id"],
            d["created_by"],
            d["deal_name"],
            d["stage"],
            d["win_probability"],
            d["amount"],
            d["currency"],
            d["service_line"],
            d["updated_at"],
        ]
        for d in deals
    ]

    return [
        ("CRM Accounts", acc_headers, acc_rows),
        ("CRM Leads", lead_headers, lead_rows),
        ("CRM Deals", deal_headers, deal_rows),
    ]


def _quotes_sheet_tuple(
    conn: sqlite3.Connection,
) -> Tuple[str, Sequence[str], Sequence[Sequence[Any]]]:
    rows = list_quotes(conn)
    headers = [
        "quote_id",
        "deal_id",
        "account_id",
        "created_by",
        "approved_by",
        "quote_code",
        "version_no",
        "amount",
        "currency",
        "approval_status",
        "scope_summary",
        "updated_at",
    ]
    data = [
        [
            r["quote_id"],
            r["deal_id"],
            r["account_id"],
            r["created_by"],
            r["approved_by"],
            r["quote_code"],
            r["version_no"],
            r["amount"],
            r["currency"],
            r["approval_status"],
            r["scope_summary"],
            r["updated_at"],
        ]
        for r in rows
    ]
    return ("Quotes", headers, data)


def _projects_sheet_tuple(
    conn: sqlite3.Connection,
) -> Tuple[str, Sequence[str], Sequence[Sequence[Any]]]:
    rows = list_projects(conn)
    headers = [
        "project_id",
        "account_id",
        "deal_id",
        "quote_id",
        "created_by",
        "approved_by",
        "project_code",
        "project_name",
        "service_line",
        "contract_value",
        "currency",
        "start_clearance_status",
        "delivery_status",
        "updated_at",
    ]
    data = [
        [
            r["project_id"],
            r["account_id"],
            r["deal_id"],
            r["quote_id"],
            r["created_by"],
            r["approved_by"],
            r["project_code"],
            r["project_name"],
            r["service_line"],
            r["contract_value"],
            r["currency"],
            r["start_clearance_status"],
            r["delivery_status"],
            r["updated_at"],
        ]
        for r in rows
    ]
    return ("Projects", headers, data)


def _qa_sheet_tuples(
    conn: sqlite3.Connection,
) -> List[Tuple[str, Sequence[str], Sequence[Sequence[Any]]]]:
    cos = list_change_orders(conn)
    qas = list_qa_releases(conn)

    co_headers = [
        "change_order_id",
        "project_id",
        "account_id",
        "created_by",
        "approved_by",
        "co_code",
        "scope_title",
        "extra_amount",
        "currency",
        "approval_status",
        "updated_at",
    ]
    co_rows = [
        [
            c["change_order_id"],
            c["project_id"],
            c["account_id"],
            c["created_by"],
            c["approved_by"],
            c["co_code"],
            c["scope_title"],
            c["extra_amount"],
            c["currency"],
            c["approval_status"],
            c["updated_at"],
        ]
        for c in cos
    ]

    qa_headers = [
        "qa_release_id",
        "project_id",
        "change_order_id",
        "account_id",
        "created_by",
        "approved_by",
        "release_tag",
        "critical_defects",
        "verification_notes",
        "release_status",
        "updated_at",
    ]
    qa_rows = [
        [
            q["qa_release_id"],
            q["project_id"],
            q["change_order_id"],
            q["account_id"],
            q["created_by"],
            q["approved_by"],
            q["release_tag"],
            q["critical_defects"],
            q["verification_notes"],
            q["release_status"],
            q["updated_at"],
        ]
        for q in qas
    ]

    return [
        ("Change Orders", co_headers, co_rows),
        ("QA Releases", qa_headers, qa_rows),
    ]


def _finance_sheet_tuple(
    conn: sqlite3.Connection,
) -> Tuple[str, Sequence[str], Sequence[Sequence[Any]]]:
    rows = list_invoices(conn)
    headers = [
        "invoice_id",
        "project_id",
        "account_id",
        "quote_id",
        "created_by",
        "approved_by",
        "invoice_code",
        "milestone_label",
        "amount",
        "currency",
        "billing_status",
        "due_date",
        "updated_at",
    ]
    data = [
        [
            r["invoice_id"],
            r["project_id"],
            r["account_id"],
            r["quote_id"],
            r["created_by"],
            r["approved_by"],
            r["invoice_code"],
            r["milestone_label"],
            r["amount"],
            r["currency"],
            r["billing_status"],
            r["due_date"],
            r["updated_at"],
        ]
        for r in rows
    ]
    return ("Invoices", headers, data)


def _governance_sheet_tuple(
    conn: sqlite3.Connection,
) -> Tuple[str, Sequence[str], Sequence[Sequence[Any]]]:
    rows = list_governance_items(conn)
    headers = [
        "governance_id",
        "account_id",
        "project_id",
        "owner_id",
        "approved_by",
        "category",
        "control_area",
        "baseline_controls",
        "status",
        "target_date",
        "summary",
        "updated_at",
    ]
    data = [
        [
            r["governance_id"],
            r["account_id"],
            r["project_id"],
            r["owner_id"],
            r["approved_by"],
            r["category"],
            r["control_area"],
            r["baseline_controls"],
            r["status"],
            r["target_date"],
            r["summary"],
            r["updated_at"],
        ]
        for r in rows
    ]
    return ("Governance", headers, data)


def _audit_sheet_tuple(
    conn: sqlite3.Connection,
) -> Tuple[str, Sequence[str], Sequence[Sequence[Any]]]:
    rows = list_audit_trail(conn, limit=1000)
    headers = [
        "audit_id",
        "actor_id",
        "actor_username",
        "utc_timestamp",
        "action",
        "entity_type",
        "entity_id",
        "reference",
        "details",
    ]
    data = [
        [
            r["audit_id"],
            r["actor_id"],
            r["actor_username"],
            r["utc_timestamp"],
            r["action"],
            r["entity_type"],
            r["entity_id"],
            r["reference"],
            r["details"],
        ]
        for r in rows
    ]
    return ("Audit Trail", headers, data)


def _settings_sheet_tuple(
    conn: sqlite3.Connection, current_user: Dict[str, Any]
) -> Tuple[str, Sequence[str], Sequence[Sequence[Any]]]:
    pref = conn.execute(
        "SELECT theme_key, updated_at FROM user_preferences WHERE user_id = ?",
        (int(current_user["user_id"]),),
    ).fetchone()
    headers = [
        "user_id",
        "username",
        "full_name",
        "role_title",
        "active_theme",
        "preference_updated_at",
    ]
    data = [
        [
            current_user["user_id"],
            current_user["username"],
            current_user["full_name"],
            current_user["role_title"],
            pref["theme_key"] if pref else "theme-obsidian",
            pref["updated_at"] if pref else "",
        ]
    ]
    return ("Settings Profile", headers, data)


def generate_xlsx_export(
    conn: sqlite3.Connection,
    scope: str = "full",
    current_user: Optional[Dict[str, Any]] = None,
) -> bytes:
    """Build multi-sheet or tab-scoped FK-linked .xlsx bytes for the requested scope."""
    norm_scope = (scope or "full").strip().lower()

    if norm_scope == "home":
        return build_xlsx_bytes([_home_sheet_tuple(conn)])
    if norm_scope == "crm":
        return build_xlsx_bytes(_crm_sheet_tuples(conn))
    if norm_scope == "quotes":
        return build_xlsx_bytes([_quotes_sheet_tuple(conn)])
    if norm_scope == "projects":
        return build_xlsx_bytes([_projects_sheet_tuple(conn)])
    if norm_scope == "qa":
        return build_xlsx_bytes(_qa_sheet_tuples(conn))
    if norm_scope == "finance":
        return build_xlsx_bytes([_finance_sheet_tuple(conn)])
    if norm_scope == "governance":
        return build_xlsx_bytes([_governance_sheet_tuple(conn)])
    if norm_scope == "audit":
        return build_xlsx_bytes([_audit_sheet_tuple(conn)])
    if norm_scope == "settings":
        user_obj = current_user or {
            "user_id": 0,
            "username": "",
            "full_name": "",
            "role_title": "",
        }
        return build_xlsx_bytes([_settings_sheet_tuple(conn, user_obj)])

    all_sheets: List[Tuple[str, Sequence[str], Sequence[Sequence[Any]]]] = [
        _home_sheet_tuple(conn),
        *_crm_sheet_tuples(conn),
        _quotes_sheet_tuple(conn),
        _projects_sheet_tuple(conn),
        *_qa_sheet_tuples(conn),
        _finance_sheet_tuple(conn),
        _governance_sheet_tuple(conn),
        _audit_sheet_tuple(conn),
    ]
    if current_user:
        all_sheets.append(_settings_sheet_tuple(conn, current_user))
    return build_xlsx_bytes(all_sheets)


if __name__ == "__main__":
    conn = get_db_connection()
    try:
        xlsx_bytes = generate_xlsx_export(conn, "full")
        print("Generated Heimdall_OMS_Export.xlsx bytes:", len(xlsx_bytes))
    finally:
        conn.close()
