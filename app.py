
import os
import sqlite3
from datetime import datetime
from dotenv import load_dotenv
from google import genai

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

# Database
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


def ask_ai(prompt):
    language = input("Language (Tamil/English/Tanglish): ")

    try:
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
            config={
                "system_instruction": f"""
                You are CampusMate AI.
                Reply in {language}.
                Be simple, clear and beginner-friendly.
                Help college students.
                """
            }
        )
        print("\nCampusMate AI:")
        print(response.text)

    except Exception as error:
        print("Error:", error)


# Study Assistant
def study_assistant():
    print("\n--- STUDY ASSISTANT ---")
    prompt = input("What do you want to study? ")
    ask_ai(prompt)


# Deadline Manager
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
        print("Invalid date format.")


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
    task_id = input("Enter Task ID: ")

    if not task_id.isdigit():
        print("Invalid Task ID.")
        return

    cursor.execute(
        "UPDATE tasks SET status='Completed' WHERE id=?",
        (int(task_id),)
    )
    conn.commit()

    if cursor.rowcount:
        print("Task completed!")
    else:
        print("Task not found.")


def deadline_manager():
    while True:
        print("\n--- DEADLINE MANAGER ---")
        print("1. Add Task")
        print("2. View Tasks")
        print("3. Mark Completed")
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


# Career Assistant
def career_assistant():
    print("\n--- CAREER ASSISTANT ---")
    print("1. Programming Skills")
    print("2. Project Ideas")
    print("3. Internship Preparation")
    print("4. Placement Guidance")
    print("5. Back")

    topics = {
        "1": "Suggest programming skills for a college student.",
        "2": "Suggest unique beginner-friendly project ideas.",
        "3": "Explain internship preparation.",
        "4": "Give a placement preparation plan."
    }

    while True:
        choice = input("\nEnter choice: ")

        if choice == "5":
            break

        if choice in topics:
            ask_ai(topics[choice])
        else:
            print("Invalid choice.")


# Main Application
try:
    print("\n================================")
    print("         CAMPUSMATE AI")
    print("   Your Smart College Assistant")
    print("================================")

    while True:
        print("\n1. Study Assistant")
        print("2. Deadline Manager")
        print("3. Career Assistant")
        print("4. Exit")

        choice = input("\nEnter your choice: ")

        if choice == "1":
            study_assistant()
        elif choice == "2":
            deadline_manager()
        elif choice == "3":
            career_assistant()
        elif choice == "4":
            print("Thank you for using CampusMate AI!")
            break
        else:
            print("Invalid choice.")

finally:
    conn.close()

