from datetime import date, timedelta, datetime
from database import connect
from models import Complaint, RoadsDepartment, SanitationDepartment, GeneralDepartment

SLA_DAYS = {"Sanitation":1,"Electrical":2,"Water Supply":2,"Drainage":3,"Roads":7,"Other":5}

def department_handler(department):
    if department == "Roads":
        return RoadsDepartment()
    if department == "Sanitation":
        return SanitationDepartment()
    return GeneralDepartment()

class ComplaintService:
    def create(self, citizen_id, title, category, description, location, ward, priority,
               latitude=None, longitude=None, evidence_filename=""):
        department = category
        due = date.today() + timedelta(days=SLA_DAYS.get(department,5))
        created = datetime.now().isoformat(timespec="seconds")
        con = connect()
        cur = con.execute("""INSERT INTO complaints
            (title,category,description,location,ward,priority,status,citizen_id,
             department,created_at,due_date,latitude,longitude,evidence_filename)
            VALUES(?,?,?,?,?,?,'Pending',?,?,?,?,?, ?,?)""",
            (title,category,description,location,ward,priority,citizen_id,
             department,created,due.isoformat(),latitude,longitude,evidence_filename))
        cid = cur.lastrowid
        con.execute("""INSERT INTO progress_updates(complaint_id,user_id,message,status)
                       VALUES(?,?,?,'Pending')""",
                    (cid,citizen_id,"Complaint submitted. Our municipal team will review it shortly."))
        con.execute("INSERT INTO audit_logs(user_id,action,details) VALUES(?,?,?)",
                    (citizen_id,"Complaint created",f"CT-{cid:04d}"))
        for admin in con.execute("SELECT id FROM users WHERE role='Admin'").fetchall():
            con.execute("INSERT INTO notifications(user_id,complaint_id,title,message) VALUES(?,?,?,?)",
                        (admin["id"],cid,"New complaint registered",
                         f"CT-{cid:04d} · {title} has been submitted for review."))
        con.commit()
        con.close()
        return cid

    def assign(self, complaint_id, officer_id, admin_id):
        con = connect()
        officer = con.execute("SELECT * FROM users WHERE id=? AND role='Officer'",(officer_id,)).fetchone()
        complaint = con.execute("SELECT * FROM complaints WHERE id=?",(complaint_id,)).fetchone()
        if not officer or not complaint:
            con.close()
            raise ValueError("Invalid complaint or officer.")
        con.execute("""UPDATE complaints SET officer_id=?,department=?,status='Assigned'
                       WHERE id=?""",(officer_id,officer["department"],complaint_id))
        note = department_handler(officer["department"]).assignment_message(f"CT-{complaint_id:04d}")
        con.execute("""INSERT INTO progress_updates(complaint_id,user_id,message,status)
                       VALUES(?,?,?,'Assigned')""",(complaint_id,admin_id,note))
        con.execute("INSERT INTO audit_logs(user_id,action,details) VALUES(?,?,?)",
                    (admin_id,"Complaint assigned",f"CT-{complaint_id:04d}"))
        con.execute("INSERT INTO notifications(user_id,complaint_id,title,message) VALUES(?,?,?,?)",
                    (complaint["citizen_id"],complaint_id,"Complaint assigned",
                     f"CT-{complaint_id:04d} has been assigned to {officer['name']} ({officer['department']})."))
        con.execute("INSERT INTO notifications(user_id,complaint_id,title,message) VALUES(?,?,?,?)",
                    (officer_id,complaint_id,"New work assigned",
                     f"You have been assigned CT-{complaint_id:04d}: {complaint['title']}."))
        con.commit()
        con.close()

    def update(self, complaint_id, user_id, status, message):
        if status not in Complaint.VALID_STATUSES:
            raise ValueError("Invalid status.")
        con = connect()
        con.execute("""UPDATE complaints SET status=?,
            resolved_at=CASE WHEN ?='Resolved' THEN CURRENT_TIMESTAMP ELSE NULL END
            WHERE id=?""",(status,status,complaint_id))
        con.execute("""INSERT INTO progress_updates(complaint_id,user_id,message,status)
                       VALUES(?,?,?,?)""",(complaint_id,user_id,message,status))
        con.execute("INSERT INTO audit_logs(user_id,action,details) VALUES(?,?,?)",
                    (user_id,"Progress updated",f"CT-{complaint_id:04d}: {status}"))
        target = con.execute("SELECT citizen_id FROM complaints WHERE id=?",(complaint_id,)).fetchone()
        if target:
            con.execute("INSERT INTO notifications(user_id,complaint_id,title,message) VALUES(?,?,?,?)",
                        (target["citizen_id"],complaint_id,"Complaint status updated",
                         f"CT-{complaint_id:04d} is now marked {status}. {message}"))
        con.commit()
        con.close()

    def reopen(self, complaint_id, citizen_id, reason):
        con = connect()
        cur = con.execute("""UPDATE complaints SET status='Reopened',resolved_at=NULL
            WHERE id=? AND citizen_id=? AND status='Resolved'""",(complaint_id,citizen_id))
        if cur.rowcount:
            con.execute("""INSERT INTO progress_updates(complaint_id,user_id,message,status)
                           VALUES(?,?,?,'Reopened')""",
                        (complaint_id,citizen_id,f"Citizen requested reopening: {reason}"))
            target=con.execute("SELECT officer_id FROM complaints WHERE id=?",(complaint_id,)).fetchone()
            recipients=[r["id"] for r in con.execute("SELECT id FROM users WHERE role='Admin'").fetchall()]
            if target and target["officer_id"]: recipients.append(target["officer_id"])
            for recipient in set(recipients):
                con.execute("INSERT INTO notifications(user_id,complaint_id,title,message) VALUES(?,?,?,?)",
                            (recipient,complaint_id,"Complaint reopened",
                             f"CT-{complaint_id:04d} was reopened by the citizen: {reason}"))
        con.commit()
        con.close()

    def feedback(self, complaint_id, citizen_id, rating, feedback):
        con = connect()
        con.execute("""UPDATE complaints SET rating=?,feedback=?
                       WHERE id=? AND citizen_id=? AND status='Resolved'""",
                    (rating,feedback,complaint_id,citizen_id))
        con.commit()
        con.close()


    def process_sla_escalations(self):
        """Escalate each open complaint once when its SLA due date has passed."""
        con=connect()
        overdue=con.execute("""SELECT id,title,citizen_id,officer_id,due_date FROM complaints
            WHERE status!='Resolved' AND date(due_date)<date('now') AND escalated_at IS NULL""").fetchall()
        admin_ids=[r["id"] for r in con.execute("SELECT id FROM users WHERE role='Admin' AND is_active=1").fetchall()]
        for item in overdue:
            con.execute("UPDATE complaints SET escalated_at=CURRENT_TIMESTAMP WHERE id=?",(item["id"],))
            recipients=set(admin_ids)
            if item["officer_id"]: recipients.add(item["officer_id"])
            for uid in recipients:
                con.execute("""INSERT INTO notifications(user_id,complaint_id,title,message)
                    VALUES(?,?,?,?)""",(uid,item["id"],"SLA escalation",
                    f"CT-{item['id']:04d} · {item['title']} passed its SLA deadline ({item['due_date']})."))
            if admin_ids:
                con.execute("INSERT INTO audit_logs(user_id,action,details) VALUES(?,?,?)",
                    (admin_ids[0],"SLA escalated",f"CT-{item['id']:04d} automatically escalated after its due date."))
        con.commit()
        count=len(overdue)
        con.close()
        return count


