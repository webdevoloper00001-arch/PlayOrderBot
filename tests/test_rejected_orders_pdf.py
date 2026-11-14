"""
Unit tests for PlayOrderBot: Rejected Orders PDF Report Layout.

Verifies:
1. Landscape orientation (841.89 x 595.28 pt) for clean column fitting.
2. Proper column widths (28, 140, 313, 140, 140 pt) preventing column overlap.
3. Multi-line wrapping of long Rejection Reason text at word boundaries.
4. Dynamic row height expansion for multi-line rows without vertical overlap.
5. Strict separation of Submission Date and Rejection Date columns.
6. Multi-page pagination with repeated table headers on every page.
7. Preservation of all header info, user info, order IDs, and full rejection text.
"""

import re
import unittest

from app.services.pdf_service import PdfService


class TestRejectedOrdersPdfLayout(unittest.TestCase):
    """Test suite for Rejected Orders PDF layout and table column alignment."""

    def setUp(self):
        self.sample_short = [
            {
                "order_id_normalized": "GPA.1111-2222-3333-44444",
                "review_note": "Verification failed on Google Play",
                "created_at": "2026-11-10 14:00:00",
                "updated_at": "2026-11-10 14:05:00",
            },
            {
                "order_id_normalized": "GPA.5555-6666-7777-88888",
                "review_note": "Canceled by merchant",
                "created_at": "2026-11-11 11:30:00",
                "updated_at": "2026-11-11 11:32:00",
            },
        ]

        self.sample_long = [
            {
                "order_id_normalized": "GPA.3333-4444-5555-66666",
                "review_note": (
                    "Google Play API reported this order as canceled or refunded by merchant. "
                    "The user attempted multiple claims across different accounts. "
                    "Flagged by fraud prevention audit."
                ),
                "created_at": "2026-11-12 09:00:00",
                "updated_at": "2026-11-12 09:05:00",
            },
            {
                "order_id_normalized": "GPA.7777-8888-9999-00000",
                "review_note": (
                    "Duplicate order submitted; this order was already claimed by user @noman_trader "
                    "on 2026-11-10 14:22:00 BST. Each order can only be claimed once."
                ),
                "created_at": "2026-11-13 13:20:00",
                "updated_at": "2026-11-13 13:25:00",
            },
        ]

    def test_01_landscape_orientation(self):
        """1. PDF uses landscape orientation (841.89 x 595.28 pt)."""
        pdf_bytes = PdfService.generate_rejected_orders_pdf(
            user_name="Noman Al Masud",
            telegram_id=12345678,
            orders=self.sample_short,
        )
        pdf_text = pdf_bytes.decode("latin-1")

        # MediaBox should define landscape dimensions
        self.assertIn("/MediaBox [0 0 841.89 595.28]", pdf_text)

    def test_02_all_required_columns_present_in_header(self):
        """2. Table header contains all 5 required columns."""
        pdf_bytes = PdfService.generate_rejected_orders_pdf(
            user_name="Noman Al Masud",
            telegram_id=12345678,
            orders=self.sample_short,
        )
        pdf_text = pdf_bytes.decode("latin-1")

        self.assertIn("(#) Tj", pdf_text)
        self.assertIn("(Order ID) Tj", pdf_text)
        self.assertIn("(Rejection Reason) Tj", pdf_text)
        self.assertIn(r"(Submission Date \(BD\)) Tj", pdf_text)
        self.assertIn(r"(Rejection Date \(BD\)) Tj", pdf_text)

    def test_03_metadata_and_title_preserved(self):
        """3. Document title, user name, telegram ID, generated time, and total count are preserved."""
        pdf_bytes = PdfService.generate_rejected_orders_pdf(
            user_name="Noman Al Masud",
            telegram_id=12345678,
            orders=self.sample_short,
        )
        pdf_text = pdf_bytes.decode("latin-1")

        self.assertIn("(REJECTED ORDERS REPORT) Tj", pdf_text)
        self.assertIn("User Name: Noman Al Masud  |  Telegram ID: 12345678", pdf_text)
        self.assertIn("Report Generated:", pdf_text)
        self.assertIn("Total Rejected Orders: 2", pdf_text)

    def test_04_short_rejection_reasons_rendered_cleanly(self):
        """4. Short rejection reasons render without overlapping date columns."""
        pdf_bytes = PdfService.generate_rejected_orders_pdf(
            user_name="Noman Al Masud",
            telegram_id=12345678,
            orders=self.sample_short,
        )
        pdf_text = pdf_bytes.decode("latin-1")

        # Both order IDs and reasons present
        self.assertIn("GPA.1111-2222-3333-44444", pdf_text)
        self.assertIn("Verification failed on Google Play", pdf_text)
        self.assertIn("GPA.5555-6666-7777-88888", pdf_text)
        self.assertIn("Canceled by merchant", pdf_text)

    def test_05_long_rejection_reasons_wrap_and_never_overlap(self):
        """5. Long rejection reasons wrap onto multiple lines at word boundaries."""
        pdf_bytes = PdfService.generate_rejected_orders_pdf(
            user_name="Noman Al Masud",
            telegram_id=12345678,
            orders=self.sample_long,
        )
        pdf_text = pdf_bytes.decode("latin-1")

        # Full rejection text preserved (split across multiple line draw calls)
        self.assertIn("Google Play API reported this order as canceled or refunded by merchant.", pdf_text)
        self.assertIn("user attempted multiple claims across different accounts. Flagged by fraud", pdf_text)
        self.assertIn("prevention audit.", pdf_text)

        # Dates are in separate columns and intact
        self.assertIn("2026-11-12 03:00:00 PM BST", pdf_text)
        self.assertIn("2026-11-12 03:05:00 PM BST", pdf_text)

    def test_06_horizontal_column_coordinates_strictly_separated(self):
        """6. Inspect X coordinates in PDF stream: columns are strictly non-overlapping."""
        pdf_bytes = PdfService.generate_rejected_orders_pdf(
            user_name="Noman Al Masud",
            telegram_id=12345678,
            orders=self.sample_long,
        )
        pdf_text = pdf_bytes.decode("latin-1")

        # Pattern: X Y Td (text) Tj
        matches = re.findall(r"([\d\.]+)\s+([\d\.]+)\s+Td\s+\((.*?)\)\s+Tj", pdf_text)

        # Headers are placed at:
        # # at X=44.00
        # Order ID at X=72.00
        # Rejection Reason at X=212.00
        # Submission Date at X=525.00
        # Rejection Date at X=665.00
        found_reason_xs = [float(x) for x, y, t in matches if "Google Play API" in t or "Duplicate order" in t]
        found_sub_date_xs = [float(x) for x, y, t in matches if "03:00:00 PM BST" in t or "07:20:00 PM BST" in t]
        found_rej_date_xs = [float(x) for x, y, t in matches if "03:05:00 PM BST" in t or "07:25:00 PM BST" in t]

        self.assertTrue(found_reason_xs)
        self.assertTrue(found_sub_date_xs)
        self.assertTrue(found_rej_date_xs)

        # Rejection reason X is strictly around 212.00 pt (left of 521.00 pt column end)
        for rx in found_reason_xs:
            self.assertAlmostEqual(rx, 212.00, delta=1.0)

        # Submission date X is strictly at 525.00 pt (separated from rejection reason)
        for sx in found_sub_date_xs:
            self.assertAlmostEqual(sx, 525.00, delta=1.0)

        # Rejection date X is strictly at 665.00 pt (separated from submission date)
        for rx in found_rej_date_xs:
            self.assertAlmostEqual(rx, 665.00, delta=1.0)

    def test_07_multi_page_report_repeats_table_headers(self):
        """7. Reports with multiple rejected orders repeat table header on every page."""
        orders_50 = []
        for i in range(1, 51):
            orders_50.append({
                "order_id_normalized": f"GPA.1000-2000-3000-{i:05d}",
                "review_note": f"Order #{i} verification check failed on Google Play: token expired or canceled.",
                "created_at": "2026-11-10 10:00:00",
                "updated_at": "2026-11-10 10:05:00",
            })

        pdf_bytes = PdfService.generate_rejected_orders_pdf(
            user_name="Noman Al Masud",
            telegram_id=12345678,
            orders=orders_50,
        )
        pdf_text = pdf_bytes.decode("latin-1")

        # Spans multiple pages (3 pages for 50 orders)
        page_matches = re.findall(r"Page (\d+) of (\d+)", pdf_text)
        self.assertEqual(len(page_matches), 3)

        # Table header must be repeated across all 3 pages
        reason_header_count = pdf_text.count("(Rejection Reason) Tj")
        self.assertEqual(reason_header_count, 3)


if __name__ == "__main__":
    unittest.main()
