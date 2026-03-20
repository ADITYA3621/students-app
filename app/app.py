from flask import Flask, request, jsonify
import psycopg2
import os

app = Flask(__name__)

# WHY: We read DB config from environment variables, not hardcoded values.
# This is the K8s way — your Secret/ConfigMap will inject these at runtime.
def get_db():
    return psycopg2.connect(
        host=os.environ.get("DB_HOST"),       # comes from ConfigMap
        port=os.environ.get("DB_PORT"),       # comes from ConfigMap
        database=os.environ.get("DB_NAME"),   # comes from Secret
        user=os.environ.get("DB_USER"),       # comes from Secret
        password=os.environ.get("DB_PASSWORD") # comes from Secret
    )

def init_db():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id SERIAL PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            email VARCHAR(100) UNIQUE NOT NULL,
            course VARCHAR(100)
        )
    """)
    conn.commit()
    cur.close()
    conn.close()

# Health endpoint — K8s uses this for liveness/readiness probes
@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"}), 200

# GET all students from DB
@app.route("/students", methods=["GET"])
def get_students():
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT id, name, email, course FROM students")
        rows = cur.fetchall()
        students = [{"id": r[0], "name": r[1], "email": r[2], "course": r[3]} for r in rows]
        cur.close()
        conn.close()
        return jsonify(students), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# POST a new student into DB
@app.route("/students", methods=["POST"])
def add_student():
    data = request.get_json()
    if not data or not data.get("name") or not data.get("email"):
        return jsonify({"error": "name and email required"}), 400
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO students (name, email, course) VALUES (%s, %s, %s) RETURNING id",
            (data["name"], data["email"], data.get("course", ""))
        )
        new_id = cur.fetchone()[0]
        conn.commit()
        cur.close()
        conn.close()
        return jsonify({"id": new_id, "message": "Student created"}), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=8080)
