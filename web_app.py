
import streamlit as st
import sqlite3
import uuid
import os
import time
from datetime import date, datetime
from dotenv import load_dotenv
from google import genai
from google.genai import types


# ================= CONFIGURATION =================

st.set_page_config(
    page_title="CampusMate AI",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded"
)

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = "gemini-3.6-flash"

client = None

if API_KEY:
    client = genai.Client(
        api_key=API_KEY,
        http_options=types.HttpOptions(timeout=120000)
    )

FEATURES = [
    "Study Assistant",
    "Deadline Manager",
    "Career Assistant"
]


# ================= DATABASE =================

conn = sqlite3.connect(
    "campusmate.db",
    check_same_thread=False
)

cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    due_date TEXT,
    status TEXT DEFAULT 'Pending'
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    feature TEXT NOT NULL,
    title TEXT NOT NULL,
    created_at TEXT NOT NULL
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL,
    role TEXT NOT NULL,
    message TEXT NOT NULL,
    created_at TEXT NOT NULL
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS app_migrations (
    migration_name TEXT PRIMARY KEY
)
""")

conn.commit()


# ================= OLD CHAT MIGRATION =================

cursor.execute("""
SELECT name FROM sqlite_master
WHERE type='table' AND name='chat_history'
""")

if cursor.fetchone():

    cursor.execute("""
    SELECT 1 FROM app_migrations
    WHERE migration_name='old_chat_migration'
    """)

    if not cursor.fetchone():

        for feature in FEATURES:
            try:
                cursor.execute("""
                SELECT role, message FROM chat_history
                WHERE feature=?
                ORDER BY id
                """, (feature,))

                old_messages = cursor.fetchall()

                if old_messages:
                    old_id = str(uuid.uuid4())

                    cursor.execute("""
                    INSERT INTO conversations
                    VALUES (?, ?, ?, ?)
                    """, (
                        old_id,
                        feature,
                        "Previous Saved Chats",
                        datetime.now().isoformat()
                    ))

                    for role, message in old_messages:

                        if role == "model":
                            role = "assistant"

                        cursor.execute("""
                        INSERT INTO messages
                        (conversation_id, role, message, created_at)
                        VALUES (?, ?, ?, ?)
                        """, (
                            old_id,
                            role,
                            message,
                            datetime.now().isoformat()
                        ))

            except sqlite3.Error:
                pass

        cursor.execute("""
        INSERT INTO app_migrations
        VALUES ('old_chat_migration')
        """)

        conn.commit()


# ================= DATABASE FUNCTIONS =================

def create_conversation(feature):

    chat_id = str(uuid.uuid4())

    cursor.execute("""
    INSERT INTO conversations
    VALUES (?, ?, ?, ?)
    """, (
        chat_id,
        feature,
        "New Chat",
        datetime.now().isoformat()
    ))

    conn.commit()
    return chat_id


def get_conversations(feature):

    cursor.execute("""
    SELECT id, title
    FROM conversations
    WHERE feature=?
    ORDER BY created_at DESC
    """, (feature,))

    return cursor.fetchall()


def get_messages(chat_id):

    cursor.execute("""
    SELECT role, message
    FROM messages
    WHERE conversation_id=?
    ORDER BY id ASC
    """, (chat_id,))

    return cursor.fetchall()


def save_message(chat_id, role, message):

    cursor.execute("""
    INSERT INTO messages
    (conversation_id, role, message, created_at)
    VALUES (?, ?, ?, ?)
    """, (
        chat_id,
        role,
        message,
        datetime.now().isoformat()
    ))

    conn.commit()


def update_chat_title(chat_id, title):

    cursor.execute("""
    UPDATE conversations
    SET title=?
    WHERE id=?
    """, (title[:40], chat_id))

    conn.commit()


def delete_conversation(chat_id):

    cursor.execute("""
    DELETE FROM messages
    WHERE conversation_id=?
    """, (chat_id,))

    cursor.execute("""
    DELETE FROM conversations
    WHERE id=?
    """, (chat_id,))

    conn.commit()


# ================= AI INSTRUCTIONS =================

INSTRUCTIONS = {

    "Study Assistant": """
You are CampusMate AI Study Assistant.

Help college students understand their subjects.
Support Tamil, English and Tanglish.
Explain concepts in simple language with examples.
Give exam-ready answers when requested.
Help with programming and academic doubts.
Be patient and beginner-friendly.
""",

    "Deadline Manager": """
You are CampusMate AI Deadline Assistant.

Help students plan assignments, projects and exam deadlines.
Suggest simple study schedules and task priorities.
Support Tamil, English and Tanglish.
Give practical and easy-to-follow suggestions.
""",

    "Career Assistant": """
You are CampusMate AI Career Assistant.

