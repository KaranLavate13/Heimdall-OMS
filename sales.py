"""
HEIMDALL OMS — CRM, Accounts, Gate-Free Leads, Kanban Deals & Versioned Quotes
Organization: Valad Infotech (Valad_Systems_and_Processes_V2.1)
Tagline: THE GUARDIAN THAT SEES ALL
"""

from __future__ import annotations

import sqlite3
from typing import Any, Dict, List, Optional, Tuple

from config import (
    ACCOUNT_TIER_CODES,
    APPROVAL_STATUSES,
    CURRENCIES,
    DEAL_STAGE_NAMES,
    DEAL_STAGE_PROBABILITY,
    DEAL_STAGES,
    LEAD_STAGES,
    SERVICE_LINES,
    add_months_iso,
    get_db_connection,
    log_audit,
    rows_to_dicts,
    today_iso,
    utc_now_iso,
)


class ValidationError(ValueError):
    """Raised when input payload or business invariant check fails."""


class ConflictError(RuntimeError):
    """Raised when a foreign-key dependency or state rule blocks an action."""


class PermissionError(RuntimeError):
    """Raised when maker-checker or role rules disallow an operation."""


def _require_non_empty(value: Any, field_name: str) -> str:
    text = str(value or "").strip()
    if not text:
        raise ValidationError(f"{field_name} is required.")
    return text


def _parse_positive_float(value: Any, field_name: str, allow_zero: bool = True) -> float:
    try:
        num = float(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{field_name} must be a valid number.")
    if num != num or num in (float("inf"), float("-inf")):
        raise ValidationError(f"{field_name} must be finite.")
    if allow_zero:
        if num < 0.0:
            raise ValidationError(f"{field_name} cannot be negative.")
    else:
        if num <= 0.0:
            raise ValidationError(f"{field_name} must be greater than zero.")
    return round(num, 2)


def _parse_non_negative_int(value: Any, field_name: str) -> int:
    try:
        num = int(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{field_name} must be a whole number.")
    if num < 0:
        raise ValidationError(f"{field_name} cannot be negative.")
    return num


def _parse_optional_int(value: Any, field_name: str) -> Optional[int]:
    if value is None or value == "" or str(value).strip().lower() in {"none", "null"}:
        return None
    try:
        num = int(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{field_name} must be an integer ID.")
    if num <= 0:
        raise ValidationError(f"{field_name} must be a positive ID.")
    return num


def _validate_choice(value: Any, allowed: Tuple[str, ...], field_name: str, default: Optional[str] = None) -> str:
    raw = str(value or "").strip()
    if not raw and default is not None:
        return default
    for item in allowed:
        if raw.lower() == item.lower():
            return item
    raise ValidationError(f"Invalid {field_name}: '{raw}'.")


def _compute_recheck_date(tier: str, provided_date: Optional[str] = None) -> Optional[str]:
    """
    COLD accounts automatically receive a 6-month recheck date unless an explicit
    ISO YYYY-MM-DD date is provided; HOT and WARM accounts clear recheck_date.
    """
    if tier != "COLD":
        return None
    if provided_date and str(provided_date).strip():
        candidate = str(provided_date).strip()
        if len(candidate) == 10 and candidate[4] == "-" and candidate[7] == "-":
            return candidate
    return add_months_iso(months=6)


def _fetch_user_name(conn: sqlite3.Connection, user_id: Optional[int]) -> str:
    if not user_id:
        return ""
    row = conn.execute(
        "SELECT full_name, username FROM users WHERE user_id = ?", (user_id,)
    ).fetchone()
    if not row:
        return f"User #{user_id}"
    return f"{row['full_name']} ({row['username']})"


def _ensure_account_exists(conn: sqlite3.Connection, account_id: int) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM accounts WHERE account_id = ?", (account_id,)
    ).fetchone()
    if not row:
        raise ValidationError(f"Account ID {account_id} does not exist.")
    return row


def _ensure_deal_exists(conn: sqlite3.Connection, deal_id: int) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM deals WHERE deal_id = ?", (deal_id,)
    ).fetchone()
    if not row:
        raise ValidationError(f"Deal ID {deal_id} does not exist.")
    return row


def _ensure_lead_exists(conn: sqlite3.Connection, lead_id: int) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM leads WHERE lead_id = ?", (lead_id,)
    ).fetchone()
    if not row:
        raise ValidationError(f"Lead ID {lead_id} does not exist.")
    return row


