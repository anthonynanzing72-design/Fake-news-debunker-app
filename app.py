from flask import Flask, render_template, request, redirect, url_for, session, flash
import pickle
import mysql.connector
from mysql.connector import pooling
from werkzeug.security import generate_password_hash, check_password_hash
from googlesearch import search
import requests
from bs4 import BeautifulSoup

# -------------------------
# APP CONFIG
# -------------------------
app = Flask(__name__)
app.secret_key = "supersecretkey_change_me"  # ⚠️ Change this in production!

# -------------------------
# DATABASE CONFIG (POOLING)
# -------------------------
dbconfig = {
    "host": "localhost",
    "user": "root",        # change to your MySQL user
    "password": "",        # change to your MySQL password
    "database": "fake_news_db"
}

try:
    connection_pool = pooling.MySQLConnectionPool(
        pool_name="mypool",
        pool_size=5,
        **dbconfig
    )
    print("✅ Database connected with pooling")
except Exception as e:
    print("❌ Database connection failed:", e)
    connection_pool = None


def get_db_cursor():
    """Get DB cursor safely"""
    conn = connection_pool.get_connection()
    return conn, conn.cursor(dictionary=True)


# -------------------------
# FIX: CLEAN PARAMS
# -------------------------
def clean_params(params):
    """Convert numpy types or bytes to Python native"""
    new_params = []
    for p in params:
        if hasattr(p, "item"):  # numpy types (np.str_, np.int64, etc.)
            new_params.append(p.item())
        elif isinstance(p, bytes):
            new_params.append(p.decode("utf-8"))
        else:
            new_params.append(p)
    return tuple(new_params)


# -------------------------
# LOAD MODEL + VECTORIZER
# -------------------------
try:
    model = pickle.load(open("model/nb_model.pkl", "rb"))
    vectorizer = pickle.load(open("vectorizer/tfidf.pkl", "rb"))
    print("✅ Model & vectorizer loaded")
except Exception as e:
    print("❌ Failed to load model/vectorizer:", e)
    model, vectorizer = None, None


# -------------------------
# TRUSTED DOMAINS
# -------------------------
TRUSTED_DOMAINS = [
    "futminna.edu.ng",   # FUTMinna official
    "vanguardngr.com",   # Vanguard Nigeria
    "facebook.com",      # Facebook official pages
    ".gov.ng"            # Nigerian government sites
]


def is_trusted(url):
    """Check if a URL belongs to trusted domains"""
    return any(domain in url for domain in TRUSTED_DOMAINS)


# -------------------------
# HELPER: Fetch Source Links (with trusted filter)
# -------------------------
def fetch_sources(news_text, num_links=3):
    """Fetch top Google and Bing news sources for given news text (trusted only)."""
    links = []

    # 🔹 Try Google search first
    try:
        for url in search(news_text, num_results=num_links * 3, stop=num_links * 3, lang="en"):
            if is_trusted(url):
                links.append(url)
            if len(links) >= num_links:
                break
    except Exception as e:
        print("⚠️ Google search failed:", e)

    # 🔹 If not enough trusted links, try Bing News
    if len(links) < num_links:
        try:
            bing_url = f"https://www.bing.com/news/search?q={news_text.replace(' ', '+')}"
            headers = {"User-Agent": "Mozilla/5.0"}
            res = requests.get(bing_url, headers=headers, timeout=5)
            soup = BeautifulSoup(res.text, "html.parser")
            for a in soup.select("a.title"):
                href = a.get("href")
                if href and is_trusted(href):
                    links.append(href)
                if len(links) >= num_links:
                    break
        except Exception as e:
            print("⚠️ Bing fallback failed:", e)

    return links


# -------------------------
# ROUTES
# -------------------------
@app.route('/')
def home():
    if "user_id" in session:
        return redirect(url_for("index"))
    return redirect(url_for("login"))


# -------------------------
# REGISTER
# -------------------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username'].strip()
        email = request.form['email'].strip()
        password = generate_password_hash(request.form['password'])

        conn, cursor = get_db_cursor()
        try:
            cursor.execute(
                "INSERT INTO users (username, email, password) VALUES (%s, %s, %s)",
                clean_params((username, email, password))
            )
            conn.commit()
            flash("✅ Registration successful! Please log in.", "success")
            return redirect(url_for("login"))
        except mysql.connector.Error as err:
            print("❌ MySQL Error:", err)
            flash("⚠️ Username or email already exists.", "danger")
        finally:
            cursor.close()
            conn.close()

    return render_template("register.html")


