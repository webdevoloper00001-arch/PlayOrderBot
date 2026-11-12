"""
PDF generation service for PlayOrderBot.
Generates 100% compliant, standard PDF 1.4 documents with zero third-party dependencies.
Supports:
- Multi-page tables with headers, alternating row shading, and cell borders
- Document headers, metadata blocks, and page numbering (Page X of Y)
- Accurate Bangladesh Timezone (BST, UTC+6) formatting
- Safe text encoding for standard Type 1 fonts (Helvetica, Helvetica-Bold)
"""

from datetime import datetime
import io
import re
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

BD_TZ = ZoneInfo("Asia/Dhaka")


def get_bd_time_str(dt: Optional[Any] = None) -> str:
    """Returns formatted Bangladesh Time (e.g. '2026-11-11 03:30:00 PM BST')."""
    if dt is None:
        now_bd = datetime.now(BD_TZ)
        return now_bd.strftime("%Y-%m-%d %I:%M:%S %p BST")

    if isinstance(dt, str):
        # Parse standard SQLite timestamps if possible
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
            try:
                parsed = datetime.strptime(dt.split(".")[0], fmt)
                # Assume stored timestamps are UTC if naive
                parsed = parsed.replace(tzinfo=ZoneInfo("UTC")).astimezone(BD_TZ)
                return parsed.strftime("%Y-%m-%d %I:%M:%S %p BST")
            except Exception:
                pass
        return dt

    if isinstance(dt, datetime):
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ZoneInfo("UTC"))
        return dt.astimezone(BD_TZ).strftime("%Y-%m-%d %I:%M:%S %p BST")

    return str(dt)


def escape_pdf_text(text: Any) -> str:
    """Sanitizes and escapes text for PDF Type 1 literal strings."""
    if text is None:
        return ""
    s = str(text)
    # Remove non-ASCII characters or translate common symbols
    s = s.replace("৳", " BDT").replace("•", "-").replace("—", "-").replace("–", "-")
    # Clean control chars
    s = re.sub(r"[\r\n\t]", " ", s)
    # PDF string escaping
    s = s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    # Keep printable ASCII only
    s = "".join(c if 32 <= ord(c) < 127 else "?" for c in s)
    return s


class SimplePDFBuilder:
    """Pure Python PDF 1.4 document generator."""

    def __init__(self, page_width: float = 595.28, page_height: float = 841.89) -> None:
        self.page_width = page_width  # A4 standard
        self.page_height = page_height
        self.margin_left = 40.0
        self.margin_right = 40.0
        self.margin_top = 40.0
        self.margin_bottom = 40.0
        self.usable_width = page_width - self.margin_left - self.margin_right
        self.pages_ops: List[List[str]] = []

    def build(self) -> bytes:
        """Assembles PDF objects, xref table, and trailer into raw PDF bytes."""
        total_pages = max(1, len(self.pages_ops))

        # Objects:
        # 1: Catalog
        # 2: Pages
        # 3.. 3 + total_pages - 1: Page objects
        # Next: Fonts (Helvetica, Helvetica-Bold)
        # Next: Content streams for each page

        font_normal_id = 3 + total_pages
        font_bold_id = font_normal_id + 1
        first_stream_id = font_bold_id + 1

        objects: Dict[int, bytes] = {}

        # 1. Catalog
        objects[1] = b"<< /Type /Catalog /Pages 2 0 R >>"

        # 2. Pages
        kids_refs = " ".join(f"{3 + i} 0 R" for i in range(total_pages))
        objects[2] = f"<< /Type /Pages /Kids [{kids_refs}] /Count {total_pages} >>".encode("ascii")

        # Fonts
        objects[font_normal_id] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
        objects[font_bold_id] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>"

        # 3. Pages & Streams
        for idx in range(total_pages):
            page_obj_id = 3 + idx
            stream_obj_id = first_stream_id + idx

            objects[page_obj_id] = (
                f"<< /Type /Page /Parent 2 0 R "
                f"/Resources << /Font << /F1 {font_normal_id} 0 R /F2 {font_bold_id} 0 R >> >> "
                f"/MediaBox [0 0 {self.page_width:.2f} {self.page_height:.2f}] "
                f"/Contents {stream_obj_id} 0 R >>"
            ).encode("ascii")

            ops = self.pages_ops[idx] if idx < len(self.pages_ops) else []
            # Append footer to each page
            footer_text = escape_pdf_text(f"Page {idx + 1} of {total_pages} | PlayOrderBot Official System")
            ops.append(
                f"BT /F1 9 Tf 0.5 0.5 0.5 rg {self.page_width / 2 - 80:.2f} {self.margin_bottom - 15:.2f} Td ({footer_text}) Tj ET"
            )

            stream_content = "\n".join(ops).encode("latin-1")
            objects[stream_obj_id] = (
                f"<< /Length {len(stream_content)} >>\nstream\n".encode("ascii")
                + stream_content
                + b"\nendstream"
            )

        # Build xref and output
        output = io.BytesIO()
        output.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")

        offsets: Dict[int, int] = {}
        all_ids = sorted(objects.keys())
        for obj_id in all_ids:
            offsets[obj_id] = output.tell()
            output.write(f"{obj_id} 0 obj\n".encode("ascii"))
            output.write(objects[obj_id])
            output.write(b"\nendobj\n")

        xref_pos = output.tell()
        max_id = max(all_ids)
        output.write(f"xref\n0 {max_id + 1}\n".encode("ascii"))
        output.write(b"0000000000 65535 f \n")
        for i in range(1, max_id + 1):
            if i in offsets:
                output.write(f"{offsets[i]:010d} 00000 n \n".encode("ascii"))
            else:
                output.write(b"0000000000 65535 f \n")

        output.write(
            f"trailer\n<< /Size {max_id + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
        )

        return output.getvalue()