# ==============================================================================
# 1. ACCOUNTS (HOT / WARM / COLD + AUTOMATIC 6-MONTH COLD RECHECK)
# ==============================================================================


def list_accounts(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT a.*,
               u.full_name AS created_by_name,
               u.username AS created_by_username,
               (SELECT COUNT(*) FROM leads l WHERE l.account_id = a.account_id) AS lead_count,
               (SELECT COUNT(*) FROM deals d WHERE d.account_id = a.account_id) AS deal_count
        FROM accounts a
        JOIN users u ON u.user_id = a.created_by
        ORDER BY a.account_id DESC
        """
    ).fetchall()
    return rows_to_dicts(rows)


def create_account(
    conn: sqlite3.Connection, actor_id: int, payload: Dict[str, Any]
) -> Dict[str, Any]:
    company_name = _require_non_empty(payload.get("company_name"), "Company Name")
    fleet_count = _parse_non_negative_int(
        payload.get("vessel_fleet_count", 0), "Vessel Fleet Count"
    )
    flag_state = _require_non_empty(
        payload.get("flag_state") or "International", "Flag State"
    )
    tier = _validate_choice(
        payload.get("tier"), ACCOUNT_TIER_CODES, "Account Tier", default="WARM"
    )
    contact_person = _require_non_empty(
        payload.get("contact_person") or "Fleet Operations Lead", "Contact Person"
    )
    contact_email = _require_non_empty(
        payload.get("contact_email") or "ops@valad-client.example", "Contact Email"
    )
    notes = str(payload.get("notes") or "").strip()
    recheck_date = _compute_recheck_date(tier, payload.get("recheck_date"))

    dup = conn.execute(
        "SELECT account_id FROM accounts WHERE LOWER(company_name) = LOWER(?)",
        (company_name,),
    ).fetchone()
    if dup:
        raise ConflictError(f"Account '{company_name}' already exists.")

    now_iso = utc_now_iso()
    cur = conn.execute(
        """
        INSERT INTO accounts (
            company_name, vessel_fleet_count, flag_state, tier,
            recheck_date, contact_person, contact_email, notes,
            created_by, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            company_name,
            fleet_count,
            flag_state,
            tier,
            recheck_date,
            contact_person,
            contact_email,
            notes,
            actor_id,
            now_iso,
            now_iso,
        ),
    )
    account_id = int(cur.lastrowid)
    log_audit(
        conn=conn,
        actor_id=actor_id,
        action="CREATE_ACCOUNT",
        entity_type="account",
        entity_id=account_id,
        reference=f"ACC-{account_id}",
        details=(
            f"Created account '{company_name}' (tier={tier}, "
            f"recheck_date={recheck_date or 'N/A'})"
        ),
    )
    conn.commit()
    return conn.execute(
        "SELECT * FROM accounts WHERE account_id = ?", (account_id,)
    ).fetchone() and dict(
        conn.execute("SELECT * FROM accounts WHERE account_id = ?", (account_id,)).fetchone()
    )


