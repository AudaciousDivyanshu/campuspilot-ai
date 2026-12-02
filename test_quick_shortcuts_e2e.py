"""End-to-end tests for all 6 Quick Operation Shortcuts using Streamlit AppTest and SQLite."""

import unittest
from datetime import date, timedelta
from streamlit.testing.v1 import AppTest

from app.database.connection import get_db_context
from app.database.operations import (
    approve_booking,
    get_all_student_reservations,
    get_student_leave_requests,
    recommend_matching_facilities,
)


class TestQuickOperationShortcutsE2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.student_uid = "student_arnav_001"
        cls.test_date = (date.today() + timedelta(days=40)).strftime("%Y-%m-%d")

    def setUp(self):
        with get_db_context() as conn:
            cur = conn.cursor()
            cur.execute("DELETE FROM bookings WHERE student_id = ? AND booking_date = ?;", (self.student_uid, self.test_date))
            cur.execute("DELETE FROM room_bookings WHERE student_id = ? AND booking_date = ?;", (self.student_uid, self.test_date))
            cur.execute("DELETE FROM leave_requests WHERE student_id = ? AND reason LIKE 'Shortcut E2E%';", (self.student_uid,))

    def tearDown(self):
        with get_db_context() as conn:
            cur = conn.cursor()
            cur.execute("DELETE FROM bookings WHERE student_id = ? AND booking_date = ?;", (self.student_uid, self.test_date))
            cur.execute("DELETE FROM room_bookings WHERE student_id = ? AND booking_date = ?;", (self.student_uid, self.test_date))
            cur.execute("DELETE FROM leave_requests WHERE student_id = ? AND reason LIKE 'Shortcut E2E%';", (self.student_uid,))

    def _login_as_student(self) -> AppTest:
        at = AppTest.from_file("frontend/streamlit_app.py", default_timeout=20)
        at.run()
        self.assertFalse(at.exception, f"Landing page exception: {at.exception}")
        # Sign in with prefilled student credentials (arnav@campus.edu / Password123)
        at.button(key="btn_signin_student_submit").click().run()
        self.assertFalse(at.exception, f"Student login exception: {at.exception}")
        self.assertEqual(at.session_state["current_page"], "📊 Student Dashboard")
        return at

    def test_01_all_six_shortcuts_navigate_and_execute_real_operations(self):
        """Verify all 6 Quick Operation Shortcuts open real functional pages and persist to SQLite."""
        at = self._login_as_student()

        # Navigate to AI Assistant
        at.button(key="h_p2").click().run()
        self.assertEqual(at.session_state["current_page"], "💬 AI Assistant")

        # 1. Shortcut A: Book a Laboratory -> opens Lab Booking and submits real pending booking
        at.button(key="ap_p1").click().run()
        self.assertEqual(at.session_state["current_page"], "🔬 Lab Booking")
        at.date_input(key="lab_date_pick").set_value(date.fromisoformat(self.test_date)).run()
        at.text_input(key="lab_purpose_input").set_value("Shortcut E2E Lab Test").run()
        at.button(key="btn_confirm_lab").click().run()
        self.assertFalse(at.exception)

        res_after_lab = get_all_student_reservations(self.student_uid)
        lab_match = [r for r in res_after_lab if r["booking_date"] == self.test_date and r["service_type"] == "Laboratory"]
        self.assertEqual(len(lab_match), 1)
        self.assertEqual(lab_match[0]["status"], "pending")

        # 2. Shortcut B: Book a Discussion Room -> opens Discussion Rooms and creates confirmed booking
        at.session_state["current_page"] = "💬 AI Assistant"
        at.run()
        at.button(key="ap_p2").click().run()
        self.assertEqual(at.session_state["current_page"], "📚 Discussion Rooms")
        at.date_input(key="room_date_in").set_value(date.fromisoformat(self.test_date)).run()
        at.text_input(key="room_purpose_in").set_value("Shortcut E2E Room Study").run()
        at.button(key="btn_confirm_room").click().run()
        self.assertFalse(at.exception)

        res_after_room = get_all_student_reservations(self.student_uid)
        room_match = [r for r in res_after_room if r["booking_date"] == self.test_date and r["service_type"] == "Library Room"]
        self.assertEqual(len(room_match), 1)
        self.assertEqual(room_match[0]["status"], "confirmed")

        # 3. Shortcut C: Check Availability -> opens Facilities live availability checker
        at.session_state["current_page"] = "💬 AI Assistant"
        at.run()
        at.button(key="ap_p3").click().run()
        self.assertEqual(at.session_state["current_page"], "🏢 Facilities")
        self.assertEqual(at.session_state["facilities_focus"], "availability")
        avail_labs = recommend_matching_facilities("Laboratory", self.test_date, "10:00", "12:00")
        self.assertTrue(len(avail_labs) >= 3)
        self.assertFalse(at.exception)

        # 4. Shortcut D: View My Bookings -> opens My Bookings with student's isolated records
        at.session_state["current_page"] = "💬 AI Assistant"
        at.run()
        at.button(key="ap_p4").click().run()
        self.assertEqual(at.session_state["current_page"], "📋 My Bookings")
        self.assertFalse(at.exception)

        # 5. Shortcut E: Submit a Leave Request -> opens Leave Requests and creates Pending Approval record
        at.session_state["current_page"] = "💬 AI Assistant"
        at.run()
        at.button(key="ap_p5").click().run()
        self.assertEqual(at.session_state["current_page"], "🏖️ Leave Requests")
        at.text_area(key="leave_reason_text").set_value("Shortcut E2E Medical Leave").run()
        at.button(key="btn_submit_leave").click().run()
        self.assertFalse(at.exception)

        leaves = get_student_leave_requests(self.student_uid)
        leave_match = [l for l in leaves if l["reason"] == "Shortcut E2E Medical Leave"]
        self.assertEqual(len(leave_match), 1)
        self.assertEqual(leave_match[0]["status"], "Pending Approval")

        # 6. Shortcut F: Campus Facility Information -> opens Facilities directory
        at.session_state["current_page"] = "💬 AI Assistant"
        at.run()
        at.button(key="ap_p6").click().run()
        self.assertEqual(at.session_state["current_page"], "🏢 Facilities")
        self.assertEqual(at.session_state["facilities_focus"], "directory")
        self.assertFalse(at.exception)

        # Verify admin can approve the newly created pending lab booking
        ok_appr, _ = approve_booking(lab_match[0]["booking_id"], "Laboratory")
        self.assertTrue(ok_appr)


if __name__ == "__main__":
    unittest.main()
