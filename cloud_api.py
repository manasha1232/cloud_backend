from fastapi import FastAPI
from datetime import datetime
import sqlite3

app = FastAPI(title="AI Predictive Maintenance Cloud API")
# ===== DATABASE =====
conn = sqlite3.connect("logs.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    time TEXT,
    device_id TEXT,
    temperature REAL,
    current REAL,
    vibration REAL,
    risk REAL,
    status TEXT,
    model TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    time TEXT,
    device_id TEXT,
    status TEXT,
    risk REAL
)
""")

conn.commit()

MAX_LOGS = 500

# =========================================================
# 🔵 INSERT DATA FROM RASPBERRY PI
# =========================================================
@app.post("/predict_log")
def save_log(data: dict):

    now = datetime.now().isoformat()

    cursor.execute("""
    INSERT INTO logs (time, device_id, temperature, current, vibration, risk, status, model)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        now,
        str(data.get("device_id", "unknown")),
        float(data["temperature"]),
        float(data["current"]),
        float(data["vibration"]),
        float(data["risk"]),
        str(data["status"]),
        str(data.get("model", "stacked"))
    ))

    # Save alerts
    if data["status"] in ["Critical", "Warning"]:
        cursor.execute("""
        INSERT INTO alerts (time, device_id, status, risk)
        VALUES (?, ?, ?, ?)
        """, (
            now,
            str(data.get("device_id", "unknown")),
            str(data["status"]),
            float(data["risk"])
        ))

    conn.commit()

    # Limit logs
    cursor.execute(f"""
    DELETE FROM logs
    WHERE id NOT IN (
        SELECT id FROM logs ORDER BY id DESC LIMIT {MAX_LOGS}
    )
    """)
    conn.commit()

    return {"msg": "saved"}


# =========================================================
# 🔵 LATEST DATA
# =========================================================
@app.get("/latest")
def latest():
    cursor.execute("SELECT * FROM logs ORDER BY id DESC LIMIT 1")
    row = cursor.fetchone()

    if not row:
        return {}

    return {
        "time": row[1],
        "device_id": row[2],
        "temperature": float(row[3]),
        "current": float(row[4]),
        "vibration": float(row[5]),
        "risk": float(row[6]),
        "status": row[7],
        "model": row[8]
    }


# =========================================================
# 🔵 HISTORY (TABLE)
# =========================================================
@app.get("/history")
def history():
    cursor.execute("SELECT * FROM logs ORDER BY id DESC LIMIT 100")
    rows = cursor.fetchall()

    result = []
    for r in rows:
        result.append({
            "time": r[1],
            "device_id": r[2],
            "temperature": float(r[3]),
            "current": float(r[4]),
            "vibration": float(r[5]),
            "risk": float(r[6]),
            "status": r[7],
            "model": r[8]
        })

    return result



@app.get("/alerts")
def alerts():
    cursor.execute("SELECT * FROM alerts ORDER BY id DESC LIMIT 50")
    rows = cursor.fetchall()

    return [
        {
            "time": r[1],
            "device_id": r[2],
            "status": r[3],
            "risk": float(r[4])
        }
        for r in rows
    ]


# =========================================================
# 🔵 GRAPH DATA (FOR CHARTS)
# =========================================================
@app.get("/graph")
def graph():
    cursor.execute("""
    SELECT time, temperature, current, vibration, risk
    FROM logs ORDER BY id ASC
    """)
    rows = cursor.fetchall()

    return {
        "time": [r[0] for r in rows],
        "temperature": [float(r[1]) for r in rows],
        "current": [float(r[2]) for r in rows],
        "vibration": [float(r[3]) for r in rows],
        "risk": [float(r[4]) for r in rows]
    }


# =========================================================
# 🔵 STATS (ADVANCED DASHBOARD)
# =========================================================
@app.get("/stats")
def stats():

    cursor.execute("SELECT COUNT(*) FROM logs")
    total = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM alerts WHERE status='Critical'")
    critical = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM alerts WHERE status='Warning'")
    warning = cursor.fetchone()[0]
    cursor.execute("SELECT AVG(risk) FROM logs")
    avg_risk = cursor.fetchone()[0] or 0
    return {
        "total_logs": int(total),
        "critical_events": int(critical),
        "warning_events": int(warning),
        "avg_risk": float(avg_risk)
    }
# =========================================================
# 🔵 HEALTH CHECK
# =========================================================
@app.get("/")
def root():
    return {
        "status": "running",
        "message": "AI Predictive Maintenance Cloud API"
    }