def update_account_tier(
    conn: sqlite3.Connection, actor_id: int, account_id: int, payload: Dict[str, Any]
) -> Dict[str, Any]:
    existing = _ensure_account_exists(conn, account_id)
    tier = _validate_choice(payload.get("tier"), ACCOUNT_TIER_CODES, "Account Tier")
    recheck_date = _compute_recheck_date(tier, payload.get("recheck_date"))
    notes = (
        str(payload.get("notes")).strip()
        if payload.get("notes") is not None
        else str(existing["notes"] or "")
    )
    now_iso = utc_now_iso()

    conn.execute(
        """
        UPDATE accounts
        SET tier = ?, recheck_date = ?, notes = ?, updated_at = ?
        WHERE account_id = ?
        """,
        (tier, recheck_date, notes, now_iso, account_id),
    )
    log_audit(
        conn=conn,
        actor_id=actor_id,
        action="UPDATE_ACCOUNT_TIER",
        entity_type="account",
        entity_id=account_id,
        reference=f"ACC-{account_id}",
        details=(
            f"Updated '{existing['company_name']}' tier from {existing['tier']} "
            f"to {tier} (recheck_date={recheck_date or 'N/A'})"
        ),
    )
    conn.commit()
    return dict(
        conn.execute("SELECT * FROM accounts WHERE account_id = ?", (account_id,)).fetchone()
    )


def delete_account(
    conn: sqlite3.Connection, actor_id: int, account_id: int
) -> Dict[str, Any]:
    existing = _ensure_account_exists(conn, account_id)
    child_checks = (
        ("leads", "SELECT COUNT(*) FROM leads WHERE account_id = ?"),
        ("deals", "SELECT COUNT(*) FROM deals WHERE account_id = ?"),
        ("quotes", "SELECT COUNT(*) FROM quotes WHERE account_id = ?"),
        ("projects", "SELECT COUNT(*) FROM projects WHERE account_id = ?"),
        ("invoices", "SELECT COUNT(*) FROM invoices WHERE account_id = ?"),
        ("operational_gates", "SELECT COUNT(*) FROM operational_gates WHERE account_id = ?"),
    )
    for label, sql in child_checks:
        cnt = conn.execute(sql, (account_id,)).fetchone()[0]
        if cnt > 0:
            raise ConflictError(
                f"Cannot delete account '{existing['company_name']}': "
                f"{cnt} linked {label} record(s) exist."
            )

    conn.execute("DELETE FROM accounts WHERE account_id = ?", (account_id,))
    log_audit(
        conn=conn,
        actor_id=actor_id,
        action="DELETE_ACCOUNT",
        entity_type="account",
        entity_id=account_id,
        reference=f"ACC-{account_id}",
        details=f"Deleted account '{existing['company_name']}'",
    )
    conn.commit()
    return {"deleted_id": account_id, "entity_type": "account"}


# ==============================================================================
# 2. LEADS (FREE 8-STAGE PROGRESSION — ZERO APPROVAL GATES)
# ==============================================================================


def list_leads(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT l.*,
               a.company_name,
               a.tier AS account_tier,
               u.full_name AS created_by_name,
               u.username AS created_by_username
        FROM leads l
        JOIN accounts a ON a.account_id = l.account_id
        JOIN users u ON u.user_id = l.created_by
        ORDER BY l.lead_id DESC
        """
    ).fetchall()
    return rows_to_dicts(rows)


def create_lead(
    conn: sqlite3.Connection, actor_id: int, payload: Dict[str, Any]
) -> Dict[str, Any]:
    acc_raw = _parse_optional_int(payload.get("account_id"), "Account ID")
    if acc_raw is None:
        raise ValidationError("Account ID is required to create a lead.")
    acc = _ensure_account_exists(conn, acc_raw)

    lead_title = _require_non_empty(
        payload.get("lead_title") or payload.get("title"), "Lead Title"
    )
    stage = _validate_choice(
        payload.get("stage"), LEAD_STAGES, "Lead Stage", default="Contacted"
    )
    estimated_value = _parse_positive_float(
        payload.get("estimated_value", 0.0), "Estimated Value", allow_zero=True
    )
    currency = _validate_choice(
        payload.get("currency"), CURRENCIES, "Currency", default="USD"
    )
    next_action = str(payload.get("next_action") or "Follow-up call scheduled").strip()
    now_iso = utc_now_iso()

    cur = conn.execute(
        """
        INSERT INTO leads (
            account_id, lead_title, stage, estimated_value,
            currency, next_action, created_by, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            int(acc["account_id"]),
            lead_title,
            stage,
            estimated_value,
            currency,
            next_action,
            actor_id,
            now_iso,
            now_iso,
        ),
    )
    lead_id = int(cur.lastrowid)
    log_audit(
        conn=conn,
        actor_id=actor_id,
        action="CREATE_LEAD",
        entity_type="lead",
        entity_id=lead_id,
        reference=f"LEAD-{lead_id}",
        details=(
            f"Created lead '{lead_title}' for account #{acc['account_id']} "
            f"({acc['company_name']}) in stage '{stage}'"
        ),
    )
    conn.commit()
    return dict(
        conn.execute("SELECT * FROM leads WHERE lead_id = ?", (lead_id,)).fetchone()
    )


