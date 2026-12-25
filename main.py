import sqlite3
from library import (Library, load_library)
def main():
    library = Library()

    try:
        load_library(library)
    except (ValueError, OSError, TypeError, KeyError, sqlite3.Error) as error:
        print(f"Error loading library data: {error}")
        return

    try:
        while True:
            display_main_menu()
            choice = get_user_choice(1, 5)
            match choice:
                case 1:
                    handle_books_menu(library)

                case 2:
                    handle_members_menu(library)

                case 3:
                    handle_loans_menu(library)

                case 4:
                    handle_reports_menu(library)

                case 5:
                    break
    except (EOFError, KeyboardInterrupt):
        print("\nExiting Library Management System.")

def display_main_menu():
    print("==================== LIBRARY MANAGEMENT SYSTEM ====================")
    print("1. Manage Books.")
    print("2. Manage Members.")
    print("3. Manage Loans.")
    print("4. Reports.")
    print("5. Exit.")

def get_user_choice(min_choice, max_choice):
    while True:
        try:
            choice = int(input("Enter your choice: "))

            if min_choice <= choice <= max_choice:
                return choice

            print("Enter a valid choice.")

        except ValueError:
            print("Please enter a number.")

def display_books_menu():
    print("1. Add a book.")
    print("2. Remove a book.")
    print("3. Search for a book.")
    print("4. Display all books.")
    print("5. Back to main menu.")

def handle_books_menu(library):
    while True:
        display_books_menu()
        choice = get_user_choice(1, 5)

        match choice:
            case 1:
                library.add_book()

            case 2:
                book_id = input("Enter the book ID: ").strip()
                library.remove_book(book_id)

            case 3:
                book_id = input("Enter the book ID: ").strip()
                library.search_book(book_id)

            case 4:
                library.display_books()

            case 5:
                return

def display_members_menu():
    print("1. Register a member.")
    print("2. Remove a member.")
    print("3. Search for a member.")
    print("4. Display all members.")
    print("5. Back to main menu.")

def handle_members_menu(library):
    while True:
        display_members_menu()
        choice = get_user_choice(1, 5)
        match choice:
            case 1:
                library.register_member()

            case 2:
                member_id = input("Enter the member ID: ").strip()
                library.remove_member(member_id)

            case 3:
                member_id = input("Enter the member ID: ").strip()
                library.search_member(member_id)

            case 4:
                library.display_members()

            case 5:
                return

def display_loans_menu():
    print("1. Borrow a book.")
    print("2. Return a book.")
    print("3. Back to main menu.")

def handle_loans_menu(library):
    while True:
        display_loans_menu()
        choice = get_user_choice(1, 3)
        match choice:
            case 1:
                member_id = input("Enter the member ID: ").strip()
                book_id = input("Enter the book ID: ").strip()
                library.borrow_book(member_id, book_id)

            case 2:
                loan_id = input("Loan ID: ").strip()
                library.return_book(loan_id)

            case 3:
                return

def display_reports_menu():
    print("1. Display all books.")
    print("2. Display all members.")
    print("3. Display active loans.")
    print("4. Display overdue loans.")
    print("5. Back to main menu.")

def handle_reports_menu(library):
    while True:
        display_reports_menu()
        choice = get_user_choice(1, 5)
        match choice:
            case 1:
                library.display_books()

            case 2:
                library.display_members()

            case 3:
                library.display_active_loans()

            case 4:
                library.display_overdue_loans()

            case 5:
                return


if __name__ == "__main__":
    main()