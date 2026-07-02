import streamlit as st
import time
import json
import os
import pandas as pd
import fitz  # PyMuPDF
from datetime import datetime
from PIL import Image
import io
import base64

# --- CONFIGURATION ---
st.set_page_config(page_title="KSP Mock Exam Platform", layout="wide", page_icon="🚓")
DATA_DIR = "data"
USERS_FILE = os.path.join(DATA_DIR, "users.json")
RESULTS_FILE = os.path.join(DATA_DIR, "results.json")
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")
PDF_PATH = os.path.join(DATA_DIR, "question_paper.pdf")
ANSWER_KEY_FILE = os.path.join(DATA_DIR, "answer_key.json")

if not os.path.exists(DATA_DIR):
    os.makedirs(DATA_DIR)

# --- HELPERS ---
def load_json(filepath, default):
    if not os.path.exists(filepath):
        save_json(filepath, default)
        return default
    with open(filepath, "r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return default

def save_json(filepath, data):
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

def get_pdf_page_image(page_num, zoom=1.5):
    """Convert a PDF page to a PIL Image."""
    if not os.path.exists(PDF_PATH):
        return None
    doc = fitz.open(PDF_PATH)
    if page_num >= len(doc):
        return None
    page = doc[page_num]
    mat = fitz.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=mat)
    img_bytes = pix.tobytes("png")
    doc.close()
    return Image.open(io.BytesIO(img_bytes))

def get_pdf_total_pages():
    if not os.path.exists(PDF_PATH):
        return 0
    doc = fitz.open(PDF_PATH)
    pages = len(doc)
    doc.close()
    return pages

# --- LOAD DATA ---
users_db = load_json(USERS_FILE, {"admin": {"password": "admin", "role": "admin"}})
results_db = load_json(RESULTS_FILE, [])
settings_db = load_json(SETTINGS_FILE, {
    "exam_posted": False,
    "total_questions": 100,
    "time_limit_minutes": 90
})
answer_key = load_json(ANSWER_KEY_FILE, {})

