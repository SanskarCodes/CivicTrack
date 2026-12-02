import sqlite3
from pathlib import Path
from werkzeug.security import generate_password_hash

DB_PATH = Path(__file__).resolve().parent / "data" / "civictrack.db"

def connect():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con

def init_db():
    DB_PATH.parent.mkdir(exist_ok=True)
    con = connect()
    con.executescript("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('Admin','Citizen','Officer')),
        department TEXT DEFAULT '',
        is_active INTEGER NOT NULL DEFAULT 1,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS complaints(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        category TEXT NOT NULL,
        description TEXT NOT NULL,
        location TEXT NOT NULL,
        ward TEXT DEFAULT '',
        priority TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'Pending',
        citizen_id INTEGER NOT NULL,
        officer_id INTEGER,
        department TEXT NOT NULL,
        created_at TEXT NOT NULL,
        due_date TEXT NOT NULL,
        resolved_at TEXT,
        rating INTEGER,
        feedback TEXT DEFAULT '',
        latitude REAL,
        longitude REAL,
        evidence_filename TEXT DEFAULT '',
        FOREIGN KEY(citizen_id) REFERENCES users(id),
        FOREIGN KEY(officer_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS progress_updates(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        complaint_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        message TEXT NOT NULL,
        status TEXT NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(complaint_id) REFERENCES complaints(id),
        FOREIGN KEY(user_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS notifications(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        complaint_id INTEGER,
        title TEXT NOT NULL,
        message TEXT NOT NULL,
        is_read INTEGER NOT NULL DEFAULT 0,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id),
        FOREIGN KEY(complaint_id) REFERENCES complaints(id)
    );
    CREATE TABLE IF NOT EXISTS audit_logs(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        action TEXT NOT NULL,
        details TEXT NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );
    """)
    # Upgrade existing CivicTrack databases without deleting user or complaint records.
    user_columns = {r["name"] for r in con.execute("PRAGMA table_info(users)").fetchall()}
    if "is_active" not in user_columns:
        con.execute("ALTER TABLE users ADD COLUMN is_active INTEGER NOT NULL DEFAULT 1")
    complaint_columns = {r["name"] for r in con.execute("PRAGMA table_info(complaints)").fetchall()}
    for column, definition in [("latitude","REAL"),("longitude","REAL"),("evidence_filename","TEXT DEFAULT ''"),("escalated_at","TEXT")]:
        if column not in complaint_columns:
            con.execute(f"ALTER TABLE complaints ADD COLUMN {column} {definition}")

    demo_users = [
        ("System Administrator","admin@civictrack.in","admin123","Admin",""),
        ("Aarav Sharma","citizen@civictrack.in","citizen123","Citizen",""),
        ("Meera Kapoor","meera@civictrack.in","citizen123","Citizen",""),
        ("Rohit Sharma","rohit@civictrack.in","officer123","Officer","Roads"),
        ("Neha Verma","neha@civictrack.in","officer123","Officer","Sanitation"),
        ("Karan Singh","karan@civictrack.in","officer123","Officer","Water Supply"),
        ("Simran Kaur","simran@civictrack.in","officer123","Officer","Electrical"),
        ("Arjun Mehta","arjun@civictrack.in","officer123","Officer","Drainage"),
    ]
    for name,email,password,role,dept in demo_users:
        con.execute("""INSERT OR IGNORE INTO users(name,email,password_hash,role,department)
                       VALUES(?,?,?,?,?)""",
                    (name,email,generate_password_hash(password),role,dept))

    if con.execute("SELECT COUNT(*) FROM complaints").fetchone()[0] == 0:
        import random
        from datetime import date, datetime, timedelta
        random.seed(22)
        citizen_ids = {
            r["email"]: r["id"] for r in con.execute(
                "SELECT id,email FROM users WHERE role='Citizen'"
            ).fetchall()
        }
        officers = {r["department"]:r["id"] for r in con.execute(
            "SELECT id,department FROM users WHERE role='Officer'"
        ).fetchall()}
        examples = [
            ("Pothole near bus stand","Roads","A deep pothole is creating a safety risk for two-wheelers.","Leela Bhawan Road","Ward 12","High"),
            ("Garbage collection missed","Sanitation","Waste has not been collected for three consecutive days.","Model Town Market","Ward 8","Medium"),
            ("Streetlight outage","Electrical","Streetlight near the public park is not functioning.","Urban Estate Park","Ward 4","Low"),
            ("Water pipeline leakage","Water Supply","Continuous leakage from the main supply pipeline.","Tripuri Road","Ward 15","High"),
            ("Drain overflow","Drainage","Drain is overflowing and causing waterlogging.","Green Park","Ward 6","Critical"),
            ("Broken footpath tiles","Roads","Footpath tiles are damaged near the school entrance.","Civil Lines","Ward 3","Low"),
            ("Irregular water supply","Water Supply","Residents have reported low water pressure since morning.","Dashmesh Nagar","Ward 10","Medium"),
            ("Open garbage point","Sanitation","An unauthorised garbage dump has formed beside the market.","SST Nagar","Ward 11","High"),
            ("Damaged electric pole","Electrical","A damaged streetlight pole needs urgent inspection.","Rajpura Road","Ward 2","Critical"),
            ("Blocked sewer line","Drainage","Sewer blockage is causing foul smell in the neighbourhood.","New Lal Bagh","Ward 7","High"),
            ("Road surface damage","Roads","Road surface has deteriorated after recent rainfall.","Bhadson Road","Ward 14","Medium"),
            ("Missed door-to-door pickup","Sanitation","Door-to-door waste pickup did not arrive today.","Urban Estate Phase 2","Ward 5","Low")
        ]
        statuses = ["Pending","Assigned","In Progress","Resolved","Pending","In Progress"]
        today = date.today()
        for i in range(42):
            title,dept,desc,loc,ward,priority = examples[i % len(examples)]
            citizen_email = "citizen@civictrack.in" if i % 3 else "meera@civictrack.in"
            citizen_id = citizen_ids[citizen_email]
            age = random.randint(0,27)
            created = today - timedelta(days=age)
            sla = {"Sanitation":1,"Electrical":2,"Water Supply":2,"Drainage":3,"Roads":7}.get(dept,5)
            due = created + timedelta(days=sla)
            status = statuses[(i + random.randint(0,4)) % len(statuses)]
            if age > sla and status != "Resolved":
                status = random.choice(["Pending","In Progress","Assigned"])
            officer_id = officers.get(dept) if status != "Pending" or random.random() > .4 else None
            resolved_at = (created + timedelta(days=max(1,age//2))).isoformat() if status == "Resolved" else None
            cur = con.execute("""
                INSERT INTO complaints(title,category,description,location,ward,priority,status,
                    citizen_id,officer_id,department,created_at,due_date,resolved_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,(title,dept,desc,loc,ward,priority,status,citizen_id,officer_id,dept,
                 datetime.combine(created,datetime.min.time()).isoformat(),due.isoformat(),resolved_at))
            cid = cur.lastrowid
            con.execute("""INSERT INTO progress_updates(complaint_id,user_id,message,status)
                           VALUES(?,?,?,?)""",
                        (cid,citizen_id,"Your complaint has been registered with CivicTrack.","Pending"))
            if status in ("Assigned","In Progress","Resolved") and officer_id:
                con.execute("""INSERT INTO progress_updates(complaint_id,user_id,message,status)
                               VALUES(?,?,?,?)""",
                            (cid,officer_id,"The department has reviewed this complaint.","Assigned"))
    con.commit()
    con.close()
