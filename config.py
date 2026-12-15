"""
HEIMDALL OMS — Configuration, Domain Constants, Security, DB & Pure-Stdlib XLSX Engine
Organization: Valad Infotech (Valad_Systems_and_Processes_V2.1)
Tagline: THE GUARDIAN THAT SEES ALL
"""

from __future__ import annotations

import calendar
import datetime
import hashlib
import hmac
import io
import os
import re
import secrets
import sqlite3
import zipfile
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
from xml.sax.saxutils import escape as xml_escape

# ==============================================================================
# 1. SYSTEM IDENTITY, PATHS & SERVER SETTINGS
# ==============================================================================

APP_NAME = "HEIMDALL"
APP_TITLE = "HEIMDALL OMS"
APP_TAGLINE = "THE GUARDIAN THAT SEES ALL"
ORG_NAME = "Valad Infotech"
PROCESS_STANDARD = "Valad_Systems_and_Processes_V2.1"
CONTROL_BASELINE_COUNT = 102

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("HEIMDALL_DB_PATH", os.path.join(BASE_DIR, "heimdall_oms.db"))

# Bind to 0.0.0.0 so other devices on the same LAN can reach the portal
SERVER_HOST = os.environ.get("HEIMDALL_HOST", "0.0.0.0")
SERVER_PORT = int(os.environ.get("HEIMDALL_PORT", "8080"))

SESSION_COOKIE_NAME = "heimdall_session"
SESSION_TTL_SECONDS = 60 * 60 * 12  # 12 hours

PASSWORD_MIN_LENGTH = 8
PBKDF2_ITERATIONS = 160_000

# Strictly whitelisted root static assets (served with HTTP 200)
STATIC_FILES: Dict[str, str] = {
    "/": "portal.html",
    "/portal.html": "portal.html",
    "/styles.css": "styles.css",
    "/app.js": "app.js",
}

CONTENT_TYPES: Dict[str, str] = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}

# ==============================================================================
# 2. EXCLUSIVE EXECUTIVE ACCESS & AUTHORIZED APPROVERS
# ==============================================================================

AUTHORIZED_USERS: Tuple[Dict[str, str], ...] = (
    {
        "username": "syed.gm",
        "full_name": "Syed",
        "role_title": "General Manager",
        "access_level": "GM_APPROVER",
        "default_password": os.environ.get("HEIMDALL_SYED_PASS", "Syed@Valad2026"),
    },
    {
        "username": "akshay.agm",
        "full_name": "Akshay",
        "role_title": "Assistant General Manager",
        "access_level": "AGM_APPROVER",
        "default_password": os.environ.get("HEIMDALL_AKSHAY_PASS", "Akshay@Valad2026"),
    },
)

AUTHORIZED_USERNAMES = frozenset(u["username"] for u in AUTHORIZED_USERS)

# ==============================================================================
# 3. CLEAN HUMAN-READABLE DOMAIN CATALOGS (ZERO G1-G7 / L-L7 / GOV-* UI CODES)
# ==============================================================================

LEAD_STAGES: Tuple[str, ...] = (
    "Contacted",
    "Reached Concerned Person",
    "Interested",
    "Specific Discussions",
    "Quotations",
    "Negotiation",
    "Final Agreement",
    "Deal Closed",
)

DEAL_STAGES: Tuple[Dict[str, Any], ...] = (
    {"stage": "Quotations", "probability": 50},
    {"stage": "Negotiation", "probability": 90},
    {"stage": "Final Agreement", "probability": 100},
    {"stage": "Deal Closed", "probability": 100},
)
DEAL_STAGE_NAMES: Tuple[str, ...] = tuple(item["stage"] for item in DEAL_STAGES)
DEAL_STAGE_PROBABILITY: Dict[str, int] = {
    item["stage"]: int(item["probability"]) for item in DEAL_STAGES
}

ACCOUNT_TIERS: Tuple[Dict[str, str], ...] = (
    {"code": "HOT", "label": "Interested", "badge_class": "badge-hot"},
    {
        "code": "WARM",
        "label": "Confused / Management Consultation",
        "badge_class": "badge-warm",
    },
    {
        "code": "COLD",
        "label": "Not Interested / 6-Month Recheck",
        "badge_class": "badge-cold",
    },
)
ACCOUNT_TIER_CODES: Tuple[str, ...] = tuple(t["code"] for t in ACCOUNT_TIERS)
COLD_RECHECK_MONTHS = 6