Help students with programming, projects, internships,
resume preparation, skills and career planning.
Give beginner-friendly guidance.
Support Tamil, English and Tanglish.
"""
}


# ================= AI RESPONSE =================

def get_ai_response(feature, history, question):

    if not API_KEY or not client:
        return "Error: GEMINI_API_KEY is missing. Check your .env file."

    contents = []

    for role, message in history:

        if role == "model":
            role = "assistant"

        if role not in ("user", "assistant"):
            continue

        contents.append(
            types.Content(
                role="user" if role == "user" else "model",
                parts=[
                    types.Part.from_text(text=message)
                ]
            )
        )

    contents.append(
        types.Content(
            role="user",
            parts=[
                types.Part.from_text(text=question)
            ]
        )
    )

    for attempt in range(3):

        try:

            response = client.models.generate_content(
                model=MODEL,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=INSTRUCTIONS[feature]
                )
            )

            if response.text:
                return response.text

            return "Sorry, I couldn't generate a response. Please try again."

        except Exception as error:

            error_message = str(error)
            error_lower = error_message.lower()

            temporary_error = (
                "503" in error_message
                or "429" in error_message
                or "timeout" in error_lower
                or "temporarily unavailable" in error_lower
            )

            if temporary_error and attempt < 2:
                time.sleep(2 * (attempt + 1))
                continue

            return f"AI Error: {error_message}"

    return "Gemini service is temporarily unavailable. Please try again later."


# ================= SIDEBAR CHAT HISTORY =================

def sidebar_history(feature):

    st.sidebar.divider()
    st.sidebar.subheader("🗂️ Chat History")

    selection_key = f"selected_{feature}"
    pending_key = f"delete_pending_{feature}"

    if st.sidebar.button(
        "＋ New Chat",
        key=f"new_{feature}",
        use_container_width=True
    ):

        new_id = create_conversation(feature)

        st.session_state[selection_key] = new_id
        st.session_state[pending_key] = None

        st.rerun()

    chats = get_conversations(feature)

    if not chats:

        new_id = create_conversation(feature)
        st.session_state[selection_key] = new_id
        st.rerun()

    chat_ids = [chat[0] for chat in chats]

    if (
        selection_key not in st.session_state
        or st.session_state[selection_key] not in chat_ids
    ):

        st.session_state[selection_key] = chat_ids[0]

    for chat_id, title in chats:

        col1, col2 = st.sidebar.columns([5, 1])

        with col1:

            if st.button(
                "💬 " + title,
                key=f"open_{feature}_{chat_id}",
                use_container_width=True
            ):

                st.session_state[selection_key] = chat_id
                st.session_state[pending_key] = None
                st.rerun()

        with col2:

            if st.button(
                "🗑️",
                key=f"delete_{feature}_{chat_id}"
            ):

                st.session_state[pending_key] = chat_id
                st.rerun()

    pending = st.session_state.get(pending_key)

    if pending and pending in chat_ids:

        st.sidebar.warning("Delete this conversation?")

        c1, c2 = st.sidebar.columns(2)

        with c1:

            if st.button("Yes", key=f"confirm_{feature}"):

                delete_conversation(pending)

                st.session_state[pending_key] = None

                remaining = get_conversations(feature)

                if remaining:
                    st.session_state[selection_key] = remaining[0][0]
                else:
                    st.session_state[selection_key] = create_conversation(feature)

                st.rerun()

        with c2:

            if st.button("Cancel", key=f"cancel_{feature}"):

                st.session_state[pending_key] = None
                st.rerun()


# ================= CHAT PAGE =================

def chat_page(feature):

    selection_key = f"selected_{feature}"

    chats = get_conversations(feature)

    if not chats:

        new_id = create_conversation(feature)
        st.session_state[selection_key] = new_id
        st.rerun()

    chat_ids = [chat[0] for chat in chats]

    if (
        selection_key not in st.session_state
        or st.session_state[selection_key] not in chat_ids
    ):

        st.session_state[selection_key] = chat_ids[0]

    chat_id = st.session_state[selection_key]

    current_title = next(
        (title for cid, title in chats if cid == chat_id),
        "New Chat"
    )

    st.title(feature)

    if feature == "Study Assistant":
        st.caption("📚 Your personal AI learning companion")

    elif feature == "Deadline Manager":
        st.caption("📅 Organise your assignments and deadlines")

    elif feature == "Career Assistant":
        st.caption("🚀 Plan your skills and career journey")

    st.divider()

    messages = get_messages(chat_id)

    for role, message in messages:

        display_role = "assistant" if role == "model" else role

        if display_role not in ["user", "assistant"]:
            display_role = "assistant"

        with st.chat_message(display_role):
            st.markdown(message)

    question = st.chat_input(
        "Ask CampusMate AI anything..."
    )

    if question:

        save_message(chat_id, "user", question)

        if current_title == "New Chat":
            update_chat_title(chat_id, question)

        with st.chat_message("user"):
            st.markdown(question)

        with st.chat_message("assistant"):

            with st.spinner("CampusMate AI is thinking..."):

                previous_messages = get_messages(chat_id)
                history = previous_messages[:-1]

                answer = get_ai_response(
                    feature,
                    history,
                    question
                )

                st.markdown(answer)

        save_message(chat_id, "assistant", answer)
        st.rerun()


# ================= HOME PAGE =================

def home_page():

    st.title("🎓 CampusMate AI")
    st.caption("Your Smart College Assistant")

    st.markdown("""
    ### Welcome to CampusMate AI!

    Your AI-powered companion for college studies,
    deadlines and career development.
    """)

    st.divider()

    col1, col2, col3 = st.columns(3)

    with col1:

        st.markdown("""
        <div style="
            border:1px solid #dddddd;
            border-radius:14px;
            padding:18px;
            min-height:145px;">
            <h3>📚 Study Assistant</h3>
            <p>Learn subjects, solve doubts and prepare for exams.</p>
        </div>
        """, unsafe_allow_html=True)

    with col2:

        st.markdown("""
        <div style="
            border:1px solid #dddddd;
            border-radius:14px;
            padding:18px;
            min-height:145px;">
            <h3>📅 Deadline Manager</h3>
            <p>Organise assignments and track important deadlines.</p>
        </div>
        """, unsafe_allow_html=True)

    with col3:

        st.markdown("""
        <div style="
            border:1px solid #dddddd;
            border-radius:14px;
            padding:18px;
            min-height:145px;">
            <h3>🚀 Career Assistant</h3>
            <p>Explore skills, projects and career opportunities.</p>
        </div>
        """, unsafe_allow_html=True)

    st.write("")

    st.subheader("✨ Your Daily Motivation")

    st.info(
        "Small steps every day lead to big achievements. "
        "Keep learning and keep growing!"
    )

    st.subheader("💡 Today's Tip")

    st.write(
        "Break a big task into smaller steps. "
        "Complete one step at a time."
    )

    st.subheader("📌 Upcoming Deadlines")

    cursor.execute("""
    SELECT title, due_date, status
    FROM tasks
    WHERE status='Pending'
    ORDER BY due_date ASC
    LIMIT 3
    """)

    tasks = cursor.fetchall()

    if tasks:

        for title, due_date, status in tasks:
            st.write(f"• **{title}** — {due_date}")

    else:

        st.caption(
            "No pending deadlines. Add your tasks in Deadline Manager."
        )


# ================= DEADLINE MANAGER =================

def deadline_page():

    st.title("📅 Deadline Manager")
    st.caption("Keep your college tasks organised.")

    with st.form("task_form"):

        task_title = st.text_input(
            "Task / Assignment Name",
            placeholder="Enter your task name"
        )

        due_date = st.date_input(
            "Due Date",
            value=date.today()
        )

        submitted = st.form_submit_button("＋ Add Task")

        if submitted:

            if task_title.strip():

                cursor.execute("""
                INSERT INTO tasks (title, due_date, status)
                VALUES (?, ?, ?)
                """, (
                    task_title.strip(),
                    due_date.isoformat(),
                    "Pending"
                ))

                conn.commit()

                st.success("Task added successfully!")
                st.rerun()

            else:

                st.warning("Please enter a task name.")

    st.divider()
    st.subheader("📋 Your Tasks")

    cursor.execute("""
    SELECT id, title, due_date, status
    FROM tasks
    ORDER BY due_date ASC
    """)

    tasks = cursor.fetchall()

    if not tasks:

        st.info("No tasks added yet.")

    else:

        for task_id, title, due_date, status in tasks:

            col1, col2, col3 = st.columns([4, 2, 1])

            with col1:

                st.write(f"**{title}**")
                st.caption(f"Due: {due_date}")

            with col2:

                if status == "Completed":
                    st.success("Completed")
                else:
                    st.warning("Pending")

            with col3:

                if status == "Pending":

                    if st.button("✓", key=f"complete_{task_id}"):

                        cursor.execute("""
                        UPDATE tasks
                        SET status='Completed'
                        WHERE id=?
                        """, (task_id,))

                        conn.commit()
                        st.rerun()

                if st.button("🗑️", key=f"remove_task_{task_id}"):

                    cursor.execute("""
                    DELETE FROM tasks
                    WHERE id=?
                    """, (task_id,))

                    conn.commit()
                    st.rerun()

    st.divider()

    chat_page("Deadline Manager")


# ================= SIDEBAR NAVIGATION =================

st.sidebar.markdown(
    '<div class="sidebar-title">🎓 CampusMate AI</div>',
    unsafe_allow_html=True
)

st.sidebar.caption("Your Smart College Assistant")
st.sidebar.divider()

menu = st.sidebar.radio(
    "Navigation",
    [
        "🏠 Home",
        "📚 Study Assistant",
        "📅 Deadline Manager",
        "🚀 Career Assistant"
    ],
    key="main_navigation"
)


# ================= SHOW CHAT HISTORY =================

if menu == "📚 Study Assistant":
    sidebar_history("Study Assistant")

elif menu == "📅 Deadline Manager":
    sidebar_history("Deadline Manager")

elif menu == "🚀 Career Assistant":
    sidebar_history("Career Assistant")


# ================= PAGE NAVIGATION =================

if menu == "🏠 Home":

    home_page()

elif menu == "📚 Study Assistant":

    chat_page("Study Assistant")

elif menu == "📅 Deadline Manager":

    deadline_page()

elif menu == "🚀 Career Assistant":

    chat_page("Career Assistant")
