
import re
from datetime import date, datetime
import sqlite3
from data.database import get_connection, initialize_database

def load_library(library):
    # initializing the database
    connection = get_connection()

    try:
        initialize_database(connection)

        # load the books data from the database
        books = connection.execute("""
            SELECT * FROM books
        """).fetchall()

        # load the members data from database
        members = connection.execute("""
            SELECT * FROM members
        """).fetchall()

        # load the loans data from database
        loans = connection.execute("""
            SELECT * FROM loans
        """).fetchall()
    finally:
        connection.close()

    library.books = {
        row["book_id"]: book_object(row)
        for row in books
    }

    library.members = {
        row["member_id"]: member_object(row)
        for row in members
    }

    library.loans = [
        loan_object(row)
        for row in loans
    ]

# =========================
# Book Class
# =========================


class Book:
    def __init__(self, book_id, title, author, category, isbn,publication_year, total_copies, available_copies):

        self.book_id = book_id
        self.title = title
        self.author = author
        self.category = category
        self.isbn = isbn
        self.publication_year = publication_year
        self.total_copies = total_copies
        self.available_copies = available_copies

    def display_info(self):
        print(f"Book ID: {self.book_id}")
        print(f"Title: {self.title}")
        print(f"Author: {self.author}")
        print(f"Category: {self.category}")
        print(f"ISBN: {self.isbn}")
        print(f"Publication year: {self.publication_year}")
        print(f"Total copies: {self.total_copies}")
        print(f"Available copies: {self.available_copies}")

    def add_copies(self, quantity):
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
            return False

        self.total_copies += quantity
        self.available_copies += quantity
        return True

    def borrow_copy(self):
        if self.available_copies <= 0:
            return False

        self.available_copies -= 1
        return True

    def return_copy(self):
        if self.available_copies >= self.total_copies:
            return False

        self.available_copies += 1
        return True


# =========================
# Member Class
# =========================

class Member:
    def __init__(self, member_id, full_name, email, phone, registration_date, is_active=True):

        self.member_id = member_id
        self.full_name = full_name
        self.email = email
        self.phone = phone
        self.registration_date = registration_date
        self.is_active = is_active

    def display_info(self):
        print(f"Member ID: {self.member_id}")
        print(f"Full Name: {self.full_name}")
        print(f"Email: {self.email}")
        print(f"Phone Number: {self.phone}")
        print(f"Registration date: {self.registration_date}")
        print(f"Membership status: {self.is_active}")

    def activate(self):
        self.is_active = True

    def deactivate(self):
        self.is_active = False

    def update_email(self, new_email):
        if not isinstance(new_email, str):
            return False

        normalized_email = new_email.strip().lower()
        if not validate_email(normalized_email):
            return False

        self.email = normalized_email
        return True


# =========================
# Loan Class
# =========================

class Loan:
    def __init__(self, loan_id, book_id, member_id,
                 borrow_date, due_date, return_date=None):

        self.loan_id = loan_id
        self.book_id = book_id
        self.member_id = member_id
        self.borrow_date = borrow_date
        self.due_date = due_date
        self.return_date = return_date


    def mark_as_returned(self, return_date=None):
        if self.return_date is not None:
            return False

        if return_date is None:
            return_date = date.today()

        if isinstance(return_date, datetime) or not isinstance(return_date, date):
            return False

        if return_date < self.borrow_date or return_date > date.today():
            return False

        self.return_date = return_date
        return True

    def is_active(self):
        return self.return_date is None

    def is_overdue(self, today=None):
        if today is None:
            today = date.today()

        return (
            self.is_active()
            and today > self.due_date
        )

# =================================
# Converting data to objects
# =================================

def book_object(book):
    return Book (
        book_id = book["book_id"],
        title = book["title"],
        author = book["author"],
        category = book["category"],
        isbn = book["isbn"],
        publication_year = book["publication_year"],
        total_copies = book["total_copies"],
        available_copies= book["available_copies"],
    )

def member_object(member):
    return Member (
        member_id = member["member_id"],
        full_name = member["full_name"],
        email = member["email"],
        phone = member["phone"],
        registration_date = date.fromisoformat(member["registration_date"]),
        is_active = bool(member["is_active"]),
    )

def loan_object(loans):
    return_date = (
        date.fromisoformat(loans["return_date"])
        if loans["return_date"] is not None
        else None
    )
    return Loan (
        loan_id = loans["loan_id"],
        book_id = loans["book_id"],
        member_id = loans["member_id"],
        borrow_date = date.fromisoformat(loans["borrow_date"]),
        due_date = date.fromisoformat(loans["due_date"]),
        return_date = return_date
    )