def update_lead_stage(
    conn: sqlite3.Connection, actor_id: int, lead_id: int, payload: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Free progression across all 8 BDM Lead stages with zero approval gates
    (forward, backward, or skip between stages permitted freely).
    """
    existing = _ensure_lead_exists(conn, lead_id)
    new_stage = _validate_choice(payload.get("stage"), LEAD_STAGES, "Lead Stage")
    next_action = (
        str(payload.get("next_action")).strip()
        if payload.get("next_action") is not None
        else str(existing["next_action"] or "")
    )
    estimated_value = (
        _parse_positive_float(
            payload.get("estimated_value"), "Estimated Value", allow_zero=True
        )
        if payload.get("estimated_value") is not None and payload.get("estimated_value") != ""
        else float(existing["estimated_value"])
    )
    now_iso = utc_now_iso()

    conn.execute(
        """
        UPDATE leads
        SET stage = ?, next_action = ?, estimated_value = ?, updated_at = ?
        WHERE lead_id = ?
        """,
        (new_stage, next_action, estimated_value, now_iso, lead_id),
    )
    log_audit(
        conn=conn,
        actor_id=actor_id,
        action="UPDATE_LEAD_STAGE",
        entity_type="lead",
        entity_id=lead_id,
        reference=f"LEAD-{lead_id}",
        details=(
            f"Moved lead '{existing['lead_title']}' from '{existing['stage']}' "
            f"to '{new_stage}' (gate-free)"
        ),
    )
    conn.commit()
    return dict(
        conn.execute("SELECT * FROM leads WHERE lead_id = ?", (lead_id,)).fetchone()
    )


def delete_lead(
    conn: sqlite3.Connection, actor_id: int, lead_id: int
) -> Dict[str, Any]:
    existing = _ensure_lead_exists(conn, lead_id)
    conn.execute("DELETE FROM leads WHERE lead_id = ?", (lead_id,))
    log_audit(
        conn=conn,
        actor_id=actor_id,
        action="DELETE_LEAD",
        entity_type="lead",
        entity_id=lead_id,
        reference=f"LEAD-{lead_id}",
        details=f"Deleted lead '{existing['lead_title']}'",
    )
    conn.commit()
    return {"deleted_id": lead_id, "entity_type": "lead"}


# ==============================================================================
# 3. DEALS (KANBAN BOARD + MULTI-CURRENCY + DEAL/PROJECT AMOUNT ASSIGNMENT)
# ==============================================================================


def list_deals(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT d.*,
               a.company_name,
               a.tier AS account_tier,
               l.lead_title,
               u.full_name AS created_by_name,
               u.username AS created_by_username
        FROM deals d
        JOIN accounts a ON a.account_id = d.account_id
        LEFT JOIN leads l ON l.lead_id = d.lead_id
        JOIN users u ON u.user_id = d.created_by
        ORDER BY d.deal_id DESC
        """
    ).fetchall()
    return rows_to_dicts(rows)


