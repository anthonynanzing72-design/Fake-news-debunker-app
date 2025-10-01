import mysql.connector
from werkzeug.security import generate_password_hash

db = mysql.connector.connect(
    host="localhost",
    user="root",
    password="",
    database="fake_news_db"
)
cursor = db.cursor()

username = "admin"
raw_password = "AdminPass123"
hashed = generate_password_hash(raw_password)

cursor.execute("INSERT INTO admins (username, password) VALUES (%s, %s)", (username, hashed))
db.commit()

print("✅ Admin created:", username)
cursor.close()
db.close()
