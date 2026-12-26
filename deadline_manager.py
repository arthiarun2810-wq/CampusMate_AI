
import sqlite3
from datetime import datetime

conn = sqlite3.connect("campusmate.db")
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    due_date TEXT NOT NULL,
    status TEXT DEFAULT 'Pending'
)
""")

conn.commit()


def add_task():
    title = input("Enter task name: ").strip()
    due_date = input("Enter deadline (YYYY-MM-DD): ").strip()

    try:
        datetime.strptime(due_date, "%Y-%m-%d")

        if not title:
            print("Task name cannot be empty.")
            return

        cursor.execute(
            "INSERT INTO tasks (title, due_date) VALUES (?, ?)",
            (title, due_date)
        )
        conn.commit()
        print("Task added successfully!")

    except ValueError:
        print("Invalid date format. Use YYYY-MM-DD.")


def view_tasks():
    cursor.execute("SELECT * FROM tasks")
    tasks = cursor.fetchall()

    if not tasks:
        print("No tasks found.")
    else:
        for task in tasks:
            print(task)


def mark_completed():
    view_tasks()

    task_id = input("Enter Task ID to complete: ")

    if not task_id.isdigit():
        print("Please enter a valid Task ID.")
        return

    cursor.execute(
        "UPDATE tasks SET status = 'Completed' WHERE id = ?",
        (int(task_id),)
    )
    conn.commit()

    if cursor.rowcount > 0:
        print("Task marked as Completed!")
    else:
        print("Task ID not found.")


def deadline_manager():
    while True:
        print("\n--- DEADLINE MANAGER ---")
        print("1. Add Task")
        print("2. View Tasks")
        print("3. Mark Task as Completed")
        print("4. Back")

        choice = input("Enter choice: ")

        if choice == "1":
            add_task()
        elif choice == "2":
            view_tasks()
        elif choice == "3":
            mark_completed()
        elif choice == "4":
            break
        else:
            print("Invalid choice.")


if __name__ == "__main__":
    try:
        deadline_manager()
    finally:
        conn.close()