def create_deal(
    conn: sqlite3.Connection, actor_id: int, payload: Dict[str, Any]
) -> Dict[str, Any]:
    acc_id = _parse_optional_int(payload.get("account_id"), "Account ID")
    if acc_id is None:
        raise ValidationError("Account ID is required to create a deal.")
    acc = _ensure_account_exists(conn, acc_id)

    lead_id = _parse_optional_int(payload.get("lead_id"), "Lead ID")
    if lead_id is not None:
        lead_row = _ensure_lead_exists(conn, lead_id)
        if int(lead_row["account_id"]) != int(acc["account_id"]):
            raise ValidationError("Selected lead belongs to a different account.")

    deal_name = _require_non_empty(
        payload.get("deal_name") or payload.get("name"), "Deal Name"
    )
    stage = _validate_choice(
        payload.get("stage"), DEAL_STAGE_NAMES, "Deal Stage", default="Quotations"
    )
    win_prob = DEAL_STAGE_PROBABILITY[stage]
    amount = _parse_positive_float(
        payload.get("amount", 0.0), "Deal Amount", allow_zero=True
    )
    currency = _validate_choice(
        payload.get("currency"), CURRENCIES, "Currency", default="USD"
    )
    service_line = _validate_choice(
        payload.get("service_line"), SERVICE_LINES, "Service Line", default="PMS"
    )
    now_iso = utc_now_iso()

    cur = conn.execute(
        """
        INSERT INTO deals (
            account_id, lead_id, deal_name, stage, win_probability,
            amount, currency, service_line, created_by, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            int(acc["account_id"]),
            lead_id,
            deal_name,
            stage,
            win_prob,
            amount,
            currency,
            service_line,
            actor_id,
            now_iso,
            now_iso,
        ),
    )
    deal_id = int(cur.lastrowid)
    log_audit(
        conn=conn,
        actor_id=actor_id,
        action="CREATE_DEAL",
        entity_type="deal",
        entity_id=deal_id,
        reference=f"DEAL-{deal_id}",
        details=(
            f"Created deal '{deal_name}' ({currency} {amount:,.2f}) in stage "
            f"'{stage}' ({win_prob}%) for account #{acc['account_id']}"
        ),
    )
    conn.commit()
    return dict(
        conn.execute("SELECT * FROM deals WHERE deal_id = ?", (deal_id,)).fetchone()
    )


def update_deal_stage(
    conn: sqlite3.Connection, actor_id: int, deal_id: int, payload: Dict[str, Any]
) -> Dict[str, Any]:
    existing = _ensure_deal_exists(conn, deal_id)
    new_stage = _validate_choice(payload.get("stage"), DEAL_STAGE_NAMES, "Deal Stage")
    win_prob = DEAL_STAGE_PROBABILITY[new_stage]
    now_iso = utc_now_iso()

    conn.execute(
        """
        UPDATE deals
        SET stage = ?, win_probability = ?, updated_at = ?
        WHERE deal_id = ?
        """,
        (new_stage, win_prob, now_iso, deal_id),
    )
    log_audit(
        conn=conn,
        actor_id=actor_id,
        action="UPDATE_DEAL_STAGE",
        entity_type="deal",
        entity_id=deal_id,
        reference=f"DEAL-{deal_id}",
        details=(
            f"Moved deal '{existing['deal_name']}' from '{existing['stage']}' "
            f"to '{new_stage}' ({win_prob}%)"
        ),
    )
    conn.commit()
    return dict(
        conn.execute("SELECT * FROM deals WHERE deal_id = ?", (deal_id,)).fetchone()
    )


def assign_target_amount(
    conn: sqlite3.Connection, actor_id: int, payload: Dict[str, Any]
) -> Dict[str, Any]:
    """Assign a commercial amount to either an existing Deal or an existing Project."""
    target_type = _require_non_empty(
        payload.get("target_type"), "Target Type"
    ).lower()
    target_id = _parse_optional_int(payload.get("target_id"), "Target ID")
    if target_id is None:
        raise ValidationError("Target record selection is required.")
    amount = _parse_positive_float(
        payload.get("amount"), "Assigned Amount", allow_zero=False
    )
    currency_raw = str(payload.get("currency") or "").strip()
    now_iso = utc_now_iso()

    if target_type == "deal":
        deal = _ensure_deal_exists(conn, target_id)
        currency = (
            _validate_choice(currency_raw, CURRENCIES, "Currency")
            if currency_raw
            else str(deal["currency"])
        )
        conn.execute(
            """
            UPDATE deals
            SET amount = ?, currency = ?, updated_at = ?
            WHERE deal_id = ?
            """,
            (amount, currency, now_iso, target_id),
        )
        log_audit(
            conn=conn,
            actor_id=actor_id,
            action="ASSIGN_DEAL_AMOUNT",
            entity_type="deal",
            entity_id=target_id,
            reference=f"DEAL-{target_id}",
            details=(
                f"Assigned {currency} {amount:,.2f} to deal '{deal['deal_name']}' "
                f"(account_id={deal['account_id']})"
            ),
        )
        conn.commit()
        return {
            "target_type": "deal",
            "target_id": target_id,
            "account_id": int(deal["account_id"]),
            "amount": amount,
            "currency": currency,
        }

    if target_type == "project":
        proj = conn.execute(
            "SELECT * FROM projects WHERE project_id = ?", (target_id,)
        ).fetchone()
        if not proj:
            raise ValidationError(f"Project ID {target_id} does not exist.")
        currency = (
            _validate_choice(currency_raw, CURRENCIES, "Currency")
            if currency_raw
            else str(proj["currency"])
        )
        conn.execute(
            """
            UPDATE projects
            SET contract_value = ?, currency = ?, updated_at = ?
            WHERE project_id = ?
            """,
            (amount, currency, now_iso, target_id),
        )
        log_audit(
            conn=conn,
            actor_id=actor_id,
            action="ASSIGN_PROJECT_AMOUNT",
            entity_type="project",
            entity_id=target_id,
            reference=str(proj["project_code"]),
            details=(
                f"Assigned {currency} {amount:,.2f} to project '{proj['project_name']}' "
                f"(account_id={proj['account_id']}, deal_id={proj['deal_id']}, "
                f"quote_id={proj['quote_id']})"
            ),
        )
        conn.commit()
        return {
            "target_type": "project",
            "target_id": target_id,
            "account_id": int(proj["account_id"]),
            "deal_id": int(proj["deal_id"]),
            "quote_id": int(proj["quote_id"]),
            "amount": amount,
            "currency": currency,
        }

    raise ValidationError("Target type must be either 'deal' or 'project'.")


def delete_deal(
    conn: sqlite3.Connection, actor_id: int, deal_id: int
) -> Dict[str, Any]:
    existing = _ensure_deal_exists(conn, deal_id)
    for tbl, label in (
        ("quotes", "quotes"),
        ("projects", "projects"),
    ):
        cnt = conn.execute(
            f"SELECT COUNT(*) FROM {tbl} WHERE deal_id = ?", (deal_id,)
        ).fetchone()[0]
        if cnt > 0:
            raise ConflictError(
                f"Cannot delete deal '{existing['deal_name']}': "
                f"{cnt} linked {label} exist."
            )

    conn.execute("DELETE FROM deals WHERE deal_id = ?", (deal_id,))
    log_audit(
        conn=conn,
        actor_id=actor_id,
        action="DELETE_DEAL",
        entity_type="deal",
        entity_id=deal_id,
        reference=f"DEAL-{deal_id}",
        details=f"Deleted deal '{existing['deal_name']}'",
    )
    conn.commit()
    return {"deleted_id": deal_id, "entity_type": "deal"}


# ==============================================================================
# 4. VERSIONED QUOTES (MAKER-CHECKER GATED)
# ==============================================================================


def list_quotes(conn: sqlite3.Connection) -> List[Dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT q.*,
               a.company_name,
               d.deal_name,
               u_maker.full_name AS created_by_name,
               u_maker.username AS created_by_username,
               u_chk.full_name AS approved_by_name,
               u_chk.username AS approved_by_username
        FROM quotes q
        JOIN accounts a ON a.account_id = q.account_id
        JOIN deals d ON d.deal_id = q.deal_id
        JOIN users u_maker ON u_maker.user_id = q.created_by
        LEFT JOIN users u_chk ON u_chk.user_id = q.approved_by
        ORDER BY q.quote_id DESC
        """
    ).fetchall()
    return rows_to_dicts(rows)