class PdfService:
    """High-level PDF generation service for PlayOrderBot user order and payment reports."""

    @staticmethod
    def _create_report(
        title: str,
        meta_lines: List[str],
        headers: List[str],
        col_widths: List[float],
        rows: List[List[str]],
    ) -> bytes:
        """Generic table-based PDF report generator with automatic pagination."""
        builder = SimplePDFBuilder()
        page_ops: List[str] = []
        builder.pages_ops.append(page_ops)

        usable_w = builder.usable_width
        start_x = builder.margin_left
        top_y = builder.page_height - builder.margin_top

        # Draw top banner & header
        def draw_page_header(ops: List[str], is_first: bool = True) -> float:
            y = top_y
            # Header dark blue rectangle
            ops.append(f"0.12 0.20 0.35 rg {start_x:.2f} {y - 30:.2f} {usable_w:.2f} 30 re f")
            # Title text
            t = escape_pdf_text(title)
            ops.append(f"BT /F2 13 Tf 1 1 1 rg {start_x + 10:.2f} {y - 20:.2f} Td ({t}) Tj ET")
            y -= 40

            if is_first:
                # Metadata block
                for line in meta_lines:
                    txt = escape_pdf_text(line)
                    ops.append(f"BT /F1 9 Tf 0.2 0.2 0.2 rg {start_x:.2f} {y:.2f} Td ({txt}) Tj ET")
                    y -= 13
                y -= 8

            # Table Header
            ops.append(f"0.22 0.32 0.48 rg {start_x:.2f} {y - 18:.2f} {usable_w:.2f} 18 re f")
            curr_x = start_x
            for h_text, w in zip(headers, col_widths):
                th = escape_pdf_text(h_text)
                ops.append(f"BT /F2 9 Tf 1 1 1 rg {curr_x + 4:.2f} {y - 13:.2f} Td ({th}) Tj ET")
                curr_x += w
            y -= 18
            return y

        curr_y = draw_page_header(page_ops, is_first=True)
        row_height = 18.0

        for r_idx, row in enumerate(rows):
            # Check if need new page
            if curr_y - row_height < builder.margin_bottom + 20:
                page_ops = []
                builder.pages_ops.append(page_ops)
                curr_y = draw_page_header(page_ops, is_first=False)

            # Alternating background
            if r_idx % 2 == 1:
                page_ops.append(f"0.96 0.96 0.98 rg {start_x:.2f} {curr_y - row_height:.2f} {usable_w:.2f} {row_height:.2f} re f")

            # Border line under row
            page_ops.append(f"0.85 0.85 0.88 RG 0.5 w {start_x:.2f} {curr_y - row_height:.2f} m {start_x + usable_w:.2f} {curr_y - row_height:.2f} l S")

            # Draw cells
            curr_x = start_x
            for cell_val, w in zip(row, col_widths):
                cv = escape_pdf_text(cell_val)
                # Cell text
                page_ops.append(f"BT /F1 8.5 Tf 0.1 0.1 0.1 rg {curr_x + 4:.2f} {curr_y - 13:.2f} Td ({cv}) Tj ET")
                curr_x += w

            curr_y -= row_height

        return builder.build()

    @classmethod
    def generate_all_orders_pdf(
        cls,
        user_name: str,
        telegram_id: int,
        orders: List[Dict[str, Any]],
    ) -> bytes:
        """
        Generates All Submitted Orders PDF Report:
        - User name & Telegram ID
        - Report generation date/time (Bangladesh Time)
        - Total order count
        - Columns: #, Order ID, Submitted (BD Time), Amount, Category, Status
        """
        title = "ALL SUBMITTED ORDERS REPORT"
        now_bd = get_bd_time_str()
        meta = [
            f"User Name: {user_name}  |  Telegram ID: {telegram_id}",
            f"Report Generated: {now_bd}",
            f"Total Orders: {len(orders)}",
        ]
        headers = ["#", "Order ID", "Submitted Date (BD)", "Amount", "Category", "Status"]
        # Usable width: 515.28 -> [25, 170, 140, 60, 55, 65] = 515
        col_widths = [25.0, 170.0, 140.0, 60.0, 55.0, 65.0]

        rows = []
        for idx, o in enumerate(orders, 1):
            oid = o.get("order_id_normalized") or o.get("order_code") or "N/A"
            sub_date = get_bd_time_str(o.get("created_at") or o.get("purchase_date"))
            cat = o.get("item_type") or "GPC"
            amt_val = o.get("rounded_amount") or o.get("list_price") or "0.00"
            amt_str = f"{float(amt_val):.2f}" if isinstance(amt_val, (int, float)) else str(amt_val)
            status = o.get("submission_status") or "PENDING"
            rows.append([str(idx), str(oid), str(sub_date), amt_str, str(cat), str(status)])

        return cls._create_report(title, meta, headers, col_widths, rows)

    @classmethod
    def generate_refunded_orders_pdf(
        cls,
        user_name: str,
        telegram_id: int,
        orders: List[Dict[str, Any]],
    ) -> bytes:
        """
        Generates Refunded Orders PDF Report:
        - Refunded Order IDs, Original category, Original reward amount, Refund date, Refund status
        """
        title = "REFUNDED ORDERS REPORT"
        now_bd = get_bd_time_str()
        meta = [
            f"User Name: {user_name}  |  Telegram ID: {telegram_id}",
            f"Report Generated: {now_bd}",
            f"Total Refunded Orders: {len(orders)}",
        ]
        headers = ["#", "Refunded Order ID", "Category", "Original Reward", "Refund Date (BD)", "Status"]
        col_widths = [25.0, 175.0, 65.0, 85.0, 100.0, 65.0]

        rows = []
        for idx, o in enumerate(orders, 1):
            oid = o.get("order_id_normalized") or o.get("order_code") or "N/A"
            cat = o.get("item_type") or "GPC"
            rew_minor = o.get("reward_amount_minor", 0)
            rew_str = f"{rew_minor / 100:.2f} BDT"
            ref_date = get_bd_time_str(o.get("updated_at") or o.get("reviewed_at"))
            status = "REFUNDED"
            rows.append([str(idx), str(oid), str(cat), rew_str, str(ref_date), status])

        return cls._create_report(title, meta, headers, col_widths, rows)

    @classmethod
    def generate_rejected_orders_pdf(
        cls,
        user_name: str,
        telegram_id: int,
        orders: List[Dict[str, Any]],
    ) -> bytes:
        """
        Generates Rejected Orders PDF Report:
        - Rejected Order IDs, Rejection reasons, Submission date, Rejection date
        """
        title = "REJECTED ORDERS REPORT"
        now_bd = get_bd_time_str()
        meta = [
            f"User Name: {user_name}  |  Telegram ID: {telegram_id}",
            f"Report Generated: {now_bd}",
            f"Total Rejected Orders: {len(orders)}",
        ]
        headers = ["#", "Order ID", "Rejection Reason", "Submission Date (BD)", "Rejection Date (BD)"]
        col_widths = [25.0, 160.0, 150.0, 90.0, 90.0]

        rows = []
        for idx, o in enumerate(orders, 1):
            oid = o.get("order_id_normalized") or o.get("order_code") or "N/A"
            reason = o.get("review_note") or "Verification failed on Google Play"
            sub_date = get_bd_time_str(o.get("created_at"))
            rej_date = get_bd_time_str(o.get("updated_at") or o.get("reviewed_at"))
            rows.append([str(idx), str(oid), str(reason), str(sub_date), str(rej_date)])

        return cls._create_report(title, meta, headers, col_widths, rows)

    @classmethod
    def generate_all_payments_pdf(
        cls,
        user_name: str,
        telegram_id: int,
        payouts: List[Dict[str, Any]],
    ) -> bytes:
        """
        Generates All Payments Completed PDF Report:
        - Payment date/time (BD), Amount, Currency, Payment method, Transaction reference, Status
        """
        title = "PAYMENT HISTORY REPORT"
        now_bd = get_bd_time_str()
        meta = [
            f"User Name: {user_name}  |  Telegram ID: {telegram_id}",
            f"Report Generated: {now_bd}",
            f"Total Completed Payments: {len(payouts)}",
        ]
        headers = ["#", "Date (BD)", "Amount", "Currency", "Method", "Trx Reference", "Status"]
        col_widths = [25.0, 115.0, 65.0, 50.0, 75.0, 125.0, 60.0]

        rows = []
        for idx, p in enumerate(payouts, 1):
            pdate = get_bd_time_str(p.get("reviewed_at") or p.get("updated_at") or p.get("created_at"))
            amt = f"{p.get('amount_minor', 0) / 100:.2f}"
            curr = p.get("currency") or "BDT"
            meth = p.get("payment_method") or "bKash"
            trx = p.get("payment_reference") or "N/A"
            status = p.get("status") or "PAID"
            rows.append([str(idx), str(pdate), amt, curr, str(meth), str(trx), str(status)])

        return cls._create_report(title, meta, headers, col_widths, rows)