class UserService:
    def authenticate(self, email, password):
        from werkzeug.security import check_password_hash
        con = connect()
        row = con.execute("SELECT * FROM users WHERE lower(email)=lower(?) AND is_active=1",(email.strip(),)).fetchone()
        con.close()
        if row and check_password_hash(row["password_hash"],password):
            return dict(row)
        return None

    def get_user(self, user_id):
        con = connect()
        row = con.execute("SELECT * FROM users WHERE id=?",(user_id,)).fetchone()
        con.close()
        return dict(row) if row else None

class DashboardService:
    def complaints(self, role, user_id=None):
        con = connect()
        if role == "Citizen":
            rows = con.execute("""SELECT c.*,u.name citizen_name,o.name officer_name
                FROM complaints c JOIN users u ON c.citizen_id=u.id
                LEFT JOIN users o ON c.officer_id=o.id
                WHERE c.citizen_id=? ORDER BY c.id DESC""",(user_id,)).fetchall()
        elif role == "Officer":
            rows = con.execute("""SELECT c.*,u.name citizen_name,o.name officer_name
                FROM complaints c JOIN users u ON c.citizen_id=u.id
                LEFT JOIN users o ON c.officer_id=o.id
                WHERE c.officer_id=? ORDER BY c.id DESC""",(user_id,)).fetchall()
        else:
            rows = con.execute("""SELECT c.*,u.name citizen_name,o.name officer_name
                FROM complaints c JOIN users u ON c.citizen_id=u.id
                LEFT JOIN users o ON c.officer_id=o.id ORDER BY c.id DESC""").fetchall()
        con.close()
        return [dict(r) for r in rows]

    def updates(self, complaint_id, viewer_id, viewer_role):
        con = connect()
        # Verify ownership / assignment before returning a complaint timeline.
        if viewer_role == "Citizen":
            allowed = con.execute("SELECT 1 FROM complaints WHERE id=? AND citizen_id=?",
                                  (complaint_id,viewer_id)).fetchone()
        elif viewer_role == "Officer":
            allowed = con.execute("SELECT 1 FROM complaints WHERE id=? AND officer_id=?",
                                  (complaint_id,viewer_id)).fetchone()
        else:
            allowed = True
        if not allowed:
            con.close()
            return []
        rows = con.execute("""SELECT p.*,u.name author FROM progress_updates p
            JOIN users u ON p.user_id=u.id WHERE complaint_id=? ORDER BY p.id DESC""",
            (complaint_id,)).fetchall()
        con.close()
        return [dict(r) for r in rows]

    def officers(self):
        con = connect()
        rows = con.execute("SELECT id,name,department FROM users WHERE role='Officer' ORDER BY department,name").fetchall()
        con.close()
        return [dict(r) for r in rows]

    def citizens(self):
        con = connect()
        rows = con.execute("SELECT id,name,email FROM users WHERE role='Citizen' ORDER BY name").fetchall()
        con.close()
        return [dict(r) for r in rows]