def create_quote(
    conn: sqlite3.Connection, actor_id: int, payload: Dict[str, Any]
) -> Dict[str, Any]:
    deal_id = _parse_optional_int(payload.get("deal_id"), "Deal ID")
    if deal_id is None:
        raise ValidationError("Deal ID is required to create a quotation.")
    deal = _ensure_deal_exists(conn, deal_id)
    account_id = int(deal["account_id"])

    amount = _parse_positive_float(
        payload.get("amount"), "Quoted Amount", allow_zero=False
    )
    currency = _validate_choice(
        payload.get("currency"),
        CURRENCIES,
        "Currency",
        default=str(deal["currency"]),
    )
    scope_summary = _require_non_empty(
        payload.get("scope_summary") or f"Quotation for {deal['deal_name']}",
        "Scope Summary",
    )

    last_ver_row = conn.execute(
        "SELECT COALESCE(MAX(version_no), 0) AS max_ver FROM quotes WHERE deal_id = ?",
        (deal_id,),
    ).fetchone()
    version_no = int(last_ver_row["max_ver"]) + 1

    raw_code = str(payload.get("quote_code") or "").strip()
    quote_code = raw_code or f"Q-D{deal_id}-V{version_no}"
    if conn.execute(
        "SELECT quote_id FROM quotes WHERE quote_code = ?", (quote_code,)
    ).fetchone():
        quote_code = f"{quote_code}-{deal_id}-V{version_no}"

    now_iso = utc_now_iso()
    cur = conn.execute(
        """
        INSERT INTO quotes (
            deal_id, account_id, quote_code, version_no, amount, currency,
            approval_status, scope_summary, created_by, approved_by,
            approved_at, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, 'Pending Approval', ?, ?, NULL, NULL, ?, ?)
        """,
        (
            deal_id,
            account_id,
            quote_code,
            version_no,
            amount,
            currency,
            scope_summary,
            actor_id,
            now_iso,
            now_iso,
        ),
    )
    quote_id = int(cur.lastrowid)
    log_audit(
        conn=conn,
        actor_id=actor_id,
        action="CREATE_QUOTE",
        entity_type="quote",
        entity_id=quote_id,
        reference=quote_code,
        details=(
            f"Created quotation {quote_code} v{version_no} ({currency} {amount:,.2f}) "
            f"linked to deal #{deal_id} & account #{account_id}"
        ),
    )
    conn.commit()
    return dict(
        conn.execute("SELECT * FROM quotes WHERE quote_id = ?", (quote_id,)).fetchone()
    )


