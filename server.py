"""
HEIMDALL OMS — Threaded HTTP API, Session Auth, Maker-Checker & XLSX Server
Organization: Valad Infotech (Valad_Systems_and_Processes_V2.1)
Tagline: THE GUARDIAN THAT SEES ALL
"""

from __future__ import annotations

import datetime
import hashlib
import hmac
import json
import os
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Optional, Tuple
from urllib.parse import parse_qs, unquote, urlparse

from config import (
    AUTHORIZED_USERNAMES,
    BASE_DIR,
    CONTENT_TYPES,
    DB_PATH,
    EXPORT_FILENAMES,
    PASSWORD_MIN_LENGTH,
    SERVER_HOST,
    SERVER_PORT,
    SESSION_COOKIE_NAME,
    SESSION_TTL_SECONDS,
    STATIC_FILES,
    THEME_IDS,
    VALID_EXPORT_TABS,
    get_client_catalog,
    get_db_connection,
    hash_password,
    log_audit,
    utc_now_iso,
    verify_password,
)
from operations import (
    create_change_order,
    create_gate_record,
    create_governance_item,
    create_invoice,
    create_project,
    create_qa_release,
    decide_change_order,
    decide_gate_record,
    decide_invoice,
    decide_project_clearance,
    decide_qa_release,
    generate_xlsx_export,
    get_home_summary,
    list_audit_trail,
    list_change_orders,
    list_gate_records,
    list_governance_items,
    list_invoices,
    list_projects,
    list_qa_releases,
    update_project_delivery_status,
)
from sales import (
    ConflictError,
    PermissionError,
    ValidationError,
    assign_target_amount,
    create_account,
    create_deal,
    create_lead,
    create_quote,
    decide_quote_approval,
    delete_account,
    delete_deal,
    delete_lead,
    get_crm_summary,
    list_accounts,
    list_deals,
    list_leads,
    list_quotes,
    update_account_tier,
    update_deal_stage,
    update_lead_stage,
)
from seed import seed_database