# =========================
# Validation Functions
# =========================

def validate_book_data(book, books):
    if (
        not isinstance(book.book_id, str)
        or len(book.book_id) != 6
        or any(ch.isspace() for ch in book.book_id)
    ):
        return False

    if book.book_id in books:
        return False

    if (
        not isinstance(book.title, str)
        or not isinstance(book.author, str)
        or not book.title.strip()
        or not book.author.strip()
    ):
        return False

    if not isinstance(book.category, str) or not book.category.strip():
        return False

    if (
        not isinstance(book.isbn, str)
        or not book.isbn.strip()
        or any(ch.isspace() for ch in book.isbn)
        or len(book.isbn) not in (10, 13)
    ):
        return False

    # ISBN-10 may end with X (or x) as its check character.
    if len(book.isbn) == 10:
        if not book.isbn[:9].isdigit() or not (
            book.isbn[9].isdigit() or book.isbn[9].upper() == "X"
        ):
            return False
    elif not book.isbn.isdigit():
        return False

    if isinstance(book.publication_year, bool) or not isinstance(book.publication_year, int):
        return False

    if book.publication_year <= 0 or book.publication_year > date.today().year:
        return False

    if isinstance(book.total_copies, bool) or not isinstance(book.total_copies, int):
        return False

    if book.total_copies <= 0:
        return False

    if isinstance(book.available_copies, bool) or not isinstance(book.available_copies, int):
        return False

    if not (0 <= book.available_copies <= book.total_copies):
        return False

    return True


def validate_email(email):
    if not isinstance(email, str) or not email.strip():
        return False

    pattern = r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"

    return re.fullmatch(pattern, email) is not None


def validate_member_data(member, members):
    if (
        not isinstance(member.member_id, str)
        or len(member.member_id) != 10
        or any(ch.isspace() for ch in member.member_id)
    ):
        return False

    if member.member_id in members:
        return False

    if not isinstance(member.full_name, str) or not member.full_name.strip():
        return False

    if not validate_email(member.email):
        return False

    if (
        not isinstance(member.phone, str)
        or not member.phone.strip()
        or len(member.phone) != 10
    ):
        return False

    if not member.phone.isdigit():
        return False

    if isinstance(member.registration_date, datetime) or not isinstance(member.registration_date, date):
        return False

    if member.registration_date > date.today():
        return False

    if not isinstance(member.is_active, bool):
        return False

    return True


# =========================
# Library Class
# =========================

