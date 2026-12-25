import io
import pathlib
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date, datetime, timedelta
from unittest.mock import patch

import data.database as db
import library as lib
import main


def capture_io(fn, inputs=None):
    buf = io.StringIO()
    if inputs is not None:
        it = iter(inputs)
        with patch("builtins.input", lambda prompt="": next(it)), redirect_stdout(buf):
            result = fn()
    else:
        with redirect_stdout(buf):
            result = fn()
    return result, buf.getvalue()


class TestLibraryManagementSystem(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.test_db = pathlib.Path(self.tmp_dir.name) / "test_library.db"
        self.orig_db_get_connection = db.get_connection

        def test_get_connection(db_path=None):
            return self.orig_db_get_connection(
                self.test_db if db_path is None else db_path
            )

        self.get_connection_patcher = patch.object(
            lib, "get_connection", side_effect=test_get_connection
        )
        self.get_connection_patcher.start()
        self.test_get_connection = test_get_connection

        self.library = lib.Library()
        lib.load_library(self.library)

        self.today = date.today()
        self.yesterday = self.today - timedelta(days=1)
        self.tomorrow = self.today + timedelta(days=1)
        self.next_week = self.today + timedelta(days=7)

    def tearDown(self):
        self.get_connection_patcher.stop()
        self.tmp_dir.cleanup()

    def _seed_book(self, book_id="BK0001", isbn="9780132350884", copies="2", title="Clean Code"):
        ok, out = capture_io(
            self.library.add_book,
            [book_id, title, "Robert Martin", "Programming", isbn, "2008", copies],
        )
        self.assertTrue(ok, out)

    def _seed_member(self, member_id="MEM0000001", email="alice@example.com", phone="0123456789"):
        ok, out = capture_io(
            self.library.register_member,
            [member_id, "Alice Smith", email, phone, self.today.isoformat()],
        )
        self.assertTrue(ok, out)

    # -------------------------
    # Database & Constraints
    # -------------------------

    def test_connection_settings_and_idempotent_init(self):
        conn = self.test_get_connection()
        try:
            self.assertEqual(conn.execute("PRAGMA foreign_keys").fetchone()[0], 1)
            self.assertIs(conn.row_factory, sqlite3.Row)
            db.initialize_database(conn)
            tables = {
                row["name"]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            self.assertTrue({"books", "members", "loans"}.issubset(tables))
            self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        finally:
            conn.close()

    def test_sqlite_constraints_and_foreign_keys(self):
        self._seed_book()
        self._seed_member()
        conn = self.test_get_connection()
        try:
            # Invalid CHECK: publication_year <= 0
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO books VALUES ('BK9001','T','A','C','1111111111',0,1,1)"
                )
            # Invalid CHECK: available_copies > total_copies
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO books VALUES ('BK9002','T','A','C','2222222222',2020,1,2)"
                )
            # Invalid CHECK: available_copies < 0
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO books VALUES ('BK9003','T','A','C','3333333333',2020,1,-1)"
                )
            # Invalid CHECK: is_active not in (0, 1)
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO members VALUES ('MEM9999999','N','n@x.com','0123456789',?,2)",
                    (self.today.isoformat(),),
                )
            # Invalid FOREIGN KEY: nonexistent book_id
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO loans VALUES ('LN9001','NOPE00','MEM0000001',?,?,NULL)",
                    (self.today.isoformat(), self.next_week.isoformat()),
                )
            # Invalid FOREIGN KEY: nonexistent member_id
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO loans VALUES ('LN9002','BK0001','NOPE000000',?,?,NULL)",
                    (self.today.isoformat(), self.next_week.isoformat()),
                )
            # Invalid CHECK: due_date <= borrow_date
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO loans VALUES ('LN9003','BK0001','MEM0000001',?,?,NULL)",
                    (self.today.isoformat(), self.today.isoformat()),
                )
            # NOT NULL enforcement
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO books VALUES ('BK9004',NULL,'A','C','4444444444',2020,1,1)"
                )
            # Insert valid loan, then verify FK blocks deleting book/member directly
            with conn:
                conn.execute(
                    "INSERT INTO loans VALUES ('LN_FK1','BK0001','MEM0000001',?,?,NULL)",
                    (self.today.isoformat(), self.next_week.isoformat()),
                )
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("DELETE FROM books WHERE book_id = 'BK0001'")
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("DELETE FROM members WHERE member_id = 'MEM0000001'")
        finally:
            conn.close()

    # -------------------------
    # Book Operations
    # -------------------------

    def test_book_crud_and_duplicates(self):
        self._seed_book()

        # Duplicate book ID (in-memory)
        ok, out = capture_io(self.library.add_book, ["BK0001"])
        self.assertFalse(ok)
        self.assertIn("already exists", out.lower())

        # Duplicate book ID (stale cache caught by SQLite)
        stale = lib.Library()
        ok, out = capture_io(
            stale.add_book,
            ["BK0001", "Dup", "Auth", "Cat", "9780134685991", "2018", "1"],
        )
        self.assertFalse(ok)
        self.assertIn("already exists", out.lower())
        self.assertNotIn("BK0001", stale.books)

        # Duplicate ISBN
        ok, out = capture_io(
            self.library.add_book,
            ["BK0002", "Other", "Auth", "Cat", "9780132350884", "2019", "1"],
        )
        self.assertFalse(ok)
        self.assertIn("isbn", out.lower())
        self.assertNotIn("BK0002", self.library.books)

        # Search existing / missing
        ok, out = capture_io(lambda: self.library.search_book("BK0001"))
        self.assertTrue(ok)
        self.assertIn("Clean Code", out)
        ok, out = capture_io(lambda: self.library.search_book("BK9999"))
        self.assertFalse(ok)
        self.assertIn("not found", out.lower())

        # Display all
        ok, out = capture_io(self.library.display_books)
        self.assertIn("Clean Code", out)

        # Remove unused book succeeds
        ok, out = capture_io(lambda: self.library.remove_book("BK0001"))
        self.assertTrue(ok, out)
        self.assertNotIn("BK0001", self.library.books)

        # Display empty
        _, out = capture_io(self.library.display_books)
        self.assertIn("No books available.", out)

    def test_book_model_and_add_book_copies(self):
        b = lib.Book("BK9999", "T", "A", "C", "123456789X", 2020, 1, 1)
        self.assertFalse(b.add_copies(True))
        self.assertFalse(b.add_copies(0))
        self.assertFalse(b.add_copies(-2))
        self.assertTrue(b.add_copies(2))
        self.assertEqual((b.total_copies, b.available_copies), (3, 3))
        self.assertFalse(b.return_copy())
        self.assertTrue(b.borrow_copy())
        self.assertEqual(b.available_copies, 2)

        self._seed_book(copies="2")
        self.assertFalse(capture_io(lambda: self.library.add_book_copies("BK0001", True))[0])
        self.assertFalse(capture_io(lambda: self.library.add_book_copies("BK0001", 0))[0])
        self.assertFalse(capture_io(lambda: self.library.add_book_copies("MISSING", 2))[0])
        self.assertTrue(capture_io(lambda: self.library.add_book_copies("BK0001", 3))[0])
        self.assertEqual(self.library.books["BK0001"].total_copies, 5)
        self.assertEqual(self.library.books["BK0001"].available_copies, 5)

    # -------------------------
    # Member Operations
    # -------------------------

    def test_member_crud_and_duplicates(self):
        self._seed_member()

        # Duplicate email enforced by SQLite (even with empty cache)
        stale = lib.Library()
        ok, out = capture_io(
            stale.register_member,
            ["MEM0000002", "Other", "alice@example.com", "0987654321", self.today.isoformat()],
        )
        self.assertFalse(ok)
        self.assertIn("email", out.lower())
        self.assertNotIn("MEM0000002", stale.members)

        # Duplicate member_id
        ok, out = capture_io(self.library.register_member, ["MEM0000001"])
        self.assertFalse(ok)

        # Search existing / missing
        ok, out = capture_io(lambda: self.library.search_member("MEM0000001"))
        self.assertTrue(ok)
        self.assertIn("Alice Smith", out)
        ok, out = capture_io(lambda: self.library.search_member("MEM9999999"))
        self.assertFalse(ok)

        # Display all / remove / display empty
        _, out = capture_io(self.library.display_members)
        self.assertIn("Alice Smith", out)
        ok, _ = capture_io(lambda: self.library.remove_member("MEM0000001"))
        self.assertTrue(ok)
        _, out = capture_io(self.library.display_members)
        self.assertIn("No members registered.", out)

    def test_member_model_methods(self):
        m = lib.Member("MEM0000001", "Alice", "alice@example.com", "0123456789", self.today)
        m.deactivate()
        self.assertFalse(m.is_active)
        m.activate()
        self.assertTrue(m.is_active)
        self.assertFalse(m.update_email("bad-email"))
        self.assertFalse(m.update_email(123))
        self.assertEqual(m.email, "alice@example.com")
        self.assertTrue(m.update_email("  New@Example.COM  "))
        self.assertEqual(m.email, "new@example.com")

    def test_email_normalization_and_case_insensitive_uniqueness(self):
        # Register with mixed case and surrounding whitespace
        ok, out = capture_io(
            self.library.register_member,
            ["MEM0000010", "Alice", "  Alice.Smith@Example.COM  ", "0123456789", self.today.isoformat()],
        )
        self.assertTrue(ok, out)
        self.assertEqual(self.library.members["MEM0000010"].email, "alice.smith@example.com")

        # Attempt duplicate with different casing
        ok, out = capture_io(
            self.library.register_member,
            ["MEM0000011", "Alice 2", "ALICE.SMITH@example.com", "0987654321", self.today.isoformat()],
        )
        self.assertFalse(ok)
        self.assertIn("email", out.lower())
        self.assertNotIn("MEM0000011", self.library.members)

        # Pre-existing mixed-case row in SQLite is still caught as duplicate
        conn = self.test_get_connection()
        try:
            with conn:
                conn.execute(
                    "INSERT INTO members VALUES ('MEM0000012','Legacy','Legacy@Example.COM','0111222333',?,1)",
                    (self.today.isoformat(),),
                )
        finally:
            conn.close()
        ok, out = capture_io(
            self.library.register_member,
            ["MEM0000013", "Legacy Dup", "legacy@example.com", "0444555666", self.today.isoformat()],
        )
        self.assertFalse(ok)
        self.assertIn("email", out.lower())
        self.assertNotIn("MEM0000013", self.library.members)

    # -------------------------
    # Loan Operations
    # -------------------------

    def test_borrow_return_and_history_protection(self):
        self._seed_book(copies="1")
        self._seed_member()
        self._seed_member(member_id="MEM0000002", email="bob@example.com", phone="0987654321")

        # Invalid loan_id (empty / whitespace)
        for bad_id in ["", "   ", "LN 01", "LN\t01"]:
            ok, out = capture_io(
                lambda: self.library.borrow_book("MEM0000001", "BK0001"), [bad_id]
            )
            self.assertFalse(ok, out)

        # Invalid due date (<= today)
        ok, out = capture_io(
            lambda: self.library.borrow_book("MEM0000001", "BK0001"),
            ["LN0001", self.today.isoformat()],
        )
        self.assertFalse(ok, out)

        # Valid borrow
        ok, out = capture_io(
            lambda: self.library.borrow_book("MEM0000001", "BK0001"),
            ["LN0001", self.next_week.isoformat()],
        )
        self.assertTrue(ok, out)
        self.assertEqual(self.library.books["BK0001"].available_copies, 0)

        # Zero copies available
        ok, out = capture_io(lambda: self.library.borrow_book("MEM0000002", "BK0001"))
        self.assertFalse(ok)
        self.assertIn("no available copies", out.lower())

        # Inactive member
        self._seed_book(book_id="BK0002", isbn="123456789X", copies="1", title="Second")
        conn = self.test_get_connection()
        try:
            with conn:
                conn.execute("UPDATE members SET is_active = 0 WHERE member_id = 'MEM0000002'")
        finally:
            conn.close()
        ok, out = capture_io(lambda: self.library.borrow_book("MEM0000002", "BK0002"))
        self.assertFalse(ok)
        self.assertIn("inactive", out.lower())

        # Duplicate loan_id
        ok, out = capture_io(
            lambda: self.library.borrow_book("MEM0000001", "BK0002"),
            ["LN0001", self.next_week.isoformat()],
        )
        self.assertFalse(ok)
        self.assertIn("loan id", out.lower())

        # Active loans display
        _, active_out = capture_io(self.library.display_active_loans)
        self.assertIn("LN0001", active_out)

        # Overdue loan inserted directly into SQLite
        conn = self.test_get_connection()
        try:
            with conn:
                conn.execute(
                    "INSERT INTO loans VALUES ('LN_OVD','BK0002','MEM0000001',?,?,NULL)",
                    ((self.today - timedelta(days=10)).isoformat(), self.yesterday.isoformat()),
                )
                conn.execute("UPDATE books SET available_copies = 0 WHERE book_id = 'BK0002'")
        finally:
            conn.close()
        _, ovd_out = capture_io(self.library.display_overdue_loans)
        self.assertIn("LN_OVD", ovd_out)
        self.assertNotIn("LN0001", ovd_out)

        # Return valid loan, then prevent returning twice
        ok, out = capture_io(lambda: self.library.return_book("LN0001"))
        self.assertTrue(ok, out)
        self.assertEqual(self.library.books["BK0001"].available_copies, 1)
        ok, out = capture_io(lambda: self.library.return_book("LN0001"))
        self.assertFalse(ok)
        self.assertIn("already been returned", out.lower())

        # Missing loan
        ok, out = capture_io(lambda: self.library.return_book("LN_MISSING"))
        self.assertFalse(ok)

        # Cannot delete book or member with loan history (even returned loan!)
        ok, out = capture_io(lambda: self.library.remove_book("BK0001"))
        self.assertFalse(ok)
        self.assertIn("loan history", out.lower())
        ok, out = capture_io(lambda: self.library.remove_member("MEM0000001"))
        self.assertFalse(ok)
        self.assertIn("loan history", out.lower())

    def test_loan_model_mark_as_returned_and_overdue(self):
        loan = lib.Loan("LN01", "BK0001", "MEM0000001", self.today, self.next_week)
        for bad in ["", 0, False, [], "2026-12-25", datetime.now(), self.yesterday, self.tomorrow]:
            self.assertFalse(loan.mark_as_returned(bad))
            self.assertIsNone(loan.return_date)
        self.assertTrue(loan.mark_as_returned(None))
        self.assertEqual(loan.return_date, self.today)
        self.assertFalse(loan.is_active())
        self.assertFalse(loan.is_overdue(self.next_week + timedelta(days=1)))

    # -------------------------
    # Validation
    # -------------------------

    def test_validation_functions(self):
        self.assertTrue(lib.validate_email("user.name+1@example.co.uk"))
        self.assertFalse(lib.validate_email("not-an-email"))
        self.assertFalse(lib.validate_email(123))
        self.assertFalse(lib.validate_email(" a@b.com "))

        good_book = lib.Book("BK0001", "T", "A", "C", "123456789X", 2020, 2, 1)
        self.assertTrue(lib.validate_book_data(good_book, {}))
        self.assertFalse(lib.validate_book_data(good_book, {"BK0001": good_book}))
        self.assertFalse(lib.validate_book_data(lib.Book("BK 01", "T", "A", "C", "1234567890", 2020, 1, 1), {}))
        self.assertFalse(lib.validate_book_data(lib.Book("BK0001", "T", "A", "C", "12345", 2020, 1, 1), {}))
        self.assertFalse(lib.validate_book_data(lib.Book("BK0001", "T", "A", "C", "1234567890", True, 1, 1), {}))
        self.assertFalse(lib.validate_book_data(lib.Book("BK0001", "T", "A", "C", "1234567890", 2020, True, 1), {}))
        self.assertFalse(lib.validate_book_data(lib.Book("BK0001", "T", "A", "C", "1234567890", 2020, 2, False), {}))
        self.assertFalse(lib.validate_book_data(lib.Book("BK0001", "T", "A", "C", "1234567890", 2020, 2, 3), {}))

        good_member = lib.Member("MEM0000001", "Alice", "a@b.com", "0123456789", self.today, True)
        self.assertTrue(lib.validate_member_data(good_member, {}))
        self.assertFalse(lib.validate_member_data(good_member, {"MEM0000001": good_member}))
        self.assertFalse(lib.validate_member_data(lib.Member("MEM0000001", "Alice", "a@b.com", "0123456789", datetime.now()), {}))
        self.assertFalse(lib.validate_member_data(lib.Member("MEM0000001", "Alice", "a@b.com", "0123456789", self.tomorrow), {}))
        self.assertFalse(lib.validate_member_data(lib.Member("MEM0000001", "Alice", "a@b.com", "12345", self.today), {}))
        self.assertFalse(lib.validate_member_data(lib.Member("MEM0000001", "Alice", "a@b.com", "0123456789", self.today, 1), {}))

    # -------------------------
    # Rollback, Sync & Errors
    # -------------------------

    def test_transaction_rollbacks(self):
        self._seed_book(copies="1")
        self._seed_member()
        orig_gc = self.test_get_connection

        class FailBorrowUpdate:
            def __init__(self, real):
                self._real = real
            def __enter__(self):
                return self._real.__enter__()
            def __exit__(self, *args):
                return self._real.__exit__(*args)
            def close(self):
                self._real.close()
            def execute(self, sql, params=()):
                if "UPDATE books" in sql and "available_copies - 1" in sql:
                    return self._real.execute(
                        "UPDATE books SET available_copies = available_copies - 1 WHERE book_id = ?",
                        ("MISSING",),
                    )
                return self._real.execute(sql, params)

        calls = 0
        def borrow_gc():
            nonlocal calls
            calls += 1
            c = orig_gc()
            return FailBorrowUpdate(c) if calls == 2 else c

        with patch.object(lib, "get_connection", side_effect=borrow_gc):
            ok, _ = capture_io(
                lambda: self.library.borrow_book("MEM0000001", "BK0001"),
                ["LN_RB1", self.next_week.isoformat()],
            )
        self.assertFalse(ok)
        conn = orig_gc()
        try:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM loans WHERE loan_id='LN_RB1'").fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT available_copies FROM books WHERE book_id='BK0001'").fetchone()[0], 1)
        finally:
            conn.close()

        # Borrow cleanly, then force return_book rollback
        self.assertTrue(
            capture_io(
                lambda: self.library.borrow_book("MEM0000001", "BK0001"),
                ["LN_RB2", self.next_week.isoformat()],
            )[0]
        )

        class FailReturnUpdate:
            def __init__(self, real):
                self._real = real
            def __enter__(self):
                return self._real.__enter__()
            def __exit__(self, *args):
                return self._real.__exit__(*args)
            def close(self):
                self._real.close()
            def execute(self, sql, params=()):
                if "UPDATE books" in sql and "available_copies + 1" in sql:
                    return self._real.execute(
                        "UPDATE books SET available_copies = available_copies + 1 WHERE book_id = ?",
                        ("MISSING",),
                    )
                return self._real.execute(sql, params)

        with patch.object(lib, "get_connection", side_effect=lambda: FailReturnUpdate(orig_gc())):
            ok, _ = capture_io(lambda: self.library.return_book("LN_RB2"))
        self.assertFalse(ok)
        conn = orig_gc()
        try:
            self.assertIsNone(conn.execute("SELECT return_date FROM loans WHERE loan_id='LN_RB2'").fetchone()[0])
            self.assertEqual(conn.execute("SELECT available_copies FROM books WHERE book_id='BK0001'").fetchone()[0], 0)
        finally:
            conn.close()

    def test_sqlite_to_memory_sync(self):
        self._seed_book(copies="2")
        self._seed_member()

        stale = lib.Library()
        stale.books["BK0001"] = lib.Book("BK0001", "STALE", "S", "S", "9780132350884", 1999, 99, 99)
        self.assertTrue(capture_io(lambda: stale.add_book_copies("BK0001", 1))[0])
        self.assertEqual(stale.books["BK0001"].title, "Clean Code")
        self.assertEqual(stale.books["BK0001"].total_copies, 3)

        stale.books.clear()
        stale.loans.clear()
        self.assertTrue(
            capture_io(
                lambda: stale.borrow_book("MEM0000001", "BK0001"),
                ["LN_SYNC", self.next_week.isoformat()],
            )[0]
        )
        self.assertEqual(stale.books["BK0001"].available_copies, 2)
        self.assertEqual(len(stale.loans), 1)

        stale.loans.clear()
        self.assertTrue(capture_io(lambda: stale.return_book("LN_SYNC"))[0])
        self.assertEqual(stale.books["BK0001"].available_copies, 3)
        self.assertEqual(len(stale.loans), 1)
        self.assertEqual(stale.loans[0].return_date, self.today)

    def test_sqlite_error_handling_closes_connections(self):
        closed = []
        class BrokenConn:
            def execute(self, *args, **kwargs):
                raise sqlite3.OperationalError("simulated failure")
            def close(self):
                closed.append(True)

        with patch.object(lib, "get_connection", side_effect=lambda: BrokenConn()):
            self.assertFalse(capture_io(lambda: self.library.search_book("BK0001"))[0])
            self.assertFalse(capture_io(lambda: self.library.search_member("MEM0000001"))[0])
            capture_io(self.library.display_books)
            capture_io(self.library.display_members)
            capture_io(self.library.display_active_loans)
            capture_io(self.library.display_overdue_loans)
            self.assertFalse(capture_io(lambda: self.library.borrow_book("MEM0000001", "BK0001"))[0])
        self.assertEqual(len(closed), 7)

    # -------------------------
    # Persistence & Main.py
    # -------------------------

    def test_persistence_after_restart(self):
        self._seed_book(copies="2")
        self._seed_member()
        self.assertTrue(
            capture_io(
                lambda: self.library.borrow_book("MEM0000001", "BK0001"),
                ["LN0001", self.next_week.isoformat()],
            )[0]
        )

        restarted = lib.Library()
        lib.load_library(restarted)
        self.assertEqual(set(restarted.books.keys()), {"BK0001"})
        self.assertEqual(restarted.books["BK0001"].available_copies, 1)
        self.assertEqual(set(restarted.members.keys()), {"MEM0000001"})
        self.assertIsInstance(restarted.members["MEM0000001"].registration_date, date)
        self.assertIs(restarted.members["MEM0000001"].is_active, True)
        self.assertEqual(len(restarted.loans), 1)
        self.assertIsNone(restarted.loans[0].return_date)

    def test_main_menu_integration_and_invalid_input(self):
        # get_user_choice recovers from non-numeric and out-of-range inputs
        choice, out = capture_io(lambda: main.get_user_choice(1, 5), ["abc", "99", "0", "3"])
        self.assertEqual(choice, 3)
        self.assertIn("Please enter a number.", out)
        self.assertIn("Enter a valid choice.", out)

        # Full end-to-end flow through main.main()
        with patch.object(main, "load_library", lib.load_library):
            _, m_out = capture_io(
                main.main,
                [
                    "1", "1", "BK0001", "Clean Code", "Robert Martin", "CS", "9780132350884", "2008", "2", "5",
                    "2", "1", "MEM0000001", "Alice", "alice@example.com", "0123456789", self.today.isoformat(),
                    "1", "MEM0000002", "Bob", "bob@example.com", "0987654321", self.today.isoformat(),
                    "2", "MEM0000002", "5",
                    "3", "1", "MEM0000001", "BK0001", "LN0001", self.next_week.isoformat(), "3",
                    "4", "1", "2", "3", "4", "5",
                    "5",
                ],
            )
        self.assertIn("The book has been added.", m_out)
        self.assertIn("Member removed successfully.", m_out)
        self.assertIn("The book has been successfully loaned out.", m_out)
        self.assertIn("LN0001", m_out)

    def test_graceful_termination(self):
        with patch.object(main, "load_library", lib.load_library):
            with patch("builtins.input", side_effect=EOFError):
                _, out = capture_io(main.main)
            self.assertIn("Exiting Library Management System.", out)

            with patch("builtins.input", side_effect=KeyboardInterrupt):
                _, out = capture_io(main.main)
            self.assertIn("Exiting Library Management System.", out)


if __name__ == "__main__":
    unittest.main()