# -------------------------
# LOGIN
# -------------------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email'].strip()
        password = request.form['password']

        conn, cursor = get_db_cursor()
        cursor.execute("SELECT * FROM users WHERE email=%s", clean_params((email,)))
        user = cursor.fetchone()
        cursor.close()
        conn.close()

        if user and check_password_hash(user['password'], password):
            session['user_id'] = int(user['id'])
            session['username'] = user['username']
            flash("✅ Login successful!", "success")
            return redirect(url_for("index"))
        else:
            flash("❌ Invalid email or password.", "danger")

    return render_template("login.html")


# -------------------------
# LOGOUT
# -------------------------
@app.route('/logout')
def logout():
    session.clear()
    flash("👋 You have been logged out.", "info")
    return redirect(url_for("login"))


# -------------------------
# FAKE NEWS DETECTION
# -------------------------
@app.route('/index', methods=['GET', 'POST'])
def index():
    if "user_id" not in session:
        return redirect(url_for("login"))

    prediction, source_links = None, []
    if request.method == 'POST':
        news = request.form['news'].strip()

        if not news:
            flash("⚠️ Please enter a news statement.", "warning")
        else:
            vec = vectorizer.transform([news])
            pred = model.predict(vec)[0]  # "FAKE" or "REAL"

            # Save log into DB
            conn, cursor = get_db_cursor()
            cursor.execute(
                "INSERT INTO logs (user_id, news_text, prediction) VALUES (%s, %s, %s)",
                clean_params((session['user_id'], news, pred))
            )
            conn.commit()
            cursor.close()
            conn.close()

            if pred == "REAL":
                prediction = "✅ This news appears to be REAL."
                source_links = fetch_sources(news, num_links=3)
            else:
                prediction = "❌ This news appears to be FAKE."

    return render_template(
        "index.html",
        prediction=prediction,
        source_links=source_links,
        username=session.get("username")
    )


# -------------------------
# ADMIN LOGIN
# -------------------------
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']

        conn, cursor = get_db_cursor()
        cursor.execute("SELECT * FROM admins WHERE username=%s", clean_params((username,)))
        admin = cursor.fetchone()
        cursor.close()
        conn.close()

        if admin and check_password_hash(admin['password'], password):
            session['admin_id'] = int(admin['id'])
            session['admin_name'] = admin['username']
            flash("✅ Welcome Admin!", "success")
            return redirect(url_for('admin_dashboard'))
        else:
            flash("❌ Invalid admin credentials", "danger")

    return render_template("admin/login.html")


@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_id', None)
    session.pop('admin_name', None)
    flash("👋 Admin logged out.", "info")
    return redirect(url_for('admin_login'))


@app.route('/admin/dashboard')
def admin_dashboard():
    if "admin_id" not in session:
        return redirect(url_for('admin_login'))

    conn, cursor = get_db_cursor()

    # Total users
    cursor.execute("SELECT COUNT(*) AS cnt FROM users")
    total_users = cursor.fetchone()['cnt']

    # Total logs
    cursor.execute("SELECT COUNT(*) AS cnt FROM logs")
    total_logs = cursor.fetchone()['cnt']

    # Stats by prediction
    cursor.execute("SELECT prediction, COUNT(*) AS cnt FROM logs GROUP BY prediction")
    stats = cursor.fetchall()

    # Latest logs
    cursor.execute("""
        SELECT logs.news_text, logs.prediction, logs.created_at, users.username
        FROM logs 
        JOIN users ON logs.user_id = users.id
        ORDER BY logs.created_at DESC
        LIMIT 10
    """)
    latest_logs = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "admin/dashboard.html",
        total_users=total_users,
        total_logs=total_logs,
        stats=stats,
        latest_logs=latest_logs,
        admin_name=session.get("admin_name")
    )


# -------------------------
# RUN APP
# -------------------------
if __name__ == '__main__':
    app.run(debug=True)