CURRENCIES: Tuple[str, ...] = ("USD", "EUR", "INR", "AED")
SERVICE_LINES: Tuple[str, ...] = ("PMS", "INVENTORY", "DRYDOCK", "KPO")

OPERATIONAL_GATE_STAGES: Tuple[str, ...] = (
    "Quotation Approval",
    "Order & Commercial Sign-Off",
    "Project Start Clearance",
    "Extra Scope Change Approval",
    "QA Verification & Delivery Release",
    "Milestone Invoice Approval",
    "Project Closure Sign-Off",
)

APPROVAL_STATUSES: Tuple[str, ...] = ("Pending Approval", "Approved", "Rejected")

PROJECT_DELIVERY_STATUSES: Tuple[str, ...] = (
    "Awaiting Clearance",
    "In Execution",
    "QA Review",
    "Delivered",
    "Closed",
)

INVOICE_BILLING_STATUSES: Tuple[str, ...] = (
    "Pending Approval",
    "Approved for Billing",
    "Issued",
    "Paid",
    "Rejected",
)

GOVERNANCE_CATEGORIES: Tuple[str, ...] = (
    "Exception / Waiver",
    "Control Test",
    "WMM Action",
)

GOVERNANCE_STATUSES: Tuple[str, ...] = (
    "Open",
    "In Review",
    "Approved",
    "Closed",
    "Rejected",
)

PRIORITIES: Tuple[str, ...] = ("Standard", "High", "Critical")

# ==============================================================================
# 4. BALANCED MID-TONE 6-THEME CATALOG (XIAOMI PAD 9 PRO GLASS UI)
# ==============================================================================

DEFAULT_THEME = "theme-obsidian"

THEMES: Tuple[Dict[str, str], ...] = (
    {
        "id": "theme-obsidian",
        "name": "Slate Gold",
        "bg_base": "#1e2430",
        "surface_bg": "rgba(42, 50, 66, 0.28)",
        "surface_elevated": "rgba(54, 64, 84, 0.38)",
        "accent": "#dfb03c",
    },
    {
        "id": "theme-navy",
        "name": "Maritime Navy",
        "bg_base": "#1b2a41",
        "surface_bg": "rgba(36, 56, 86, 0.28)",
        "surface_elevated": "rgba(48, 72, 108, 0.38)",
        "accent": "#5cb8e6",
    },
    {
        "id": "theme-emerald",
        "name": "Emerald Slate",
        "bg_base": "#1b2f2a",
        "surface_bg": "rgba(35, 62, 56, 0.28)",
        "surface_elevated": "rgba(46, 78, 70, 0.38)",
        "accent": "#4ec59c",
    },
    {
        "id": "theme-crimson",
        "name": "Burgundy Forge",
        "bg_base": "#2d1f26",
        "surface_bg": "rgba(62, 42, 52, 0.28)",
        "surface_elevated": "rgba(78, 54, 66, 0.38)",
        "accent": "#e07a8f",
    },
    {
        "id": "theme-violet",
        "name": "Twilight Nebula",
        "bg_base": "#241f35",
        "surface_bg": "rgba(50, 44, 74, 0.28)",
        "surface_elevated": "rgba(64, 56, 94, 0.38)",
        "accent": "#a693e8",
    },
    {
        "id": "theme-slate",
        "name": "Steel Amber",
        "bg_base": "#252c34",
        "surface_bg": "rgba(52, 61, 72, 0.28)",
        "surface_elevated": "rgba(66, 76, 90, 0.38)",
        "accent": "#e0ad48",
    },
)

THEME_IDS = frozenset(t["id"] for t in THEMES)

# ==============================================================================
# 5. TAB-SPECIFIC EXCEL EXPORT REGISTRY (FOREIGN-KEY LINKED)
# ==============================================================================

VALID_EXPORT_TABS = frozenset(
    {
        "home",
        "crm",
        "quotes",
        "projects",
        "qa",
        "finance",
        "governance",
        "audit",
        "settings",
    }
)

