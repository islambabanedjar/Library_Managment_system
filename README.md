# Library Management System — Version 2

A command-line Library Management System built with Python and SQLite.

This is the second version of my Library Management System project. It builds upon the original implementation by replacing JSON file-based storage with a relational SQLite database, improving data integrity, persistence, and transaction management.

## What's New in Version 2?

Compared to the original version, this release introduces:

- **SQLite integration:** Replaced JSON-based storage with a relational database.
- **Database-driven architecture:** SQLite is now the single source of truth.
- **Data integrity:** Added primary keys, foreign keys, unique constraints, and validation rules.
- **Atomic transactions:** Borrowing and returning operations use transactions to prevent partial database updates.
- **Improved synchronization:** In-memory objects are refreshed from committed database records.
- **Automated testing:** Added a `unittest` test suite using isolated temporary databases.
- **Improved error handling:** Better handling of database errors and graceful application termination.

## Features

- Add, search, remove, and display books.
- Register, search, remove, and display library members.
- Borrow and return books.
- Track active and overdue loans.
- Preserve loan history and prevent deleting books or members with associated loan records.
- Persist application data using SQLite.

## Technologies

- Python 3.10+
- SQLite (`sqlite3` standard library module)
- Object-Oriented Programming (OOP)
- Regular Expressions (`re`)
- `datetime`
- `unittest`

No external packages are required.

## Database Design

The application uses three relational tables:

### 1. Books (`books`)

Stores book information, including:

- `book_id` — Primary Key
- `title`
- `author`
- `category`
- `isbn` — Unique
- `publication_year`
- `total_copies`
- `available_copies`

### 2. Members (`members`)

Stores library member information:

- `member_id` — Primary Key
- `full_name`
- `email` — Unique
- `phone`
- `registration_date`
- `is_active`

### 3. Loans (`loans`)

Tracks borrowing and returning operations:

- `loan_id` — Primary Key
- `book_id` — Foreign Key referencing `books`
- `member_id` — Foreign Key referencing `members`
- `borrow_date`
- `due_date`
- `return_date` — NULL while the loan is active

Foreign key enforcement is enabled through `PRAGMA foreign_keys = ON`.

## Running the Application

Make sure Python 3.10 or later is installed.

Run the application:

```bash
python3 main.py
```

The application initializes the SQLite database automatically when it starts.

Press `Ctrl+C` or `Ctrl+D` at a prompt to exit gracefully.

## Running Tests

The project includes automated tests built with Python's standard `unittest` framework.

Tests use isolated temporary SQLite databases and do not modify the application's active database.

```bash
python3 -m unittest -v test_library.py
```

## Learning Outcomes

Through this project, I practiced:

- Designing and implementing a relational database.
- Integrating SQLite with Python.
- Writing SQL queries and managing database connections.
- Understanding transactions and rollback mechanisms.
- Applying Object-Oriented Programming principles.
- Maintaining consistency between database records and in-memory objects.
- Writing automated unit and integration tests.

---

**Version:** 2.0  
**Status:** Completed — Educational Project