# --- CUSTOM CSS ---
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap');
    html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

    .main { background-color: #f5f7fa; }

    .ksp-header {
        background: linear-gradient(135deg, #1a237e 0%, #283593 50%, #3949ab 100%);
        color: white;
        padding: 20px 30px;
        border-radius: 12px;
        margin-bottom: 20px;
        text-align: center;
    }
    .ksp-header h1 { margin: 0; font-size: 2rem; font-weight: 700; }
    .ksp-header p { margin: 5px 0 0 0; opacity: 0.85; font-size: 1rem; }

    .stat-card {
        background: white;
        border-radius: 12px;
        padding: 20px;
        text-align: center;
        box-shadow: 0 2px 12px rgba(0,0,0,0.08);
        border-left: 5px solid #3949ab;
    }
    .stat-card h2 { margin: 0; font-size: 2rem; color: #1a237e; }
    .stat-card p { margin: 5px 0 0 0; color: #666; font-size: 0.9rem; }

    .omr-grid { display: flex; flex-wrap: wrap; gap: 4px; }

    .timer-box {
        background: linear-gradient(135deg, #1a237e, #3949ab);
        color: white;
        border-radius: 12px;
        padding: 15px;
        text-align: center;
        margin-bottom: 15px;
    }
    .timer-box .time-val { font-size: 2.5rem; font-weight: 700; letter-spacing: 2px; }
    .timer-box .time-label { font-size: 0.8rem; opacity: 0.8; }

    .result-card {
        background: white;
        border-radius: 12px;
        padding: 25px;
        box-shadow: 0 4px 20px rgba(0,0,0,0.1);
        margin-bottom: 15px;
    }

    .score-hero {
        background: linear-gradient(135deg, #1a237e, #3949ab);
        color: white;
        border-radius: 16px;
        padding: 35px;
        text-align: center;
        margin-bottom: 20px;
    }
    .score-hero h1 { font-size: 4rem; margin: 0; }
    .score-hero p { font-size: 1.1rem; opacity: 0.9; margin: 5px 0 0 0; }

    .stButton > button {
        border-radius: 8px;
        font-weight: 600;
        transition: all 0.2s;
    }
    .stButton > button:hover { transform: translateY(-1px); box-shadow: 0 4px 12px rgba(0,0,0,0.15); }
</style>
""", unsafe_allow_html=True)

# --- SESSION STATE ---
for key, default in [
    ("logged_in", False), ("username", None), ("role", None),
    ("test_started", False), ("test_submitted", False),
    ("current_page", 0), ("answers", {}), ("start_time", None)
]:
    if key not in st.session_state:
        st.session_state[key] = default

# -------------------------------------------------------------------
# LOGIN / REGISTER
# -------------------------------------------------------------------
def show_login():
    st.markdown("""
    <div class='ksp-header'>
        <h1>🚓 KSP Mock Exam Platform</h1>
        <p>Karnataka State Police — Recruitment Examination</p>
    </div>
    """, unsafe_allow_html=True)

    col1, col2, col3 = st.columns([1, 1.5, 1])
    with col2:
        tab1, tab2 = st.tabs(["🔑 Login", "📝 Student Registration"])

        with tab1:
            username = st.text_input("Username", placeholder="Enter your username")
            password = st.text_input("Password", type="password", placeholder="Enter your password")
            if st.button("Login", type="primary", use_container_width=True):
                uname = username.strip().lower()
                if uname in users_db and users_db[uname]["password"] == password:
                    st.session_state.logged_in = True
                    st.session_state.username = uname
                    st.session_state.role = users_db[uname]["role"]
                    st.rerun()
                else:
                    st.error("❌ Invalid credentials. Please try again.")

        with tab2:
            new_user = st.text_input("Full Name (used as username)")
            new_pass = st.text_input("Choose Password", type="password")
            confirm = st.text_input("Confirm Password", type="password")
            if st.button("Register", type="primary", use_container_width=True):
                uname = new_user.strip().lower()
                if not uname or not new_pass:
                    st.error("Please fill all fields.")
                elif uname in users_db:
                    st.error("Username already taken!")
                elif new_pass != confirm:
                    st.error("Passwords do not match!")
                else:
                    users_db[uname] = {"password": new_pass, "role": "student"}
                    save_json(USERS_FILE, users_db)
                    st.success("✅ Registered! Go to the Login tab to sign in.")

def logout():
    for key in ["logged_in", "username", "role", "test_started",
                "test_submitted", "current_page", "answers", "start_time"]:
        st.session_state[key] = False if key == "logged_in" else (
            0 if key == "current_page" else ({} if key == "answers" else None))
    st.rerun()

# -------------------------------------------------------------------
# ADMIN DASHBOARD
# -------------------------------------------------------------------
def admin_dashboard():
    st.markdown("<div class='ksp-header'><h1>🛠️ Admin Dashboard</h1><p>KSP Mock Exam Management</p></div>",
                unsafe_allow_html=True)

    with st.sidebar:
        st.markdown(f"### 👤 {st.session_state.username.title()}")
        st.caption("Role: Administrator")
        st.divider()
        # Quick stats
        st.metric("Total Students", sum(1 for u in users_db.values() if u["role"] == "student"))
        st.metric("Results Submitted", len(results_db))
        st.metric("Exam Status", "✅ POSTED" if settings_db["exam_posted"] else "❌ NOT POSTED")
        st.divider()
        if st.button("🚪 Logout", use_container_width=True):
            logout()

    tab1, tab2, tab3 = st.tabs(["📄 Question Paper & Answer Key", "⚙️ Exam Settings", "📊 Student Results"])

    # --- Tab 1: Question Paper & Answer Key ---
    with tab1:
        st.subheader("Upload Question Paper PDF")
        pdf_file = st.file_uploader("Upload your KSP Question Paper (PDF)", type=["pdf"])
        if pdf_file and st.button("Save PDF", type="primary"):
            with open(PDF_PATH, "wb") as f:
                f.write(pdf_file.read())
            st.success(f"✅ PDF saved! ({get_pdf_total_pages()} pages detected)")
            st.rerun()

        if os.path.exists(PDF_PATH):
            st.success(f"📄 Question paper loaded — **{get_pdf_total_pages()} pages**")
            # Preview first page
            img = get_pdf_page_image(0, zoom=1.0)
            if img:
                st.image(img, caption="Page 1 Preview", use_container_width=True)

        st.divider()
        st.subheader("Set Answer Key")
        total_q = settings_db.get("total_questions", 100)
        st.info(f"Enter the correct option (A/B/C/D) for each of the {total_q} questions.")

        with st.expander("📋 Open Answer Key Editor", expanded=False):
            cols = st.columns(5)
            temp_key = {}
            for i in range(1, total_q + 1):
                col = cols[(i - 1) % 5]
                with col:
                    current_ans = answer_key.get(str(i), "A")
                    ans = st.selectbox(f"Q{i}", ["A", "B", "C", "D"],
                                       index=["A", "B", "C", "D"].index(current_ans),
                                       key=f"ak_{i}")
                    temp_key[str(i)] = ans

            if st.button("💾 Save Answer Key", type="primary"):
                save_json(ANSWER_KEY_FILE, temp_key)
                st.success("✅ Answer key saved!")
                st.rerun()

        st.divider()
        st.subheader("Or Upload Answer Key via CSV")
        st.info("CSV must have two columns: `question_no` (1-100) and `answer` (A/B/C/D)")
        ak_csv = st.file_uploader("Upload Answer Key CSV", type=["csv"])
        if ak_csv and st.button("Import Answer Key"):
            try:
                df = pd.read_csv(ak_csv)
                temp_key = {}
                for _, row in df.iterrows():
                    temp_key[str(int(row["question_no"]))] = str(row["answer"]).strip().upper()
                save_json(ANSWER_KEY_FILE, temp_key)
                st.success(f"✅ Imported {len(temp_key)} answers!")
                st.rerun()
            except Exception as e:
                st.error(f"Error: {e}")

    # --- Tab 2: Settings ---
    with tab2:
        st.subheader("Exam Configuration")
        col1, col2 = st.columns(2)
        with col1:
            total_q = st.number_input("Total Questions", min_value=1, max_value=200,
                                       value=settings_db.get("total_questions", 100))
        with col2:
            time_mins = st.number_input("Time Limit (minutes)", min_value=1, max_value=360,
                                         value=settings_db.get("time_limit_minutes", 90))

        if st.button("Save Settings"):
            settings_db["total_questions"] = int(total_q)
            settings_db["time_limit_minutes"] = int(time_mins)
            save_json(SETTINGS_FILE, settings_db)
            st.success("Settings saved!")

        st.divider()
        st.subheader("Exam Visibility")
        can_post = os.path.exists(PDF_PATH) and len(answer_key) > 0
        if settings_db["exam_posted"]:
            st.success("✅ Exam is currently LIVE and visible to students.")
            if st.button("🔒 Un-post Exam", type="secondary"):
                settings_db["exam_posted"] = False
                save_json(SETTINGS_FILE, settings_db)
                st.rerun()
        else:
            st.warning("❌ Exam is NOT posted. Students cannot see it.")
            if not can_post:
                st.error("Please upload a PDF and set the answer key before posting.")
            if st.button("🚀 Post Exam Now", type="primary", disabled=not can_post):
                settings_db["exam_posted"] = True
                save_json(SETTINGS_FILE, settings_db)
                st.rerun()

        st.divider()
        if st.button("🗑️ Clear All Results", type="secondary"):
            save_json(RESULTS_FILE, [])
            st.success("All results cleared.")
            st.rerun()

    # --- Tab 3: Results ---
    with tab3:
        st.subheader("Student Results")
        if results_db:
            df_r = pd.DataFrame(results_db)
            st.dataframe(df_r, use_container_width=True)
            # Download
            csv = df_r.to_csv(index=False)
            st.download_button("📥 Download Results CSV", csv, "results.csv", "text/csv")
        else:
            st.info("No results yet.")

# -------------------------------------------------------------------
# STUDENT EXAM
# -------------------------------------------------------------------
def student_dashboard():
    with st.sidebar:
        st.markdown(f"### 👤 {st.session_state.username.title()}")
        st.caption("Role: Student")
        st.divider()
        if st.session_state.test_started and not st.session_state.test_submitted:
            show_timer_sidebar()
        if st.button("🚪 Logout", use_container_width=True):
            logout()

    if not settings_db["exam_posted"]:
        st.markdown("<div class='ksp-header'><h1>🚧 No Exam Available</h1></div>", unsafe_allow_html=True)
        st.info("The administrator has not posted an exam yet. Please check back later.")
        return

    # Count this student's attempts
    MAX_ATTEMPTS = 5
    my_attempts = [r for r in results_db if r["username"] == st.session_state.username]
    attempt_count = len(my_attempts)

    # If they are mid-exam, continue
    if st.session_state.test_started and not st.session_state.test_submitted:
        show_exam()
        return

    # If just submitted, show results
    if st.session_state.test_submitted:
        show_results()
        return

    # If they have used all attempts, show history only
    if attempt_count >= MAX_ATTEMPTS:
        show_attempts_history(my_attempts, attempts_exhausted=True)
        return

    # If they have prior attempts but still have remaining ones
    if attempt_count > 0:
        show_attempts_history(my_attempts, attempts_exhausted=False)
        return

    # First time — show start screen
    show_start_screen()

def show_timer_sidebar():
    elapsed = time.time() - st.session_state.start_time
    remaining = max(0, settings_db["time_limit_minutes"] * 60 - elapsed)
    mins, secs = divmod(int(remaining), 60)
    color = "#e53935" if remaining < 300 else "white"
    st.markdown(f"""
    <div class='timer-box'>
        <div class='time-label'>⏱️ TIME REMAINING</div>
        <div class='time-val' style='color:{color}'>{mins:02d}:{secs:02d}</div>
    </div>
    """, unsafe_allow_html=True)
    st.progress(1 - (remaining / (settings_db["time_limit_minutes"] * 60)))

    # Answered count
    answered = len(st.session_state.answers)
    total = settings_db["total_questions"]
    st.metric("Answered", f"{answered}/{total}")

    if remaining <= 0:
        st.session_state.test_submitted = True
        do_submit()
        st.rerun()


def show_attempts_history(my_attempts, attempts_exhausted):
    MAX_ATTEMPTS = 5
    attempt_count = len(my_attempts)
    st.markdown("<div class='ksp-header'><h1>🚓 KSP Mock Exam — Attempt History</h1></div>", unsafe_allow_html=True)

    col1, col2 = st.columns(2)
    col1.metric("Attempts Used", f"{attempt_count} / {MAX_ATTEMPTS}")
    best = max(my_attempts, key=lambda x: x['score'])
    col2.metric("🏆 Best Score", best['score'])

    st.subheader("📋 Your Past Attempts")
    for i, res in enumerate(my_attempts, 1):
        with st.expander(f"Attempt {i} — Score: {res['score']} | Date: {res['date']}", expanded=(i == attempt_count)):
            c1, c2, c3 = st.columns(3)
            c1.metric("✅ Correct", res['correct'])
            c2.metric("❌ Incorrect", res['incorrect'])
            c3.metric("⚪ Unattempted", res['unattempted'])
            pct = (res['score'] / res['total_questions']) * 100
            st.progress(max(0, pct / 100), text=f"{pct:.1f}%")

    st.divider()
    if attempts_exhausted:
        st.error(f"🚫 You have used all {MAX_ATTEMPTS} attempts. No more attempts are allowed.")
    else:
        remaining = MAX_ATTEMPTS - attempt_count
        st.info(f"You have **{remaining}** attempt(s) remaining out of {MAX_ATTEMPTS}.")
        _, col, _ = st.columns([1, 1, 1])
        with col:
            if st.button(f"🔄 Start Attempt {attempt_count + 1}", type="primary", use_container_width=True):
                st.session_state.test_started = True
                st.session_state.test_submitted = False
                st.session_state.start_time = time.time()
                st.session_state.current_page = 0
                st.session_state.answers = {}
                st.rerun()

def show_start_screen():
    st.markdown("<div class='ksp-header'><h1>🚓 KSP Mock Exam</h1><p>Karnataka State Police — Recruitment Examination</p></div>",
                unsafe_allow_html=True)

    total_q = settings_db.get("total_questions", 100)
    time_mins = settings_db.get("time_limit_minutes", 90)

    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown(f"<div class='stat-card'><h2>{total_q}</h2><p>Total Questions</p></div>", unsafe_allow_html=True)
    with col2:
        st.markdown(f"<div class='stat-card'><h2>{time_mins} min</h2><p>Duration</p></div>", unsafe_allow_html=True)
    with col3:
        st.markdown("<div class='stat-card'><h2>−0.25</h2><p>Penalty per Wrong</p></div>", unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("""
    #### 📋 Instructions
    - The question paper PDF will be displayed on the **left panel**.
    - Select your answers (**A / B / C / D**) in the answer sheet on the **right panel**.
    - You can scroll through the PDF pages using the page navigation.
    - **Marking Scheme:** +1 for correct, −0.25 for incorrect, 0 for unattempted.
    - You are allowed a maximum of **5 attempts** for this exam.
    - The exam will **auto-submit** when the timer reaches zero.
    """)

    _, col, _ = st.columns([1, 1, 1])
    with col:
        if st.button("🚀 Start Exam", type="primary", use_container_width=True):
            st.session_state.test_started = True
            st.session_state.start_time = time.time()
            st.session_state.current_page = 0
            st.session_state.answers = {}
            st.rerun()

def show_exam():
    total_pages = get_pdf_total_pages()
    total_q = settings_db.get("total_questions", 100)

    # Split screen
    left_col, right_col = st.columns([1.4, 1])

    with left_col:
        st.markdown("### 📄 Question Paper")
        if total_pages > 0:
            col_prev, col_info, col_next = st.columns([1, 2, 1])
            with col_prev:
                if st.button("⬅️ Prev Page", disabled=(st.session_state.current_page == 0)):
                    st.session_state.current_page -= 1
                    st.rerun()
            with col_info:
                st.markdown(f"<p style='text-align:center;margin-top:8px;'>Page {st.session_state.current_page + 1} of {total_pages}</p>",
                            unsafe_allow_html=True)
            with col_next:
                if st.button("Next Page ➡️", disabled=(st.session_state.current_page >= total_pages - 1)):
                    st.session_state.current_page += 1
                    st.rerun()

            img = get_pdf_page_image(st.session_state.current_page, zoom=1.6)
            if img:
                st.image(img, use_container_width=True)
        else:
            st.warning("Question paper PDF not found.")

    with right_col:
        st.markdown("### 📝 Answer Sheet")
        answered = len(st.session_state.answers)
        st.progress(answered / total_q, text=f"{answered}/{total_q} answered")

        st.markdown("---")
        options = ["A", "B", "C", "D"]

        # Show questions in batches of 10
        batch = st.selectbox("Jump to questions:",
                              [f"Q{i}-Q{min(i+9, total_q)}" for i in range(1, total_q + 1, 10)])
        start_q = int(batch.split("-")[0][1:])
        end_q = min(start_q + 9, total_q + 1)

        for q_num in range(start_q, end_q):
            current_ans = st.session_state.answers.get(str(q_num), None)
            idx = options.index(current_ans) if current_ans else None
            selected = st.radio(
                f"**Q{q_num}**",
                options,
                index=idx,
                horizontal=True,
                key=f"q_{q_num}"
            )
            if selected:
                st.session_state.answers[str(q_num)] = selected

        st.markdown("---")
        if st.button("✅ Submit Exam", type="primary", use_container_width=True):
            do_submit()
            st.rerun()

    # Auto-refresh every second so the sidebar timer ticks in real-time.
    # Placed here (end of show_exam) so ALL content renders before the rerun.
    time.sleep(1)
    st.rerun()

def do_submit():
    total_q = settings_db.get("total_questions", 100)
    score = 0.0
    correct = 0
    incorrect = 0
    unattempted = 0

    for q_num in range(1, total_q + 1):
        user_ans = st.session_state.answers.get(str(q_num), None)
        correct_ans = answer_key.get(str(q_num), None)
        if user_ans is None:
            unattempted += 1
        elif user_ans == correct_ans:
            score += 1
            correct += 1
        else:
            score -= 0.25
            incorrect += 1

    record = {
        "username": st.session_state.username,
        "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "score": round(score, 2),
        "correct": correct,
        "incorrect": incorrect,
        "unattempted": unattempted,
        "total_questions": total_q,
        "answers": st.session_state.answers
    }
    results_db.append(record)
    save_json(RESULTS_FILE, results_db)
    st.session_state.test_submitted = True

def show_results():
    # Find this student's result
    my_result = None
    for res in results_db:
        if res["username"] == st.session_state.username:
            my_result = res
            break

    if not my_result:
        st.error("Results not found.")
        return

    st.markdown(f"""
    <div class='score-hero'>
        <h1>{my_result['score']}</h1>
        <p>Your Final Score (out of {my_result['total_questions']})</p>
        <p style='opacity:0.7'>Exam completed on {my_result['date']}</p>
    </div>
    """, unsafe_allow_html=True)

    col1, col2, col3 = st.columns(3)
    col1.metric("✅ Correct", my_result['correct'])
    col2.metric("❌ Incorrect", my_result['incorrect'])
    col3.metric("⚪ Unattempted", my_result['unattempted'])

    total_q = my_result['total_questions']
    percentage = (my_result['score'] / total_q) * 100
    st.markdown(f"**Percentage: {percentage:.1f}%**")
    if percentage >= 50:
        st.success("🎉 Congratulations! You have passed the mock exam!")
    else:
        st.error("📚 Keep practising! You need 50% to pass.")

    st.divider()
    st.subheader("📋 Your Answer Sheet vs Answer Key")
    user_answers = my_result.get("answers", {})
    rows = []
    for q_num in range(1, total_q + 1):
        user_ans = user_answers.get(str(q_num), "—")
        correct_ans = answer_key.get(str(q_num), "?")
        status = "✅" if user_ans == correct_ans else ("⚪" if user_ans == "—" else "❌")
        rows.append({"Q No.": q_num, "Your Answer": user_ans, "Correct Answer": correct_ans, "Status": status})
    df = pd.DataFrame(rows)
    st.dataframe(df, use_container_width=True, height=400)

# -------------------------------------------------------------------
# MAIN ROUTER
# -------------------------------------------------------------------
if not st.session_state.logged_in:
    show_login()
elif st.session_state.role == "admin":
    admin_dashboard()
else:
    student_dashboard()