EXPORT_FILENAMES: Dict[str, str] = {
    "full": "Heimdall_OMS_Export.xlsx",
    "home": "Heimdall_Home_Operational_Gates.xlsx",
    "crm": "Heimdall_CRM_Leads_Accounts_Deals.xlsx",
    "quotes": "Heimdall_RFQs_Quotes.xlsx",
    "projects": "Heimdall_Projects_Execution.xlsx",
    "qa": "Heimdall_Changes_QA_Releases.xlsx",
    "finance": "Heimdall_Invoicing_Finance.xlsx",
    "governance": "Heimdall_Controls_Governance.xlsx",
    "audit": "Heimdall_WriteOnly_Audit_Trail.xlsx",
    "settings": "Heimdall_Settings_Profile.xlsx",
}

# ==============================================================================
# 6. TIME, SECURITY & DATABASE HELPERS
# ==============================================================================


def utc_now() -> datetime.datetime:
    """Return timezone-aware current UTC datetime."""
    return datetime.datetime.now(datetime.timezone.utc)


def utc_now_iso() -> str:
    """Return ISO-8601 UTC timestamp string (YYYY-MM-DDTHH:MM:SSZ)."""
    return utc_now().strftime("%Y-%m-%dT%H:%M:%SZ")


def today_iso() -> str:
    """Return current UTC calendar date (YYYY-MM-DD)."""
    return utc_now().strftime("%Y-%m-%d")