def decide_quote_approval(
    conn: sqlite3.Connection, checker_id: int, quote_id: int, decision: str
) -> Dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM quotes WHERE quote_id = ?", (quote_id,)
    ).fetchone()
    if not row:
        raise ValidationError(f"Quote ID {quote_id} does not exist.")
    if int(row["created_by"]) == int(checker_id):
        raise PermissionError(
            "Maker-checker rule violation: you cannot approve or reject your own quotation."
        )

    normalized = "Approved" if decision.strip().lower() == "approve" else "Rejected"
    now_iso = utc_now_iso()

    conn.execute(
        """
        UPDATE quotes
        SET approval_status = ?, approved_by = ?, approved_at = ?, updated_at = ?
        WHERE quote_id = ?
        """,
        (normalized, checker_id, now_iso, now_iso, quote_id),
    )
    log_audit(
        conn=conn,
        actor_id=checker_id,
        action=f"QUOTE_{normalized.upper()}",
        entity_type="quote",
        entity_id=quote_id,
        reference=str(row["quote_code"]),
        details=(
            f"Quotation {row['quote_code']} v{row['version_no']} marked "
            f"{normalized} by {_fetch_user_name(conn, checker_id)}"
        ),
    )
    conn.commit()
    return dict(
        conn.execute("SELECT * FROM quotes WHERE quote_id = ?", (quote_id,)).fetchone()
    )


# ==============================================================================
# 5. REAL-TIME CRM KPIs, HOVER POPOVER BREAKDOWNS & FUNNEL REPORTS
# ==============================================================================