class SessionStore:
    """Thread-safe in-memory session registry backed by SQLite-verified users."""

    def __init__(self, ttl_seconds: int = SESSION_TTL_SECONDS) -> None:
        self._ttl = ttl_seconds
        self._lock = threading.Lock()
        self._secret = secrets.token_bytes(32)
        self._sessions: Dict[str, Dict[str, Any]] = {}

    def _sign_token(self, raw_token: str) -> str:
        sig = hmac.new(
            self._secret, raw_token.encode("utf-8"), hashlib.sha256
        ).hexdigest()[:24]
        return f"{raw_token}.{sig}"

    def _verify_signed_token(self, cookie_val: str) -> Optional[str]:
        if not cookie_val or "." not in cookie_val:
            return None
        raw_token, sig = cookie_val.rsplit(".", 1)
        expected = hmac.new(
            self._secret, raw_token.encode("utf-8"), hashlib.sha256
        ).hexdigest()[:24]
        if not hmac.compare_digest(sig, expected):
            return None
        return raw_token

    def create_session(self, user_row: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
        now_ts = datetime.datetime.now(datetime.timezone.utc).timestamp()
        raw_token = secrets.token_urlsafe(24)
        signed = self._sign_token(raw_token)
        record = {
            "user_id": int(user_row["user_id"]),
            "username": str(user_row["username"]),
            "full_name": str(user_row["full_name"]),
            "role_title": str(user_row["role_title"]),
            "access_level": str(user_row["access_level"]),
            "created_at": now_ts,
            "expires_at": now_ts + self._ttl,
        }
        with self._lock:
            self._purge_expired_locked(now_ts)
            self._sessions[raw_token] = record
        return signed, dict(record)

    def get_session(self, cookie_val: Optional[str]) -> Optional[Dict[str, Any]]:
        if not cookie_val:
            return None
        raw_token = self._verify_signed_token(cookie_val)
        if not raw_token:
            return None
        now_ts = datetime.datetime.now(datetime.timezone.utc).timestamp()
        with self._lock:
            self._purge_expired_locked(now_ts)
            rec = self._sessions.get(raw_token)
            if not rec:
                return None
            rec["expires_at"] = now_ts + self._ttl
            return dict(rec)

    def revoke_session(self, cookie_val: Optional[str]) -> None:
        raw_token = self._verify_signed_token(cookie_val or "")
        if not raw_token:
            return
        with self._lock:
            self._sessions.pop(raw_token, None)

    def refresh_user_profile(self, user_id: int, updated_user: Dict[str, Any]) -> None:
        with self._lock:
            for rec in self._sessions.values():
                if int(rec["user_id"]) == int(user_id):
                    for key in ("full_name", "role_title", "access_level"):
                        if key in updated_user and updated_user[key] is not None:
                            rec[key] = str(updated_user[key])

    def _purge_expired_locked(self, now_ts: float) -> None:
        expired = [k for k, v in self._sessions.items() if v["expires_at"] <= now_ts]
        for k in expired:
            self._sessions.pop(k, None)


class HeimdallHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(
        self,
        server_address: Tuple[str, int],
        handler_cls: type,
        db_path: str,
        session_store: SessionStore,
    ) -> None:
        self.db_path = db_path
        self.session_store = session_store
        super().__init__(server_address, handler_cls)


def _extract_cookie(cookie_header: Optional[str], name: str) -> Optional[str]:
    if not cookie_header:
        return None
    for chunk in cookie_header.split(";"):
        part = chunk.strip()
        if "=" in part:
            k, v = part.split("=", 1)
            if k.strip() == name:
                return v.strip()
    return None


def _parse_id_from_path(path: str, prefix: str, suffix: str = "") -> Optional[int]:
    if not path.startswith(prefix):
        return None
    remainder = path[len(prefix) :]
    if suffix:
        if not remainder.endswith(suffix):
            return None
        remainder = remainder[: -len(suffix)]
    if "/" in remainder or not remainder.isdigit():
        return None
    return int(remainder)


class HeimdallRequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    @property
    def store(self) -> SessionStore:
        return self.server.session_store  # type: ignore[attr-defined]

    @property
    def db_path(self) -> str:
        return self.server.db_path  # type: ignore[attr-defined]

    def log_message(self, fmt: str, *args: Any) -> None:
        print(f"[HEIMDALL] {self.address_string()} - {fmt % args}")

    def _get_current_user(self, conn: Any) -> Optional[Dict[str, Any]]:
        cookie_val = _extract_cookie(
            self.headers.get("Cookie"), SESSION_COOKIE_NAME
        )
        sess = self.store.get_session(cookie_val)
        if not sess:
            return None
        row = conn.execute(
            """
            SELECT user_id, username, full_name, role_title, access_level, is_active
            FROM users
            WHERE user_id = ? AND is_active = 1
            """,
            (sess["user_id"],),
        ).fetchone()
        if not row or str(row["username"]) not in AUTHORIZED_USERNAMES:
            return None
        pref = conn.execute(
            "SELECT theme_key FROM user_preferences WHERE user_id = ?",
            (int(row["user_id"]),),
        ).fetchone()
        return {
            "user_id": int(row["user_id"]),
            "username": str(row["username"]),
            "full_name": str(row["full_name"]),
            "role_title": str(row["role_title"]),
            "access_level": str(row["access_level"]),
            "theme_key": str(pref["theme_key"]) if pref else "theme-obsidian",
        }

    def _read_json_body(self) -> Dict[str, Any]:
        length_header = self.headers.get("Content-Length")
        if not length_header:
            return {}
        try:
            length = int(length_header)
        except ValueError:
            raise ValidationError("Invalid Content-Length header.")
        if length <= 0:
            return {}
        if length > 2_000_000:
            raise ValidationError("Request payload exceeds size limit.")
        raw = self.rfile.read(length)
        if not raw:
            return {}
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ValidationError("Malformed JSON payload.")
        if not isinstance(parsed, dict):
            raise ValidationError("JSON body must be an object.")
        return parsed

    def _send_json(
        self,
        status_code: int,
        payload: Dict[str, Any],
        extra_headers: Optional[Dict[str, str]] = None,
    ) -> None:
        body = json.dumps(payload, default=str).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if extra_headers:
            for hk, hv in extra_headers.items():
                self.send_header(hk, hv)
        self.end_headers()
        self.wfile.write(body)

    def _send_bytes(
        self,
        status_code: int,
        content_type: str,
        data: bytes,
        extra_headers: Optional[Dict[str, str]] = None,
    ) -> None:
        self.send_response(status_code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        if extra_headers:
            for hk, hv in extra_headers.items():
                self.send_header(hk, hv)
        self.end_headers()
        self.wfile.write(data)

    def _serve_static_file(self, rel_filename: str) -> None:
        target_path = os.path.abspath(os.path.join(BASE_DIR, rel_filename))
        if not target_path.startswith(os.path.abspath(BASE_DIR) + os.sep):
            self._send_json(403, {"error": "Forbidden path."})
            return
        if not os.path.isfile(target_path):
            self._send_json(404, {"error": f"Static asset '{rel_filename}' not found."})
            return
        ext = os.path.splitext(target_path)[1].lower()
        ctype = CONTENT_TYPES.get(ext, "application/octet-stream")
        with open(target_path, "rb") as fp:
            raw = fp.read()
        cache_hdr = (
            "public, max-age=300" if ext in {".css", ".js"} else "no-cache"
        )
        self._send_bytes(200, ctype, raw, {"Cache-Control": cache_hdr})

    def _require_auth(self, conn: Any) -> Optional[Dict[str, Any]]:
        user = self._get_current_user(conn)
        if not user:
            self._send_json(401, {"error": "Authentication required."})
            return None
        return user

    def _require_approver(self, user: Dict[str, Any]) -> None:
        """Strictly enforce approval authority for Syed (syed.gm) and Akshay (akshay.agm)."""
        if user.get("username") not in AUTHORIZED_USERNAMES or user.get(
            "access_level"
        ) not in {"GM_APPROVER", "AGM_APPROVER"}:
            raise PermissionError(
                "Approval sign-off is restricted exclusively to authorized executives."
            )

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        query = parse_qs(parsed.query)

        if path in STATIC_FILES:
            self._serve_static_file(STATIC_FILES[path])
            return

        conn = get_db_connection(self.db_path)
        try:
            if path == "/api/health":
                self._send_json(
                    200,
                    {
                        "status": "ok",
                        "service": "HEIMDALL OMS",
                        "timestamp": utc_now_iso(),
                    },
                )
                return

            if path == "/api/catalog":
                self._send_json(200, get_client_catalog())
                return

            if path == "/api/auth/session":
                user = self._get_current_user(conn)
                if not user:
                    self._send_json(200, {"authenticated": False, "user": None})
                    return
                self._send_json(200, {"authenticated": True, "user": user})
                return

            user = self._require_auth(conn)
            if not user:
                return

            if path == "/api/home/summary":
                self._send_json(200, get_home_summary(conn))
                return

            if path == "/api/gates":
                self._send_json(200, {"items": list_gate_records(conn)})
                return

            if path == "/api/crm/summary":
                self._send_json(200, get_crm_summary(conn))
                return

            if path == "/api/crm/accounts":
                self._send_json(200, {"items": list_accounts(conn)})
                return

            if path == "/api/crm/leads":
                self._send_json(200, {"items": list_leads(conn)})
                return

            if path == "/api/crm/deals":
                self._send_json(200, {"items": list_deals(conn)})
                return

            if path == "/api/quotes":
                self._send_json(200, {"items": list_quotes(conn)})
                return

            if path == "/api/projects":
                self._send_json(200, {"items": list_projects(conn)})
                return

            if path == "/api/change-orders":
                self._send_json(200, {"items": list_change_orders(conn)})
                return

            if path == "/api/qa-releases":
                self._send_json(200, {"items": list_qa_releases(conn)})
                return

            if path == "/api/invoices":
                self._send_json(200, {"items": list_invoices(conn)})
                return

            if path == "/api/governance":
                self._send_json(200, {"items": list_governance_items(conn)})
                return

            if path == "/api/audit":
                lim_raw = query.get("limit", ["250"])[0]
                try:
                    limit_val = int(lim_raw)
                except ValueError:
                    limit_val = 250
                self._send_json(200, {"items": list_audit_trail(conn, limit=limit_val)})
                return

            if path == "/api/export/xlsx":
                xlsx_bytes = generate_xlsx_export(conn, scope="full", current_user=user)
                filename = EXPORT_FILENAMES["full"]
                self._send_bytes(
                    200,
                    CONTENT_TYPES[".xlsx"],
                    xlsx_bytes,
                    {
                        "Content-Disposition": f'attachment; filename="{filename}"',
                        "Cache-Control": "no-store",
                    },
                )
                return

            if path.startswith("/api/export/xlsx/"):
                tab_key = path[len("/api/export/xlsx/") :].strip().lower()
                if tab_key not in VALID_EXPORT_TABS:
                    self._send_json(
                        400, {"error": f"Unsupported export tab '{tab_key}'."}
                    )
                    return
                xlsx_bytes = generate_xlsx_export(
                    conn, scope=tab_key, current_user=user
                )
                filename = EXPORT_FILENAMES.get(tab_key, f"Heimdall_{tab_key}.xlsx")
                self._send_bytes(
                    200,
                    CONTENT_TYPES[".xlsx"],
                    xlsx_bytes,
                    {
                        "Content-Disposition": f'attachment; filename="{filename}"',
                        "Cache-Control": "no-store",
                    },
                )
                return

            self._send_json(404, {"error": "Endpoint not found."})
        except ValidationError as exc:
            self._send_json(400, {"error": str(exc)})
        except PermissionError as exc:
            self._send_json(403, {"error": str(exc)})
        except ConflictError as exc:
            self._send_json(409, {"error": str(exc)})
        except Exception as exc:
            self._send_json(500, {"error": f"Internal server error: {exc}"})
        finally:
            conn.close()

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        conn = get_db_connection(self.db_path)
        try:
            payload = self._read_json_body()

            # 1. Login (exclusively for syed.gm and akshay.agm; never logged to audit_trail)
            if path == "/api/auth/login":
                username = str(payload.get("username") or "").strip().lower()
                password = str(payload.get("password") or "")
                if username not in AUTHORIZED_USERNAMES:
                    self._send_json(401, {"error": "Invalid User ID or password."})
                    return
                row = conn.execute(
                    """
                    SELECT user_id, username, password_hash, full_name,
                           role_title, access_level, is_active
                    FROM users
                    WHERE LOWER(username) = ? AND is_active = 1
                    """,
                    (username,),
                ).fetchone()
                if not row or not verify_password(password, str(row["password_hash"])):
                    self._send_json(401, {"error": "Invalid User ID or password."})
                    return

                pref = conn.execute(
                    "SELECT theme_key FROM user_preferences WHERE user_id = ?",
                    (int(row["user_id"]),),
                ).fetchone()
                signed_cookie, sess_info = self.store.create_session(dict(row))
                cookie_header = (
                    f"{SESSION_COOKIE_NAME}={signed_cookie}; Path=/; "
                    f"HttpOnly; SameSite=Lax; Max-Age={SESSION_TTL_SECONDS}"
                )
                self._send_json(
                    200,
                    {
                        "authenticated": True,
                        "user": {
                            "user_id": int(row["user_id"]),
                            "username": str(row["username"]),
                            "full_name": str(row["full_name"]),
                            "role_title": str(row["role_title"]),
                            "access_level": str(row["access_level"]),
                            "theme_key": str(pref["theme_key"])
                            if pref
                            else "theme-obsidian",
                        },
                        "expires_at": sess_info["expires_at"],
                    },
                    {"Set-Cookie": cookie_header},
                )
                return

            # 2. Logout (never logged to audit_trail)
            if path == "/api/auth/logout":
                cookie_val = _extract_cookie(
                    self.headers.get("Cookie"), SESSION_COOKIE_NAME
                )
                self.store.revoke_session(cookie_val)
                clear_cookie = (
                    f"{SESSION_COOKIE_NAME}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0"
                )
                self._send_json(
                    200,
                    {"authenticated": False, "message": "Signed out."},
                    {"Set-Cookie": clear_cookie},
                )
                return

            user = self._require_auth(conn)
            if not user:
                return
            actor_id = int(user["user_id"])

            # 3. Self-service password change (inside Settings)
            if path == "/api/auth/change-password":
                current_pw = str(payload.get("current_password") or "")
                new_pw = str(payload.get("new_password") or "")
                confirm_pw = str(payload.get("confirm_password") or "")

                if not current_pw:
                    raise ValidationError("Current password is required.")
                if len(new_pw) < PASSWORD_MIN_LENGTH:
                    raise ValidationError(
                        f"New password must be at least {PASSWORD_MIN_LENGTH} characters."
                    )
                if new_pw != confirm_pw:
                    raise ValidationError("New password and confirmation do not match.")
                if current_pw == new_pw:
                    raise ValidationError(
                        "New password must be different from your current password."
                    )

                db_user = conn.execute(
                    """
                    SELECT user_id, username, password_hash, full_name, role_title, access_level
                    FROM users
                    WHERE user_id = ?
                    """,
                    (actor_id,),
                ).fetchone()
                if not db_user or not verify_password(
                    current_pw, str(db_user["password_hash"])
                ):
                    raise ValidationError("Current password is incorrect.")

                now_iso = utc_now_iso()
                new_hash = hash_password(new_pw)
                conn.execute(
                    "UPDATE users SET password_hash = ?, updated_at = ? WHERE user_id = ?",
                    (new_hash, now_iso, actor_id),
                )
                log_audit(
                    conn=conn,
                    actor_id=actor_id,
                    action="CHANGE_PASSWORD",
                    entity_type="user",
                    entity_id=actor_id,
                    reference=str(db_user["username"]),
                    details="Updated account password credentials",
                )
                conn.commit()
                self.store.refresh_user_profile(actor_id, dict(db_user))
                self._send_json(
                    200,
                    {"status": "ok", "message": "Password updated successfully."},
                )
                return

            # 4. Theme preference persistence (Settings)
            if path == "/api/preferences/theme":
                theme_key = str(payload.get("theme_key") or "").strip()
                if theme_key not in THEME_IDS:
                    raise ValidationError(f"Unsupported theme '{theme_key}'.")
                now_iso = utc_now_iso()
                conn.execute(
                    """
                    INSERT INTO user_preferences (user_id, theme_key, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(user_id) DO UPDATE SET
                        theme_key = excluded.theme_key,
                        updated_at = excluded.updated_at
                    """,
                    (actor_id, theme_key, now_iso),
                )
                log_audit(
                    conn=conn,
                    actor_id=actor_id,
                    action="UPDATE_THEME",
                    entity_type="user_preference",
                    entity_id=actor_id,
                    reference=f"USER-{actor_id}",
                    details=f"Switched UI theme to '{theme_key}'",
                )
                conn.commit()
                self.store.refresh_user_profile(actor_id, user)
                self._send_json(200, {"status": "ok", "theme_key": theme_key})
                return

            # 5. Operational Gates
            if path == "/api/gates":
                created = create_gate_record(conn, actor_id, payload)
                self._send_json(201, {"item": created})
                return

            gate_dec_id = _parse_id_from_path(path, "/api/gates/", "/decision")
            if gate_dec_id is not None:
                self._require_approver(user)
                decision = str(payload.get("decision") or "").strip()
                if decision.lower() not in {"approve", "reject"}:
                    raise ValidationError("Decision must be 'approve' or 'reject'.")
                updated = decide_gate_record(conn, actor_id, gate_dec_id, decision)
                self._send_json(200, {"item": updated})
                return

            # 6. CRM: Accounts, Leads, Deals & Amount Assignment
            if path == "/api/crm/accounts":
                created = create_account(conn, actor_id, payload)
                self._send_json(201, {"item": created})
                return

            acc_tier_id = _parse_id_from_path(path, "/api/crm/accounts/", "/tier")
            if acc_tier_id is not None:
                updated = update_account_tier(conn, actor_id, acc_tier_id, payload)
                self._send_json(200, {"item": updated})
                return

            if path == "/api/crm/leads":
                created = create_lead(conn, actor_id, payload)
                self._send_json(201, {"item": created})
                return

            lead_stg_id = _parse_id_from_path(path, "/api/crm/leads/", "/stage")
            if lead_stg_id is not None:
                updated = update_lead_stage(conn, actor_id, lead_stg_id, payload)
                self._send_json(200, {"item": updated})
                return

            if path == "/api/crm/deals":
                created = create_deal(conn, actor_id, payload)
                self._send_json(201, {"item": created})
                return

            deal_stg_id = _parse_id_from_path(path, "/api/crm/deals/", "/stage")
            if deal_stg_id is not None:
                updated = update_deal_stage(conn, actor_id, deal_stg_id, payload)
                self._send_json(200, {"item": updated})
                return

            if path == "/api/crm/assign-amount":
                result = assign_target_amount(conn, actor_id, payload)
                self._send_json(200, {"result": result})
                return

            # 7. Quotes
            if path == "/api/quotes":
                created = create_quote(conn, actor_id, payload)
                self._send_json(201, {"item": created})
                return

            quote_dec_id = _parse_id_from_path(path, "/api/quotes/", "/decision")
            if quote_dec_id is not None:
                self._require_approver(user)
                decision = str(payload.get("decision") or "").strip()
                if decision.lower() not in {"approve", "reject"}:
                    raise ValidationError("Decision must be 'approve' or 'reject'.")
                updated = decide_quote_approval(conn, actor_id, quote_dec_id, decision)
                self._send_json(200, {"item": updated})
                return

            # 8. Projects
            if path == "/api/projects":
                created = create_project(conn, actor_id, payload)
                self._send_json(201, {"item": created})
                return

            proj_clr_id = _parse_id_from_path(path, "/api/projects/", "/clearance")
            if proj_clr_id is not None:
                self._require_approver(user)
                decision = str(payload.get("decision") or "").strip()
                if decision.lower() not in {"approve", "reject"}:
                    raise ValidationError("Decision must be 'approve' or 'reject'.")
                updated = decide_project_clearance(
                    conn, actor_id, proj_clr_id, decision
                )
                self._send_json(200, {"item": updated})
                return

            proj_sts_id = _parse_id_from_path(path, "/api/projects/", "/status")
            if proj_sts_id is not None:
                updated = update_project_delivery_status(
                    conn, actor_id, proj_sts_id, payload
                )
                self._send_json(200, {"item": updated})
                return

            # 9. Change Orders & QA Releases
            if path == "/api/change-orders":
                created = create_change_order(conn, actor_id, payload)
                self._send_json(201, {"item": created})
                return

            co_dec_id = _parse_id_from_path(path, "/api/change-orders/", "/decision")
            if co_dec_id is not None:
                self._require_approver(user)
                decision = str(payload.get("decision") or "").strip()
                if decision.lower() not in {"approve", "reject"}:
                    raise ValidationError("Decision must be 'approve' or 'reject'.")
                updated = decide_change_order(conn, actor_id, co_dec_id, decision)
                self._send_json(200, {"item": updated})
                return

            if path == "/api/qa-releases":
                created = create_qa_release(conn, actor_id, payload)
                self._send_json(201, {"item": created})
                return

            qa_dec_id = _parse_id_from_path(path, "/api/qa-releases/", "/decision")
            if qa_dec_id is not None:
                self._require_approver(user)
                decision = str(payload.get("decision") or "").strip()
                if decision.lower() not in {"approve", "reject"}:
                    raise ValidationError("Decision must be 'approve' or 'reject'.")
                updated = decide_qa_release(conn, actor_id, qa_dec_id, decision)
                self._send_json(200, {"item": updated})
                return

            # 10. Invoices
            if path == "/api/invoices":
                created = create_invoice(conn, actor_id, payload)
                self._send_json(201, {"item": created})
                return

            inv_dec_id = _parse_id_from_path(path, "/api/invoices/", "/decision")
            if inv_dec_id is not None:
                self._require_approver(user)
                decision = str(payload.get("decision") or "").strip()
                if decision.lower() not in {"approve", "reject"}:
                    raise ValidationError("Decision must be 'approve' or 'reject'.")
                updated = decide_invoice(conn, actor_id, inv_dec_id, decision)
                self._send_json(200, {"item": updated})
                return

            # 11. Governance
            if path == "/api/governance":
                created = create_governance_item(conn, actor_id, payload)
                self._send_json(201, {"item": created})
                return

            self._send_json(404, {"error": "Endpoint not found."})
        except ValidationError as exc:
            self._send_json(400, {"error": str(exc)})
        except PermissionError as exc:
            self._send_json(403, {"error": str(exc)})
        except ConflictError as exc:
            self._send_json(409, {"error": str(exc)})
        except Exception as exc:
            self._send_json(500, {"error": f"Internal server error: {exc}"})
        finally:
            conn.close()

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        conn = get_db_connection(self.db_path)
        try:
            user = self._require_auth(conn)
            if not user:
                return
            actor_id = int(user["user_id"])

            acc_id = _parse_id_from_path(path, "/api/crm/accounts/")
            if acc_id is not None:
                res = delete_account(conn, actor_id, acc_id)
                self._send_json(200, res)
                return

            lead_id = _parse_id_from_path(path, "/api/crm/leads/")
            if lead_id is not None:
                res = delete_lead(conn, actor_id, lead_id)
                self._send_json(200, res)
                return

            deal_id = _parse_id_from_path(path, "/api/crm/deals/")
            if deal_id is not None:
                res = delete_deal(conn, actor_id, deal_id)
                self._send_json(200, res)
                return

            self._send_json(404, {"error": "Endpoint not found."})
        except ValidationError as exc:
            self._send_json(400, {"error": str(exc)})
        except PermissionError as exc:
            self._send_json(403, {"error": str(exc)})
        except ConflictError as exc:
            self._send_json(409, {"error": str(exc)})
        except Exception as exc:
            self._send_json(500, {"error": f"Internal server error: {exc}"})
        finally:
            conn.close()


def run_server(
    host: str = SERVER_HOST,
    port: int = SERVER_PORT,
    db_path: str = DB_PATH,
) -> None:
    """Seed the database idempotently and run the threaded HTTP server."""
    seed_database(db_path)
    store = SessionStore(ttl_seconds=SESSION_TTL_SECONDS)

    def handler_factory(*args: Any, **kwargs: Any) -> HeimdallRequestHandler:
        return HeimdallRequestHandler(*args, **kwargs)

    httpd = HeimdallHTTPServer((host, port), handler_factory, db_path, store)
    print(f"HEIMDALL OMS running at http://{host}:{port}/")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nHEIMDALL OMS server stopping...")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    run_server()