def add_months_iso(
    base_date: Optional[datetime.date] = None, months: int = COLD_RECHECK_MONTHS
) -> str:
    """Safely add calendar months to a date (clamping month-end days) and return YYYY-MM-DD."""
    dt = base_date or utc_now().date()
    zero_based_month = (dt.month - 1) + months
    target_year = dt.year + (zero_based_month // 12)
    target_month = (zero_based_month % 12) + 1
    max_day = calendar.monthrange(target_year, target_month)[1]
    target_day = min(dt.day, max_day)
    return datetime.date(target_year, target_month, target_day).isoformat()


def hash_password(password: str, salt: Optional[str] = None) -> str:
    """Create a salted PBKDF2-HMAC-SHA256 password hash string."""
    use_salt = salt or secrets.token_hex(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        use_salt.encode("utf-8"),
        PBKDF2_ITERATIONS,
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${use_salt}${derived.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify plaintext password against stored PBKDF2 hash in constant time."""
    if not password or not stored_hash:
        return False
    parts = stored_hash.split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
        return False
    try:
        iterations = int(parts[1])
        salt = parts[2]
        expected_hex = parts[3]
    except ValueError:
        return False
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations,
    ).hex()
    return hmac.compare_digest(derived, expected_hex)


def get_db_connection(db_path: str = DB_PATH) -> sqlite3.Connection:
    """Open SQLite connection with foreign-key enforcement and Row factory."""
    conn = sqlite3.connect(db_path, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def rows_to_dicts(rows: Iterable[sqlite3.Row]) -> List[Dict[str, Any]]:
    """Convert iterable of sqlite3.Row objects into plain dicts."""
    return [dict(r) for r in rows]


def log_audit(
    conn: sqlite3.Connection,
    actor_id: int,
    action: str,
    entity_type: str,
    entity_id: Optional[int],
    reference: str,
    details: str,
) -> None:
    """
    Append an immutable write-only data mutation entry to audit_trail.
    Strictly excludes login/logout events by design.
    """
    action_clean = (action or "").strip().upper()
    if action_clean in {"LOGIN", "LOGOUT", "AUTH_LOGIN", "AUTH_LOGOUT"}:
        return
    conn.execute(
        """
        INSERT INTO audit_trail (
            utc_timestamp, actor_id, action, entity_type, entity_id, reference, details
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            utc_now_iso(),
            actor_id,
            action_clean,
            entity_type.strip(),
            entity_id,
            reference.strip(),
            details.strip(),
        ),
    )


def get_client_catalog() -> Dict[str, Any]:
    """Return non-sensitive domain catalogs consumed by the frontend UI."""
    return {
        "app_name": APP_NAME,
        "app_title": APP_TITLE,
        "tagline": APP_TAGLINE,
        "organization": ORG_NAME,
        "process_standard": PROCESS_STANDARD,
        "control_baseline_count": CONTROL_BASELINE_COUNT,
        "lead_stages": list(LEAD_STAGES),
        "deal_stages": [dict(d) for d in DEAL_STAGES],
        "account_tiers": [dict(t) for t in ACCOUNT_TIERS],
        "currencies": list(CURRENCIES),
        "service_lines": list(SERVICE_LINES),
        "operational_gate_stages": list(OPERATIONAL_GATE_STAGES),
        "approval_statuses": list(APPROVAL_STATUSES),
        "project_delivery_statuses": list(PROJECT_DELIVERY_STATUSES),
        "invoice_billing_statuses": list(INVOICE_BILLING_STATUSES),
        "governance_categories": list(GOVERNANCE_CATEGORIES),
        "governance_statuses": list(GOVERNANCE_STATUSES),
        "priorities": list(PRIORITIES),
        "themes": [dict(t) for t in THEMES],
        "default_theme": DEFAULT_THEME,
        "password_min_length": PASSWORD_MIN_LENGTH,
    }


# ==============================================================================
# 7. PURE-STDLIB OPENXML (.XLSX) WORKBOOK GENERATOR
# ==============================================================================

_INVALID_XML_CHARS_RE = re.compile(r"[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]")
_INVALID_SHEET_CHARS_RE = re.compile(r"[\\/*?:\[\]]")


def _clean_xml_text(value: Any) -> str:
    """Sanitize and XML-escape cell strings for OOXML compliance."""
    if value is None:
        return ""
    text = str(value)
    text = _INVALID_XML_CHARS_RE.sub("", text)
    return xml_escape(text)


def _col_letter(col_idx: int) -> str:
    """Convert 1-based column index to Excel column letters (1 -> A, 27 -> AA)."""
    letters: List[str] = []
    n = col_idx
    while n > 0:
        n, rem = divmod(n - 1, 26)
        letters.append(chr(65 + rem))
    return "".join(reversed(letters))


def _sanitize_sheet_name(raw_name: str, used_names: set) -> str:
    """Produce a valid, unique Excel sheet name (<= 31 chars)."""
    cleaned = _INVALID_SHEET_CHARS_RE.sub(" ", (raw_name or "Sheet")).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)[:31] or "Sheet"
    candidate = cleaned
    suffix = 2
    while candidate.lower() in used_names:
        tag = f"_{suffix}"
        candidate = f"{cleaned[: 31 - len(tag)]}{tag}"
        suffix += 1
    used_names.add(candidate.lower())
    return candidate


def _build_worksheet_xml(headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> str:
    """Build a styled OOXML worksheet XML string with auto-sized column widths."""
    col_widths: List[int] = [max(len(str(h)) + 4, 12) for h in headers]
    for row in rows:
        for idx, val in enumerate(row):
            if idx < len(col_widths) and val is not None:
                width = min(max(len(str(val)) + 3, col_widths[idx]), 48)
                col_widths[idx] = width

    cols_xml_parts = [
        f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>'
        for i, w in enumerate(col_widths, start=1)
    ]
    cols_block = f"<cols>{''.join(cols_xml_parts)}</cols>" if cols_xml_parts else ""

    row_xml_parts: List[str] = []

    header_cells: List[str] = []
    for c_idx, heading in enumerate(headers, start=1):
        ref = f"{_col_letter(c_idx)}1"
        header_cells.append(
            f'<c r="{ref}" t="inlineStr" s="1"><is><t>{_clean_xml_text(heading)}</t></is></c>'
        )
    row_xml_parts.append(f'<row r="1" ht="22" customHeight="1">{"".join(header_cells)}</row>')

    for r_idx, row in enumerate(rows, start=2):
        cells: List[str] = []
        for c_idx, value in enumerate(row, start=1):
            ref = f"{_col_letter(c_idx)}{r_idx}"
            if value is None or value == "":
                cells.append(f'<c r="{ref}" s="0"/>')
            elif isinstance(value, (int, float)) and not isinstance(value, bool):
                cells.append(f'<c r="{ref}" s="0"><v>{value}</v></c>')
            else:
                cells.append(
                    f'<c r="{ref}" t="inlineStr" s="0">'
                    f"<is><t>{_clean_xml_text(value)}</t></is></c>"
                )
        row_xml_parts.append(f'<row r="{r_idx}">{"".join(cells)}</row>')

    last_col = _col_letter(max(len(headers), 1))
    last_row = max(len(rows) + 1, 1)
    dimension_ref = f"A1:{last_col}{last_row}"

    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'<dimension ref="{dimension_ref}"/>'
        "<sheetViews><sheetView workbookViewId=\"0\">"
        '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
        "</sheetView></sheetViews>"
        '<sheetFormatPr defaultRowHeight="18"/>'
        f"{cols_block}"
        f"<sheetData>{''.join(row_xml_parts)}</sheetData>"
        f'<autoFilter ref="A1:{last_col}{last_row}"/>'
        "</worksheet>"
    )


def build_xlsx_bytes(
    sheets: Sequence[Tuple[str, Sequence[str], Sequence[Sequence[Any]]]]
) -> bytes:
    """
    Generate a standards-compliant multi-sheet .xlsx binary payload using Python stdlib only.
    Each sheet tuple is: (sheet_name, headers, rows).
    """
    if not sheets:
        sheets = [("Export", ["Info"], [["No records available"]])]

    used_names: set = set()
    normalized_sheets: List[Tuple[str, Sequence[str], Sequence[Sequence[Any]]]] = []
    for name, headers, rows in sheets:
        safe_name = _sanitize_sheet_name(name, used_names)
        normalized_sheets.append((safe_name, headers, rows))

    content_types_overrides = [
        '<Override PartName="/xl/workbook.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
        '<Override PartName="/xl/styles.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>',
    ]
    workbook_sheets_xml: List[str] = []
    workbook_rels_xml: List[str] = [
        '<Relationship Id="rIdStyles" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
        'Target="styles.xml"/>'
    ]

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for idx, (sheet_name, headers, rows) in enumerate(normalized_sheets, start=1):
            sheet_path = f"xl/worksheets/sheet{idx}.xml"
            rel_id = f"rId{idx}"
            content_types_overrides.append(
                f'<Override PartName="/{sheet_path}" '
                'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            )
            workbook_sheets_xml.append(
                f'<sheet name="{_clean_xml_text(sheet_name)}" sheetId="{idx}" r:id="{rel_id}"/>'
            )
            workbook_rels_xml.append(
                f'<Relationship Id="{rel_id}" '
                'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
                f'Target="worksheets/sheet{idx}.xml"/>'
            )
            zf.writestr(sheet_path, _build_worksheet_xml(headers, rows).encode("utf-8"))

        content_types_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" '
            'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            f"{''.join(content_types_overrides)}"
            "</Types>"
        )

        root_rels_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            'Target="xl/workbook.xml"/>'
            "</Relationships>"
        )

        workbook_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f"<sheets>{''.join(workbook_sheets_xml)}</sheets>"
            "</workbook>"
        )

        workbook_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f"{''.join(workbook_rels_xml)}"
            "</Relationships>"
        )

        styles_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            "<fonts count=\"2\">"
            '<font><sz val="10"/><color rgb="FF1E2430"/><name val="Calibri"/></font>'
            '<font><b/><sz val="10"/><color rgb="FFF8FAFC"/><name val="Calibri"/></font>'
            "</fonts>"
            "<fills count=\"3\">"
            '<fill><patternFill patternType="none"/></fill>'
            '<fill><patternFill patternType="gray125"/></fill>'
            '<fill><patternFill patternType="solid">'
            '<fgColor rgb="FF1E2430"/><bgColor indexed="64"/></patternFill></fill>'
            "</fills>"
            "<borders count=\"2\">"
            "<border><left/><right/><top/><bottom/><diagonal/></border>"
            '<border><left style="thin"><color rgb="FFD0D7E2"/></left>'
            '<right style="thin"><color rgb="FFD0D7E2"/></right>'
            '<top style="thin"><color rgb="FFD0D7E2"/></top>'
            '<bottom style="medium"><color rgb="FFDFB03C"/></bottom>'
            "<diagonal/></border>"
            "</borders>"
            "<cellStyleXfs count=\"1\">"
            '<xf numFmtId="0" fontId="0" fillId="0" borderId="0"/>'
            "</cellStyleXfs>"
            "<cellXfs count=\"2\">"
            '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
            '<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" '
            'applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1">'
            '<alignment horizontal="left" vertical="center"/>'
            "</xf>"
            "</cellXfs>"
            "</styleSheet>"
        )

        zf.writestr("[Content_Types].xml", content_types_xml.encode("utf-8"))
        zf.writestr("_rels/.rels", root_rels_xml.encode("utf-8"))
        zf.writestr("xl/workbook.xml", workbook_xml.encode("utf-8"))
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels.encode("utf-8"))
        zf.writestr("xl/styles.xml", styles_xml.encode("utf-8"))

    return buffer.getvalue()