class Library:
    def __init__(self):
        self.books = {}
        self.members = {}
        self.loans = []

    def add_book(self):
        book_id = input("Book ID: ").strip()

        if book_id in self.books:
            print("This book ID already exists.")
            return False

        try:
            title = input("Enter the title: ").strip()
            author = input("Enter author name: ").strip()
            category = input("Enter book category: ").strip()
            isbn = input("Enter ISBN: ").strip()
            publication_year = int(input("Enter publication year: "))
            total_copies = int(input("Enter total copies: "))

        except ValueError:
            print("Invalid numeric input.")
            return False

        new_book = Book(
            book_id, title, author, category, isbn,
            publication_year, total_copies, total_copies
        )

        if not validate_book_data(new_book, self.books):
            print("Invalid book data.")
            return False

        connection = get_connection()
        try:
            with connection:
                connection.execute("""
                    INSERT INTO books (
                        book_id, title, author, category,
                        isbn, publication_year, total_copies, available_copies
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    new_book.book_id,
                    new_book.title,
                    new_book.author,
                    new_book.category,
                    new_book.isbn,
                    new_book.publication_year,
                    new_book.total_copies,
                    new_book.available_copies,
                ))
        except sqlite3.IntegrityError as error:
            message = str(error).lower()
            if "isbn" in message:
                print("This ISBN already exists.")
            elif "book_id" in message:
                print("This book ID already exists.")
            else:
                print(f"Database integrity error: {error}")
            return False
        except sqlite3.Error as error:
            print(f"Database error: {error}")
            return False
        finally:
            connection.close()

        self.books[book_id] = new_book
        print("The book has been added.")
        return True

    def add_book_copies(self, book_id, quantity):
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
            print("Quantity must be a positive integer.")
            return False

        connection = get_connection()
        try:
            with connection:
                cursor = connection.execute("""
                    UPDATE books
                    SET total_copies = total_copies + ?,
                        available_copies = available_copies + ?
                    WHERE book_id = ?
                """, (quantity, quantity, book_id))
                if cursor.rowcount != 1:
                    print("Book not found.")
                    return False

                updated_book_row = connection.execute("""
                    SELECT * FROM books WHERE book_id = ?
                """, (book_id,)).fetchone()
                if updated_book_row is None:
                    raise RuntimeError("Could not reload updated book.")
        except RuntimeError as error:
            print(error)
            return False
        except sqlite3.Error as error:
            print(f"Database error: {error}")
            return False
        finally:
            connection.close()

        self.books[book_id] = book_object(updated_book_row)
        print(f"{quantity} copies added successfully.")
        return True

    def remove_book(self, book_id):
        connection = get_connection()
        try:
            with connection:
                existing_book = connection.execute("""
                    SELECT book_id FROM books WHERE book_id = ?
                """, (book_id,)).fetchone()
                if existing_book is None:
                    print("Book not found.")
                    return False

                existing_loan = connection.execute("""
                    SELECT loan_id FROM loans WHERE book_id = ? LIMIT 1
                """, (book_id,)).fetchone()
                if existing_loan is not None:
                    print("Cannot remove a book with loan history.")
                    return False

                cursor = connection.execute("""
                    DELETE FROM books WHERE book_id = ?
                """, (book_id,))
                if cursor.rowcount != 1:
                    print("Book not found.")
                    return False
        except sqlite3.IntegrityError:
            print("Cannot remove a book referenced by existing loan records.")
            return False
        except sqlite3.Error as error:
            print(f"Database error: {error}")
            return False
        finally:
            connection.close()

        self.books.pop(book_id, None)
        print("Book removed successfully.")
        return True

    def search_book(self, book_id):
        connection = get_connection()
        try:
            row = connection.execute("""
                SELECT * FROM books WHERE book_id = ?
            """, (book_id,)).fetchone()
        except sqlite3.Error as error:
            print(f"Database error: {error}")
            return False
        finally:
            connection.close()

        if row is None:
            print("Book not found.")
            return False

        book_object(row).display_info()
        return True

    def register_member(self):
        member_id = input("Member ID: ").strip()

        if member_id in self.members:
            print("This person is already registered.")
            return False

        full_name = input("Full name: ").strip()
        email = input("Email: ").strip().lower()
        phone = input("Phone number: ").strip()

        try:
            registration_date = date.fromisoformat(
                input("Registration date (YYYY-MM-DD): ").strip()
            )
        except ValueError:
            print("Invalid date.")
            return False

        new_member = Member(
            member_id, full_name, email, phone, registration_date
        )

        if not validate_member_data(new_member, self.members):
            print("Invalid member data.")
            return False

        connection = get_connection()
        try:
            with connection:
                existing_email = connection.execute("""
                    SELECT member_id FROM members WHERE LOWER(email) = ? LIMIT 1
                """, (new_member.email,)).fetchone()
                if existing_email is not None:
                    print("This email is already registered.")
                    return False

                connection.execute("""
                    INSERT INTO members (
                        member_id, full_name, email,
                        phone, registration_date, is_active
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    new_member.member_id,
                    new_member.full_name,
                    new_member.email,
                    new_member.phone,
                    new_member.registration_date.isoformat(),
                    1 if new_member.is_active else 0,
                ))
        except sqlite3.IntegrityError as error:
            message = str(error).lower()
            if "email" in message:
                print("This email is already registered.")
            elif "member_id" in message:
                print("This member ID is already registered.")
            else:
                print(f"Database integrity error: {error}")
            return False
        except sqlite3.Error as error:
            print(f"Database error: {error}")
            return False
        finally:
            connection.close()

        self.members[member_id] = new_member
        print("Member registered successfully.")
        return True

    def borrow_book(self, member_id, book_id):
        connection = get_connection()
        try:
            current_member = connection.execute("""
                SELECT * FROM members WHERE member_id = ?
            """, (member_id,)).fetchone()
            if current_member is None:
                print("Member not found.")
                return False

            if not current_member["is_active"]:
                print("Your membership is inactive.")
                return False

            current_book = connection.execute("""
                SELECT * FROM books WHERE book_id = ?
            """, (book_id,)).fetchone()
            if current_book is None:
                print("Book not found.")
                return False

            if current_book["available_copies"] <= 0:
                print("No available copies.")
                return False
        except sqlite3.Error as error:
            print(f"Database error: {error}")
            return False
        finally:
            connection.close()

        loan_id = input("Loan ID: ").strip()
        if not loan_id or any(ch.isspace() for ch in loan_id):
            print("Loan ID must be non-empty and contain no whitespace.")
            return False

        try:
            due_date = date.fromisoformat(
                input("Due date (YYYY-MM-DD): ").strip()
            )
        except ValueError:
            print("Invalid date.")
            return False

        borrow_date = date.today()

        if due_date <= borrow_date:
            print("Due date must be after the borrow date.")
            return False

        connection = get_connection()
        try:
            with connection:
                member_row = connection.execute("""
                    SELECT is_active FROM members WHERE member_id = ?
                """, (member_id,)).fetchone()
                if member_row is None:
                    print("Member not found.")
                    return False
                if not member_row["is_active"]:
                    print("Your membership is inactive.")
                    return False

                book_row = connection.execute("""
                    SELECT available_copies FROM books WHERE book_id = ?
                """, (book_id,)).fetchone()
                if book_row is None:
                    print("Book not found.")
                    return False
                if book_row["available_copies"] <= 0:
                    print("No available copies.")
                    return False

                connection.execute("""
                    INSERT INTO loans (
                        loan_id, book_id, member_id,
                        borrow_date, due_date, return_date
                    )
                    VALUES (?, ?, ?, ?, ?, NULL)
                """, (
                    loan_id,
                    book_id,
                    member_id,
                    borrow_date.isoformat(),
                    due_date.isoformat(),
                ))

                cursor = connection.execute("""
                    UPDATE books
                    SET available_copies = available_copies - 1
                    WHERE book_id = ? AND available_copies > 0
                """, (book_id,))
                if cursor.rowcount != 1:
                    raise RuntimeError("Could not borrow this book.")

                updated_book_row = connection.execute("""
                    SELECT * FROM books WHERE book_id = ?
                """, (book_id,)).fetchone()
                created_loan_row = connection.execute("""
                    SELECT * FROM loans WHERE loan_id = ?
                """, (loan_id,)).fetchone()
                if updated_book_row is None or created_loan_row is None:
                    raise RuntimeError("Could not reload loan or book data.")
        except sqlite3.IntegrityError as error:
            message = str(error).lower()
            if "loan_id" in message:
                print("This loan ID already exists.")
            else:
                print(f"Database integrity error: {error}")
            return False
        except RuntimeError as error:
            print(error)
            return False
        except sqlite3.Error as error:
            print(f"Database error: {error}")
            return False
        finally:
            connection.close()

        self.books[book_id] = book_object(updated_book_row)
        new_loan = loan_object(created_loan_row)
        for index, current_loan in enumerate(self.loans):
            if current_loan.loan_id == loan_id:
                self.loans[index] = new_loan
                break
        else:
            self.loans.append(new_loan)

        print("The book has been successfully loaned out.")
        return True

    def return_book(self, loan_id):
        connection = get_connection()
        try:
            with connection:
                loan_row = connection.execute("""
                    SELECT * FROM loans WHERE loan_id = ?
                """, (loan_id,)).fetchone()

                if loan_row is None:
                    print("Loan not found.")
                    return False

                if loan_row["return_date"] is not None:
                    print("This book has already been returned.")
                    return False

                book_row = connection.execute("""
                    SELECT * FROM books WHERE book_id = ?
                """, (loan_row["book_id"],)).fetchone()

                if book_row is None:
                    print("The book record could not be found.")
                    return False

                return_date = date.today()
                borrow_date = date.fromisoformat(loan_row["borrow_date"])
                if return_date < borrow_date:
                    print("Could not record the return date.")
                    return False

                loan_cursor = connection.execute("""
                    UPDATE loans
                    SET return_date = ?
                    WHERE loan_id = ? AND return_date IS NULL
                """, (return_date.isoformat(), loan_id))
                if loan_cursor.rowcount != 1:
                    raise RuntimeError("Could not record the return date.")

                book_cursor = connection.execute("""
                    UPDATE books
                    SET available_copies = available_copies + 1
                    WHERE book_id = ? AND available_copies < total_copies
                """, (loan_row["book_id"],))
                if book_cursor.rowcount != 1:
                    raise RuntimeError("Could not return this copy.")

                updated_loan_row = connection.execute("""
                    SELECT * FROM loans WHERE loan_id = ?
                """, (loan_id,)).fetchone()
                updated_book_row = connection.execute("""
                    SELECT * FROM books WHERE book_id = ?
                """, (loan_row["book_id"],)).fetchone()
                if updated_loan_row is None or updated_book_row is None:
                    raise RuntimeError("Could not reload loan or book data.")
        except sqlite3.IntegrityError as error:
            print(f"Database integrity error: {error}")
            return False
        except RuntimeError as error:
            print(error)
            return False
        except sqlite3.Error as error:
            print(f"Database error: {error}")
            return False
        finally:
            connection.close()

        updated_loan = loan_object(updated_loan_row)
        for index, current_loan in enumerate(self.loans):
            if current_loan.loan_id == loan_id:
                self.loans[index] = updated_loan
                break
        else:
            self.loans.append(updated_loan)

        self.books[updated_loan.book_id] = book_object(updated_book_row)

        print("The book has been returned.")
        return True

    def search_member(self, member_id):
        connection = get_connection()
        try:
            row = connection.execute("""
                SELECT * FROM members WHERE member_id = ?
            """, (member_id,)).fetchone()
        except sqlite3.Error as error:
            print(f"Database error: {error}")
            return False
        finally:
            connection.close()

        if row is None:
            print("Member not found.")
            return False

        member_object(row).display_info()
        return True

    def remove_member(self, member_id):
        connection = get_connection()
        try:
            with connection:
                existing_member = connection.execute("""
                    SELECT member_id FROM members WHERE member_id = ?
                """, (member_id,)).fetchone()
                if existing_member is None:
                    print("Member not found.")
                    return False

                existing_loan = connection.execute("""
                    SELECT loan_id FROM loans WHERE member_id = ? LIMIT 1
                """, (member_id,)).fetchone()
                if existing_loan is not None:
                    print("Cannot remove a member with loan history.")
                    return False

                cursor = connection.execute("""
                    DELETE FROM members WHERE member_id = ?
                """, (member_id,))
                if cursor.rowcount != 1:
                    print("Member not found.")
                    return False
        except sqlite3.IntegrityError:
            print("Cannot remove a member referenced by existing loan records.")
            return False
        except sqlite3.Error as error:
            print(f"Database error: {error}")
            return False
        finally:
            connection.close()

        self.members.pop(member_id, None)
        print("Member removed successfully.")
        return True

    def display_books(self):
        connection = get_connection()
        try:
            rows = connection.execute("""
                SELECT * FROM books
            """).fetchall()
        except sqlite3.Error as error:
            print(f"Database error: {error}")
            return
        finally:
            connection.close()

        if not rows:
            print("No books available.")
            return

        for row in rows:
            book_object(row).display_info()
            print("-" * 30)

    def display_members(self):
        connection = get_connection()
        try:
            rows = connection.execute("""
                SELECT * FROM members
            """).fetchall()
        except sqlite3.Error as error:
            print(f"Database error: {error}")
            return
        finally:
            connection.close()

        if not rows:
            print("No members registered.")
            return

        for row in rows:
            member_object(row).display_info()
            print("-" * 30)

    def display_active_loans(self):
        connection = get_connection()
        try:
            rows = connection.execute("""
                SELECT * FROM loans
                WHERE return_date IS NULL
                ORDER BY due_date
            """).fetchall()
        except sqlite3.Error as error:
            print(f"Database error: {error}")
            return
        finally:
            connection.close()

        if not rows:
            print("No active loans.")
            return

        for row in rows:
            loan = loan_object(row)
            print(f"Loan ID: {loan.loan_id}")
            print(f"Book ID: {loan.book_id}")
            print(f"Member ID: {loan.member_id}")
            print(f"Borrow date: {loan.borrow_date}")
            print(f"Due date: {loan.due_date}")
            print("-" * 30)

    def display_overdue_loans(self):
        today = date.today().isoformat()
        connection = get_connection()
        try:
            rows = connection.execute("""
                SELECT * FROM loans
                WHERE return_date IS NULL AND due_date < ?
                ORDER BY due_date
            """, (today,)).fetchall()
        except sqlite3.Error as error:
            print(f"Database error: {error}")
            return
        finally:
            connection.close()

        if not rows:
            print("No overdue loans.")
            return

        for row in rows:
            loan = loan_object(row)
            print(f"Loan ID: {loan.loan_id}")
            print(f"Book ID: {loan.book_id}")
            print(f"Member ID: {loan.member_id}")
            print(f"Due date: {loan.due_date}")
            print("-" * 30)

