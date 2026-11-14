"""
Support tickets and dispute resolution service for PlayOrderBot.
"""

from datetime import datetime
import logging
from typing import Any, Dict, List, Optional, Tuple
import uuid
from app.database.connection import Database

logger = logging.getLogger("PlayOrderBot.Services.Support")


class SupportService:
    _runtime_tickets: List[Dict[str, Any]] = []
    _runtime_disputes: List[Dict[str, Any]] = []

    def __init__(self, db: Optional[Database] = None, firestore_repo: Optional[Any] = None) -> None:
        self.db = db
        self.firestore_repo = firestore_repo

    def create_ticket(
        self, user_id: int, subject: str, message: str
    ) -> Dict[str, Any]:
        ticket_code = f"TKT-{uuid.uuid4().hex[:8].upper()}"
        ticket_dict = {
            "id": len(self._runtime_tickets) + 1,
            "ticket_code": ticket_code,
            "user_id": user_id,
            "subject": subject.strip(),
            "message": message.strip(),
            "status": "OPEN",
            "admin_reply": None,
            "created_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
        }
        self._runtime_tickets.append(ticket_dict)
        if self.firestore_repo is not None:
            try:
                self.firestore_repo.create_support_ticket(
                    ticket_code=ticket_code,
                    user_id=user_id,
                    telegram_id=user_id,
                    message=message.strip(),
                    subject=subject.strip(),
                )
            except Exception:
                pass
        if self.db is not None:
            try:
                with self.db.transaction() as conn:
                    cursor = conn.execute(
                        """
                        INSERT INTO support_tickets (ticket_code, user_id, subject, message, status)
                        VALUES (?, ?, ?, ?, 'OPEN');
                        """,
                        (ticket_code, user_id, subject.strip(), message.strip()),
                    )
                    new_id = cursor.lastrowid
                    row = conn.execute("SELECT * FROM support_tickets WHERE id = ?;", (new_id,)).fetchone()
                    return dict(row)
            except Exception:
                pass
        return ticket_dict

    def list_user_tickets(self, user_id: int, limit: int = 5) -> List[Dict[str, Any]]:
        if self.firestore_repo is not None:
            try:
                tix = self.firestore_repo.list_user_support_tickets(user_id, limit=limit)
                if tix:
                    return tix
            except Exception:
                pass
        if self.db is None:
            user_tix = [t for t in self._runtime_tickets if t["user_id"] == user_id]
            return list(reversed(user_tix[-limit:]))
        try:
            with self.db.get_connection() as conn:
                cursor = conn.execute(
                    "SELECT * FROM support_tickets WHERE user_id = ? ORDER BY created_at DESC LIMIT ?;",
                    (user_id, limit),
                )
                return [dict(r) for r in cursor.fetchall()]
        except Exception:
            user_tix = [t for t in self._runtime_tickets if t["user_id"] == user_id]
            return list(reversed(user_tix[-limit:]))

    def list_open_tickets(self, limit: int = 20) -> List[Dict[str, Any]]:
        if self.firestore_repo is not None:
            try:
                tix = self.firestore_repo.list_open_support_tickets()
                if tix:
                    return tix[:limit]
            except Exception:
                pass
        if self.db is None:
            return [t for t in self._runtime_tickets if t["status"] == "OPEN"][:limit]
        try:
            with self.db.get_connection() as conn:
                cursor = conn.execute(
                    """
                    SELECT t.*, u.telegram_id, u.username
                    FROM support_tickets t
                    JOIN users u ON t.user_id = u.id
                    WHERE t.status = 'OPEN'
                    ORDER BY t.created_at ASC
                    LIMIT ?;
                    """,
                    (limit,),
                )
                return [dict(r) for r in cursor.fetchall()]
        except Exception:
            return [t for t in self._runtime_tickets if t["status"] == "OPEN"][:limit]

    def admin_reply_ticket(
        self, ticket_code: str, admin_telegram_id: int, reply: str
    ) -> bool:
        for t in self._runtime_tickets:
            if t["ticket_code"] == ticket_code:
                t["admin_reply"] = reply.strip()
                t["status"] = "RESOLVED"
        if self.firestore_repo is not None:
            try:
                self.firestore_repo.resolve_support_ticket(ticket_code, admin_telegram_id, reply)
            except Exception:
                pass
        if self.db is not None:
            try:
                with self.db.transaction() as conn:
                    cursor = conn.execute(
                        """
                        UPDATE support_tickets
                        SET admin_reply = ?, replied_by = ?, replied_at = CURRENT_TIMESTAMP, status = 'RESOLVED'
                        WHERE ticket_code = ?;
                        """,
                        (reply.strip(), admin_telegram_id, ticket_code),
                    )
                    return cursor.rowcount > 0
            except Exception:
                pass
        return True

    def create_dispute(
        self,
        order_id: int,
        user_id: int,
        reason: str,
        order_code: Optional[str] = None,
        order_id_normalized: Optional[str] = None,
        telegram_id: Optional[int] = None,
        username: Optional[str] = None,
    ) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        dispute_code = f"DSP-{uuid.uuid4().hex[:8].upper()}"
        dispute_dict = {
            "id": len(self._runtime_disputes) + 1,
            "dispute_code": dispute_code,
            "order_id": order_id,
            "user_id": user_id,
            "reason": reason.strip(),
            "status": "OPEN",
            "order_code": order_code or f"ORD-{order_id}",
            "order_id_normalized": order_id_normalized,
            "telegram_id": telegram_id,
            "username": username,
            "created_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
        }
        self._runtime_disputes.append(dispute_dict)
        if self.firestore_repo is not None:
            try:
                self.firestore_repo.create_dispute(dispute_dict)
            except Exception as exc:
                logger.warning("Firestore create_dispute error: %s", exc)
        if self.db is not None:
            try:
                with self.db.transaction() as conn:
                    cursor = conn.execute(
                        """
                        INSERT INTO disputes (dispute_code, order_id, user_id, reason, status)
                        VALUES (?, ?, ?, ?, 'OPEN');
                        """,
                        (dispute_code, order_id, user_id, reason.strip()),
                    )
                    new_id = cursor.lastrowid
                    row = conn.execute("SELECT * FROM disputes WHERE id = ?;", (new_id,)).fetchone()
                    res = dict(row)
                    res["order_code"] = dispute_dict["order_code"]
                    res["telegram_id"] = dispute_dict["telegram_id"]
                    res["username"] = dispute_dict["username"]
                    return True, "SUCCESS", res
            except Exception as exc:
                logger.warning("DB create_dispute error: %s", exc)
        return True, "SUCCESS", dispute_dict

    def get_dispute_by_order(self, order_id_or_code: Any) -> Optional[Dict[str, Any]]:
        """Checks if an active/open dispute exists for the given order_id or order_code."""
        if self.firestore_repo is not None:
            try:
                d = self.firestore_repo.get_dispute_by_order(order_id_or_code)
                if d:
                    return d
            except Exception:
                pass
        s_val = str(order_id_or_code).strip()
        for d in self._runtime_disputes:
            if (str(d.get("order_id")) == s_val or str(d.get("order_code")) == s_val) and d.get("status") == "OPEN":
                return d
        if self.db is not None:
            try:
                with self.db.get_connection() as conn:
                    cursor = conn.execute(
                        """
                        SELECT d.*, o.order_code
                        FROM disputes d
                        LEFT JOIN orders o ON d.order_id = o.id
                        WHERE (d.order_id = ? OR o.order_code = ?) AND d.status = 'OPEN'
                        ORDER BY d.created_at DESC
                        LIMIT 1;
                        """,
                        (s_val, s_val),
                    )
                    row = cursor.fetchone()
                    if row:
                        return dict(row)
            except Exception:
                pass
        return None

    def list_open_disputes(self, limit: int = 20) -> List[Dict[str, Any]]:
        if self.firestore_repo is not None:
            try:
                disputes = self.firestore_repo.list_open_disputes(limit=limit)
                if disputes:
                    return disputes
            except Exception:
                pass
        if self.db is None:
            return [d for d in self._runtime_disputes if d["status"] == "OPEN"][:limit]
        try:
            with self.db.get_connection() as conn:
                cursor = conn.execute(
                    """
                    SELECT d.*, o.order_code, u.telegram_id, u.username
                    FROM disputes d
                    JOIN orders o ON d.order_id = o.id
                    JOIN users u ON d.user_id = u.id
                    WHERE d.status = 'OPEN'
                    ORDER BY d.created_at ASC
                    LIMIT ?;
                    """,
                    (limit,),
                )
                return [dict(r) for r in cursor.fetchall()]
        except Exception:
            return [d for d in self._runtime_disputes if d["status"] == "OPEN"][:limit]

    def admin_resolve_dispute(
        self, dispute_code: str, admin_telegram_id: int, decision: str, notes: str
    ) -> bool:
        status = "REVERSED" if decision == "REVERSE" else "UPHELD"
        for d in self._runtime_disputes:
            if d["dispute_code"] == dispute_code:
                d["status"] = status
                d["admin_notes"] = notes.strip()
        if self.firestore_repo is not None:
            try:
                self.firestore_repo.resolve_dispute(dispute_code, admin_telegram_id, decision, notes)
            except Exception:
                pass
        if self.db is not None:
            try:
                with self.db.transaction() as conn:
                    cursor = conn.execute(
                        """
                        UPDATE disputes
                        SET status = ?, admin_notes = ?, resolved_by = ?, resolved_at = CURRENT_TIMESTAMP
                        WHERE dispute_code = ?;
                        """,
                        (status, notes.strip(), admin_telegram_id, dispute_code),
                    )
                    return cursor.rowcount > 0
            except Exception:
                pass
        return True

