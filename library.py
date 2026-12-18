
import re
import json
from datetime import date, datetime
from pathlib import Path

def load_library(library):
    books_data = load_data("data/books.json", {})
    members_data = load_data("data/members.json", {})
    loans_data = load_data("data/loans.json", [])

    library.books = {
        book_id: dict_to_object(Book, data)
        for book_id, data in books_data.items()
    }

    library.members = {
        member_id: dict_to_object(
            Member,
            data,
            ("registration_date",)
        )
        for member_id, data in members_data.items()
    }

    library.loans = [
        dict_to_object(
            Loan,
            data,
            ("borrow_date", "due_date", "return_date")
        )
        for data in loans_data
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
    def __init__(self, number_id, full_name, email, phone,
                 registration_date, is_active=True):

        self.number_id = number_id
        self.full_name = full_name
        self.email = email
        self.phone = phone
        self.registration_date = registration_date
        self.is_active = is_active

    def display_info(self):
        print(f"Number ID: {self.number_id}")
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
        if not validate_email(new_email):
            return False

        self.email = new_email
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

        return_date = return_date or date.today()

        if isinstance(return_date, datetime) or not isinstance(return_date, date):
            return False

        if return_date < self.borrow_date or return_date > date.today():
            return False

        self.return_date = return_date
        return True

    def is_active(self):
        return self.return_date is None

    def is_overdue(self, today=None):
        today = today or date.today()

        return (
            self.is_active()
            and today > self.due_date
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

    if not book.title.strip() or not book.author.strip():
        return False

    if not book.category.strip():
        return False

    if not book.isbn.strip() or len(book.isbn) not in (10, 13):
        return False

    # ISBN-10 may end with X (or x) as its check character.
    if len(book.isbn) == 10:
        if not book.isbn[:9].isdigit() or not (
            book.isbn[9].isdigit() or book.isbn[9].upper() == "X"
        ):
            return False
    elif not book.isbn.isdigit():
        return False

    if book.publication_year <= 0 or book.publication_year > date.today().year:
        return False

    if book.total_copies <= 0:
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
        not isinstance(member.number_id, str)
        or len(member.number_id) != 10
        or any(ch.isspace() for ch in member.number_id)
    ):
        return False

    if member.number_id in members:
        return False

    if not member.full_name.strip():
        return False

    if not validate_email(member.email):
        return False

    if not member.phone.strip() or len(member.phone) != 10:
        return False

    if not member.phone.isdigit():
        return False

    if not isinstance(member.registration_date, date):
        return False

    if member.registration_date > date.today():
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

        self.books[book_id] = new_book
        print("The book has been added.")
        return True

    def remove_book(self, book_id):
        if book_id not in self.books:
            print("Book not found.")
            return False

        for current_loan in self.loans:
            if current_loan.book_id == book_id and current_loan.is_active():
                print("Cannot remove a book with an active loan.")
                return False

        del self.books[book_id]
        print("Book removed successfully.")
        return True

    def search_book(self, book_id):
        if book_id not in self.books:
            print("Book not found.")
            return False

        self.books[book_id].display_info()
        return True

    def register_member(self):
        member_id = input("Member ID: ").strip()

        if member_id in self.members:
            print("This person is already registered.")
            return False

        full_name = input("Full name: ").strip()
        email = input("Email: ").strip()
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

        self.members[member_id] = new_member
        print("Member registered successfully.")
        return True

    def borrow_book(self, member_id, book_id):
        if member_id not in self.members:
            print("Member not found.")
            return False

        if book_id not in self.books:
            print("Book not found.")
            return False

        current_member = self.members[member_id]
        current_book = self.books[book_id]

        if not current_member.is_active:
            print("Your membership is inactive.")
            return False

        if current_book.available_copies <= 0:
            print("No available copies.")
            return False

        loan_id = input("Loan ID: ").strip()
        if not loan_id:
            print("Loan ID cannot be empty.")
            return False

        if any(loan.loan_id == loan_id for loan in self.loans):
            print("This loan ID already exists.")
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

        if not current_book.borrow_copy():
            print("Could not borrow this book.")
            return False

        new_loan = Loan(
            loan_id,
            book_id,
            member_id,
            borrow_date,
            due_date
        )

        self.loans.append(new_loan)
        print("The book has been successfully loaned out.")
        return True

    def return_book(self, loan_id):
        for current_loan in self.loans:

            if current_loan.loan_id == loan_id:

                if not current_loan.is_active():
                    print("This book has already been returned.")
                    return False

                current_book = self.books.get(current_loan.book_id)

                if current_book is None:
                    print("The book record could not be found.")
                    return False

                if not current_book.return_copy():
                    print("Could not return this copy.")
                    return False

                if not current_loan.mark_as_returned():
                    # Keep the book's copy count unchanged if the loan
                    # cannot be marked as returned.
                    current_book.available_copies -= 1
                    print("Could not record the return date.")
                    return False

                print("The book has been returned.")
                return True

        print("Loan not found.")
        return False

    def search_member(self, member_id):
        if member_id not in self.members:
            print("Member not found.")
            return False

        self.members[member_id].display_info()
        return True

    def remove_member(self, member_id):
        if member_id not in self.members:
            print("Member not found.")
            return False

        for loan in self.loans:
            if loan.member_id == member_id and loan.is_active():
                print("Cannot remove a member with active loans.")
                return False

        del self.members[member_id]
        print("Member removed successfully.")
        return True

    def display_books(self):
        if not self.books:
            print("No books available.")
            return

        for book in self.books.values():
            book.display_info()
            print("-" * 30)

    def display_members(self):
        if not self.members:
            print("No members registered.")
            return

        for member in self.members.values():
            member.display_info()
            print("-" * 30)

    def display_active_loans(self):
        found_active_loan = False

        for loan in self.loans:
            if loan.is_active():
                found_active_loan = True
                print(f"Loan ID: {loan.loan_id}")
                print(f"Book ID: {loan.book_id}")
                print(f"Member ID: {loan.member_id}")
                print(f"Borrow date: {loan.borrow_date}")
                print(f"Due date: {loan.due_date}")
                print("-" * 30)

        if not found_active_loan:
            print("No active loans.")

    def display_overdue_loans(self):
        found_overdue_loan = False

        for loan in self.loans:
            if loan.is_overdue():
                found_overdue_loan = True
                print(f"Loan ID: {loan.loan_id}")
                print(f"Book ID: {loan.book_id}")
                print(f"Member ID: {loan.member_id}")
                print(f"Due date: {loan.due_date}")
                print("-" * 30)

        if not found_overdue_loan:
            print("No overdue loans.")


# =========================
# JSON Functions
# =========================

def load_data(file_name, default):
    try:
        with open(file_name, "r", encoding="utf-8") as file:
            return json.load(file)

    except FileNotFoundError:
        return default

    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid JSON data in {file_name}.") from error


def convert_to_dict(obj):
    data = obj.__dict__.copy()

    for key, value in data.items():
        if isinstance(value, date):
            data[key] = value.isoformat()

    return data


def save_data(data, file_name):
    Path(file_name).parent.mkdir(parents=True, exist_ok=True)
    with open(file_name, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, ensure_ascii=False)


def dict_to_object(class_type, data, date_fields=()):
    data = data.copy()

    for field in date_fields:
        if data.get(field) is not None:
            data[field] = date.fromisoformat(data[field])

    return class_type(**data)


def save_library(library):
    books_data = {
        book_id: convert_to_dict(book)
        for book_id, book in library.books.items()
    }

    members_data = {
        member_id: convert_to_dict(member)
        for member_id, member in library.members.items()
    }

    loans_data = [
        convert_to_dict(loan)
        for loan in library.loans
    ]

    save_data(books_data, "data/books.json")
    save_data(members_data, "data/members.json")
    save_data(loans_data, "data/loans.json")