def get_crm_summary(conn: sqlite3.Connection) -> Dict[str, Any]:
    leads = rows_to_dicts(conn.execute("SELECT * FROM leads").fetchall())
    accounts = rows_to_dicts(conn.execute("SELECT * FROM accounts").fetchall())
    deals = rows_to_dicts(conn.execute("SELECT * FROM deals").fetchall())

    # 1. Lead stage breakdown
    stage_counts: Dict[str, int] = {st: 0 for st in LEAD_STAGES}
    for lead in leads:
        st = lead["stage"]
        stage_counts[st] = stage_counts.get(st, 0) + 1

    # 2. Account temperature split & cold recheck count
    tier_counts: Dict[str, int] = {"HOT": 0, "WARM": 0, "COLD": 0}
    today_str = today_iso()
    cold_rechecks_due = 0
    for acc in accounts:
        t = acc["tier"]
        tier_counts[t] = tier_counts.get(t, 0) + 1
        if t == "COLD" and acc.get("recheck_date") and str(acc["recheck_date"]) <= today_str:
            cold_rechecks_due += 1

    # 3. Deals pipeline totals per currency + Kanban board columns
    totals_by_currency: Dict[str, float] = {}
    closed_won_count = 0
    for d in deals:
        curr = d["currency"]
        totals_by_currency[curr] = round(
            totals_by_currency.get(curr, 0.0) + float(d["amount"] or 0.0), 2
        )
        if d["stage"] == "Deal Closed":
            closed_won_count += 1

    kanban_columns: List[Dict[str, Any]] = []
    for stg_meta in DEAL_STAGES:
        stg_name = stg_meta["stage"]
        prob = int(stg_meta["probability"])
        matching = [d for d in deals if d["stage"] == stg_name]
        stg_totals: Dict[str, float] = {}
        for item in matching:
            c = item["currency"]
            stg_totals[c] = round(stg_totals.get(c, 0.0) + float(item["amount"] or 0.0), 2)
        kanban_columns.append(
            {
                "stage": stg_name,
                "probability": prob,
                "deal_count": len(matching),
                "totals_by_currency": stg_totals,
                "deals": matching,
            }
        )

    total_leads = len(leads)
    total_accounts = len(accounts)
    active_deals = len([d for d in deals if d["stage"] != "Deal Closed"])
    total_deals = len(deals)
    conversion_rate = (
        round((closed_won_count / total_leads) * 100.0, 1) if total_leads > 0 else 0.0
    )

    return {
        "kpis": {
            "total_leads": total_leads,
            "total_accounts": total_accounts,
            "active_deals": active_deals,
            "total_deals": total_deals,
            "closed_won_deals": closed_won_count,
            "conversion_rate": conversion_rate,
            "cold_rechecks_due": cold_rechecks_due,
        },
        "hover_details": {
            "leads": {
                "title": "Lead Funnel Breakdown",
                "stage_counts": stage_counts,
            },
            "accounts": {
                "title": "Account Temperature Split",
                "tier_counts": tier_counts,
                "cold_rechecks_due": cold_rechecks_due,
            },
            "deals": {
                "title": "Pipeline Value by Currency",
                "totals_by_currency": totals_by_currency,
                "active_deals": active_deals,
                "closed_won_deals": closed_won_count,
            },
            "reports": {
                "title": "Conversion & Recheck Radar",
                "conversion_rate": conversion_rate,
                "closed_won_deals": closed_won_count,
                "total_leads": total_leads,
                "cold_accounts": tier_counts["COLD"],
                "cold_rechecks_due": cold_rechecks_due,
            },
        },
        "kanban_columns": kanban_columns,
        "totals_by_currency": totals_by_currency,
        "stage_counts": stage_counts,
        "tier_counts": tier_counts,
    }


if __name__ == "__main__":
    conn = get_db_connection()
    try:
        summary = get_crm_summary(conn)
        print("CRM KPI Summary:", summary["kpis"])
    finally:
        conn.close()