class NotificationService:
    def list_for_user(self, user_id, limit=100):
        con=connect()
        rows=con.execute("""SELECT n.*,c.title AS complaint_title FROM notifications n
            LEFT JOIN complaints c ON c.id=n.complaint_id
            WHERE n.user_id=? ORDER BY n.id DESC LIMIT ?""",(user_id,limit)).fetchall()
        con.close()
        return [dict(r) for r in rows]

    def unread_count(self, user_id):
        con=connect()
        count=con.execute("SELECT COUNT(*) FROM notifications WHERE user_id=? AND is_read=0",(user_id,)).fetchone()[0]
        con.close()
        return count

    def mark_read(self, notification_id, user_id):
        con=connect()
        con.execute("UPDATE notifications SET is_read=1 WHERE id=? AND user_id=?",(notification_id,user_id))
        con.close()

    def mark_all_read(self, user_id):
        con=connect()
        con.execute("UPDATE notifications SET is_read=1 WHERE user_id=?",(user_id,))
        con.close()

class AdminService:
    def officer_performance(self):
        con=connect()
        rows=con.execute("""SELECT u.id,u.name,u.department,COUNT(c.id) AS assigned,
            SUM(CASE WHEN c.status='Resolved' THEN 1 ELSE 0 END) AS resolved,
            SUM(CASE WHEN c.status!='Resolved' AND date(c.due_date)<date('now') THEN 1 ELSE 0 END) AS overdue,
            ROUND(AVG(CASE WHEN c.rating IS NOT NULL THEN c.rating END),1) AS avg_rating
            FROM users u LEFT JOIN complaints c ON c.officer_id=u.id
            WHERE u.role='Officer' GROUP BY u.id ORDER BY assigned DESC,u.name""").fetchall()
        con.close()
        return [dict(r) for r in rows]

    def audit_logs(self, limit=100):
        con=connect()
        rows=con.execute("""SELECT a.*,u.name FROM audit_logs a LEFT JOIN users u ON u.id=a.user_id
            ORDER BY a.id DESC LIMIT ?""",(limit,)).fetchall()
        con.close()
        return [dict(r) for r in rows]


class UserAdminService:
    def create_officer(self, name, email, password, department):
        from werkzeug.security import generate_password_hash
        name=name.strip()
        email=email.strip().lower()
        department=department.strip()
        if not name or not email or not password or not department:
            raise ValueError("Complete all officer fields.")
        if len(password) < 8:
            raise ValueError("Temporary password must be at least 8 characters.")
        con=connect()
        try:
            cur=con.execute("""INSERT INTO users(name,email,password_hash,role,department,is_active)
                VALUES(?,?,?,'Officer',?,1)""",
                (name,email,generate_password_hash(password),department))
            con.commit()
            return cur.lastrowid
        except Exception:
            con.rollback()
            raise ValueError("That email address is already registered.")
        finally:
            con.close()

    def list_users(self):
        con=connect()
        rows=con.execute("""SELECT id,name,email,role,department,is_active,created_at
            FROM users ORDER BY role,name""").fetchall()
        con.close()
        return [dict(r) for r in rows]

    def set_active(self, user_id, active, actor_id):
        con=connect()
        user=con.execute("SELECT role,name FROM users WHERE id=?",(user_id,)).fetchone()
        if not user or user["role"]=="Admin":
            con.close()
            raise ValueError("Administrator accounts cannot be changed here.")
        con.execute("UPDATE users SET is_active=? WHERE id=?",(1 if active else 0,user_id))
        con.execute("INSERT INTO audit_logs(user_id,action,details) VALUES(?,?,?)",
                    (actor_id,"User activated" if active else "User deactivated",
                     f"{user['name']} (user ID {user_id})"))
        con.commit()
        con.close()
