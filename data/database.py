import sqlite3
import pathlib

DB_PATH = pathlib.Path(__file__).resolve().parent / "library.db"


def get_connection(db_path=DB_PATH):
    """Open a SQLite connection with Row factory and foreign keys enabled."""
    if db_path != ":memory:":
        pathlib.Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection

def initialize_database(connection):
    """Create the books, members, and loans tables if they do not exist."""

    # chech if the books table is exist
    table_result = None
    books_table = connection.execute("""
        SELECT name
        FROM sqlite_master
        WHERE type = 'table' AND name = 'books'
    """)
    table_result = books_table.fetchone()
    if table_result is None:
        # create a books table
        table_result = connection.execute("""
            CREATE TABLE books (
                book_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                author TEXT NOT NULL,
                category TEXT NOT NULL,
                isbn TEXT NOT NULL UNIQUE,
                publication_year INTEGER NOT NULL
                    CHECK (publication_year > 0),
                total_copies INTEGER NOT NULL
                    CHECK (total_copies > 0),
                available_copies INTEGER NOT NULL
                    CHECK (
                        available_copies >= 0
                        AND available_copies <= total_copies
                    )
            );

        """)

    # check the members table is exist
    table_result = None
    members_table = connection.execute("""
        SELECT name
        FROM sqlite_master
        WHERE type = 'table' AND name = 'members'
    """)
    table_result = members_table.fetchone()
    if table_result is None:
        # create a members table
        table_result = connection.execute("""
            CREATE TABLE members (
                member_id TEXT PRIMARY KEY,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                phone TEXT NOT NULL,
                registration_date TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1
                    CHECK (is_active IN (0, 1))
            );

        """)

    # check if the loan table is exist
    table_result = None
    loans_table = connection.execute("""
        SELECT name
        FROM sqlite_master
        WHERE type = 'table' AND name = 'loans'
    """)
    table_result = loans_table.fetchone()
    if table_result is None:
        # create a loans table
        table_result = connection.execute("""
            CREATE TABLE loans (
                loan_id TEXT PRIMARY KEY,
                book_id TEXT NOT NULL,
                member_id TEXT NOT NULL,
                borrow_date TEXT NOT NULL,
                due_date TEXT NOT NULL,
                return_date TEXT,
                CHECK (due_date > borrow_date),
                FOREIGN KEY (book_id) REFERENCES books(book_id),
                FOREIGN KEY (member_id) REFERENCES members(member_id)
            );
        """)

    connection.commit()



