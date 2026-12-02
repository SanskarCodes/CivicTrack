from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, Response
from functools import wraps
from database import init_db
from services import UserService, ComplaintService, DashboardService, NotificationService, AdminService, UserAdminService
from models import Complaint
from datetime import date
import csv, io, os, secrets
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("CIVICTRACK_SECRET", "change-this-civictrack-demo-secret-before-deployment")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
app.config["UPLOAD_FOLDER"] = str((__import__("pathlib").Path(__file__).resolve().parent / "static" / "uploads"))
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
init_db()
users = UserService()
complaints = ComplaintService()
dash = DashboardService()
notifications = NotificationService()
admin_service = AdminService()
user_admin = UserAdminService()

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def roles_required(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("login"))
            if session.get("role") not in roles:
                flash("You are not authorized to access that page.", "error")
                return redirect(url_for("dashboard"))
            return fn(*args, **kwargs)
        return wrapper
    return decorator

@app.context_processor
def inject_user():
    uid=session.get("user_id")
    return {"current_user":session.get("name"),"current_role":session.get("role"),
            "unread_notifications":notifications.unread_count(uid) if uid else 0}

@app.route("/")
def index():
    return redirect(url_for("dashboard") if "user_id" in session else url_for("login"))

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        user = users.authenticate(request.form.get("email",""),request.form.get("password",""))
        if user:
            session.clear()
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            session["role"] = user["role"]
            session["department"] = user["department"]
            flash(f"Welcome back, {user['name'].split()[0]}.", "success")
            return redirect(url_for("dashboard"))
        flash("Email or password is incorrect.", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    complaints.process_sla_escalations()
    role = session["role"]
    rows = dash.complaints(role,session["user_id"])
    today = date.today()
    for r in rows:
        r["days_overdue"] = Complaint.days_overdue(r["due_date"],r["status"])
    # Search and filters stay scoped to the signed-in user's permitted records.
    q=request.args.get("q","").strip().lower()
    sf=request.args.get("status","").strip()
    pf=request.args.get("priority","").strip()
    if q:
        rows=[r for r in rows if q in " ".join(str(r.get(k,"")) for k in
              ("id","title","location","ward","department","citizen_name","officer_name")).lower()]
    if sf: rows=[r for r in rows if r["status"]==sf]
    if pf: rows=[r for r in rows if r["priority"]==pf]

    # Shared chart preparation keeps the UI templates simple and the data role-scoped.
    status_labels = ["Pending", "Assigned", "In Progress", "Resolved", "Reopened"]
    priority_labels = ["Critical", "High", "Medium", "Low"]
    departments = sorted(set(r["department"] for r in rows))
    categories = sorted(set(r["category"] for r in rows))
    from datetime import timedelta
    trend_days = [(today - timedelta(days=i)) for i in range(13, -1, -1)]
    trend_labels = [d.strftime("%d %b") for d in trend_days]
    trend_counts = [sum(str(r["created_at"])[:10] == d.isoformat() for r in rows) for d in trend_days]
    chart_data = {
        "status": status_labels,
        "status_counts": [sum(r["status"] == s for r in rows) for s in status_labels],
        "departments": departments,
        "department_counts": [sum(r["department"] == d for r in rows) for d in departments],
        "priorities": priority_labels,
        "priority_counts": [sum(r["priority"] == p for r in rows) for p in priority_labels],
        "categories": categories,
        "category_counts": [sum(r["category"] == c for r in rows) for c in categories],
        "trend_labels": trend_labels,
        "trend_counts": trend_counts,
    }
    if role == "Admin":
        return render_template("admin.html", complaints=rows, today=today.isoformat(),
                               officers=dash.officers(), chart_data=chart_data)
    if role == "Officer":
        return render_template("officer.html", complaints=rows, today=today.isoformat(),
                               chart_data=chart_data)
    return render_template("citizen.html", complaints=rows, today=today.isoformat(),
                           chart_data=chart_data)

@app.route("/complaint/new", methods=["GET","POST"])
@roles_required("Citizen","Admin")
def new_complaint():
    if request.method == "POST":
        fields = [request.form.get(k,"").strip() for k in
                  ["title","category","description","location","ward","priority"]]
        if not all(fields[:4]):
            flash("Please complete the title, description, category and location.", "error")
        else:
            citizen_id = session["user_id"]
            lat_raw=request.form.get("latitude","").strip()
            lon_raw=request.form.get("longitude","").strip()
            latitude=longitude=None
            try:
                if lat_raw or lon_raw:
                    latitude=float(lat_raw); longitude=float(lon_raw)
                    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
                        raise ValueError()
            except ValueError:
                flash("Enter valid latitude and longitude coordinates.", "error")
                return render_template("new_complaint.html")
            evidence=request.files.get("evidence")
            evidence_name=""
            if evidence and evidence.filename:
                safe=secure_filename(evidence.filename)
                ext=safe.rsplit(".",1)[-1].lower() if "." in safe else ""
                if ext not in ALLOWED_IMAGE_EXTENSIONS:
                    flash("Evidence must be PNG, JPG or WEBP.", "error")
                    return render_template("new_complaint.html")
                evidence_name=f"{secrets.token_hex(12)}.{ext}"
                evidence.save(os.path.join(app.config["UPLOAD_FOLDER"],evidence_name))
            cid = complaints.create(citizen_id,*fields,latitude=latitude,longitude=longitude,
                                    evidence_filename=evidence_name)
            flash(f"Complaint CT-{cid:04d} has been registered.", "success")
            return redirect(url_for("dashboard"))
    return render_template("new_complaint.html")

@app.route("/complaint/<int:complaint_id>")
@login_required
def complaint_detail(complaint_id):
    rows = dash.complaints(session["role"],session["user_id"])
    complaint = next((r for r in rows if r["id"] == complaint_id),None)
    if not complaint:
        flash("Complaint not found or you do not have permission to view it.", "error")
        return redirect(url_for("dashboard"))
    timeline = dash.updates(complaint_id,session["user_id"],session["role"])
    complaint["days_overdue"] = Complaint.days_overdue(complaint["due_date"],complaint["status"])
    return render_template("detail.html",complaint=complaint,timeline=timeline)

@app.route("/complaint/<int:complaint_id>/assign",methods=["POST"])
@roles_required("Admin")
def assign(complaint_id):
    try:
        complaints.assign(complaint_id,int(request.form["officer_id"]),session["user_id"])
        flash("Complaint assigned successfully.", "success")
    except Exception as exc:
        flash(str(exc),"error")
    return redirect(url_for("dashboard"))

@app.route("/complaint/<int:complaint_id>/update",methods=["POST"])
@roles_required("Officer","Admin")
def update(complaint_id):
    rows = dash.complaints(session["role"],session["user_id"])
    if not any(r["id"] == complaint_id for r in rows) and session["role"] != "Admin":
        flash("You cannot update a complaint that is not assigned to you.","error")
        return redirect(url_for("dashboard"))
    status = request.form.get("status","")
    message = request.form.get("message","").strip()
    delay_reason = request.form.get("delay_reason","").strip()
    if delay_reason:
        message += f" | Delay / blocker: {delay_reason}"
    if not message:
        flash("Please add a progress note.","error")
    else:
        try:
            complaints.update(complaint_id,session["user_id"],status,message)
            flash("Progress update saved.","success")
        except Exception as exc:
            flash(str(exc),"error")
    return redirect(url_for("complaint_detail",complaint_id=complaint_id))

@app.route("/complaint/<int:complaint_id>/reopen",methods=["POST"])
@roles_required("Citizen")
def reopen(complaint_id):
    reason = request.form.get("reason","").strip()
    if reason:
        complaints.reopen(complaint_id,session["user_id"],reason)
        flash("Your reopening request has been submitted.","success")
    else:
        flash("Please provide a reason.","error")
    return redirect(url_for("complaint_detail",complaint_id=complaint_id))

@app.route("/complaint/<int:complaint_id>/feedback",methods=["POST"])
@roles_required("Citizen")
def feedback(complaint_id):
    rating = max(1,min(5,int(request.form.get("rating",5))))
    message = request.form.get("feedback","").strip()
    complaints.feedback(complaint_id,session["user_id"],rating,message)
    flash("Thank you for your feedback.","success")
    return redirect(url_for("complaint_detail",complaint_id=complaint_id))



@app.route("/notifications")
@login_required
def notification_center():
    return render_template("notifications.html",notifications=notifications.list_for_user(session["user_id"]))

@app.route("/notifications/read/<int:notification_id>",methods=["POST"])
@login_required
def notification_read(notification_id):
    notifications.mark_read(notification_id,session["user_id"])
    return redirect(request.form.get("next") or url_for("notification_center"))

@app.route("/notifications/read-all",methods=["POST"])
@login_required
def notification_read_all():
    notifications.mark_all_read(session["user_id"])
    flash("All notifications marked as read.","success")
    return redirect(url_for("notification_center"))

@app.route("/export/complaints.csv")
@roles_required("Admin")
def export_complaints():
    rows=dash.complaints("Admin")
    output=io.StringIO()
    writer=csv.writer(output)
    writer.writerow(["Reference","Title","Category","Description","Location","Ward","Priority","Status",
                     "Citizen","Officer","Department","Created","Due date","Rating"])
    for r in rows:
        writer.writerow([f"CT-{r['id']:04d}",r["title"],r["category"],r["description"],r["location"],
                         r["ward"],r["priority"],r["status"],r["citizen_name"],r["officer_name"] or "",
                         r["department"],r["created_at"],r["due_date"],r["rating"] or ""])
    return Response(output.getvalue(),mimetype="text/csv",
                    headers={"Content-Disposition":"attachment; filename=civictrack_complaints.csv"})

@app.route("/admin/operations")
@roles_required("Admin")
def admin_operations():
    return render_template("operations.html",officers=admin_service.officer_performance(),
                           audit_logs=admin_service.audit_logs(),complaints=dash.complaints("Admin"))



@app.route("/admin/users",methods=["GET","POST"])
@roles_required("Admin")
def admin_users():
    if request.method=="POST":
        action=request.form.get("action")
        try:
            if action=="create":
                user_admin.create_officer(request.form.get("name",""),request.form.get("email",""),
                    request.form.get("password",""),request.form.get("department",""))
                flash("Officer account created. Share the temporary password securely.","success")
            elif action=="toggle":
                user_id=int(request.form.get("user_id"))
                active=request.form.get("active")=="1"
                user_admin.set_active(user_id,active,session["user_id"])
                flash("User account updated.","success")
        except Exception as exc:
            flash(str(exc),"error")
        return redirect(url_for("admin_users"))
    return render_template("users.html",users=user_admin.list_users())

@app.route("/admin/map")
@roles_required("Admin")
def complaint_map():
    rows=dash.complaints("Admin")
    mapped=[r for r in rows if r.get("latitude") is not None and r.get("longitude") is not None]
    return render_template("map.html",complaints=mapped,total=len(rows))

@app.route("/complaint/<int:complaint_id>/report.pdf")
@login_required
def complaint_pdf(complaint_id):
    rows=dash.complaints(session["role"],session["user_id"])
    item=next((r for r in rows if r["id"]==complaint_id),None)
    if not item:
        flash("Complaint not found or access denied.","error")
        return redirect(url_for("dashboard"))
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
        from reportlab.lib import colors
        from reportlab.lib.units import mm
    except ImportError:
        flash("PDF export requires reportlab. Run pip install reportlab.","error")
        return redirect(url_for("complaint_detail",complaint_id=complaint_id))
    buffer=io.BytesIO()
    pdf=canvas.Canvas(buffer,pagesize=A4)
    width,height=A4
    pdf.setFillColor(colors.HexColor("#244637")); pdf.rect(0,height-43*mm,width,43*mm,fill=1,stroke=0)
    pdf.setFillColor(colors.white); pdf.setFont("Helvetica-Bold",20); pdf.drawString(20*mm,height-22*mm,"CivicTrack")
    pdf.setFont("Helvetica",9); pdf.drawString(20*mm,height-30*mm,"MUNICIPAL SERVICE REQUEST · COMPLAINT REPORT")
    y=height-62*mm
    pdf.setFillColor(colors.HexColor("#263c32")); pdf.setFont("Helvetica-Bold",15)
    pdf.drawString(20*mm,y,f"CT-{item['id']:04d}  {item['title'][:55]}"); y-=12*mm
    values=[("Status",item["status"]),("Priority",item["priority"]),("Category",item["category"]),
            ("Department",item["department"]),("Location",item["location"]),("Ward",item["ward"]),
            ("Citizen",item.get("citizen_name","")),("Assigned officer",item.get("officer_name") or "Not assigned"),
            ("Submitted",item["created_at"]),("Due date",item["due_date"])]
    for label,value in values:
        pdf.setFont("Helvetica-Bold",9); pdf.drawString(20*mm,y,label.upper())
        pdf.setFont("Helvetica",10); pdf.drawString(65*mm,y,str(value)[:90]); y-=8*mm
    y-=4*mm; pdf.setFont("Helvetica-Bold",11); pdf.drawString(20*mm,y,"Issue description"); y-=7*mm
    pdf.setFont("Helvetica",9)
    for line in str(item["description"]).splitlines():
        pdf.drawString(20*mm,y,line[:110]); y-=5*mm
        if y<25*mm: pdf.showPage(); y=height-25*mm
    pdf.setFont("Helvetica-Oblique",8); pdf.setFillColor(colors.grey)
    pdf.drawString(20*mm,14*mm,"Generated by CivicTrack · Keep this reference for follow-up.")
    pdf.save(); buffer.seek(0)
    return Response(buffer.getvalue(),mimetype="application/pdf",
        headers={"Content-Disposition":f"attachment; filename=CT-{item['id']:04d}-report.pdf"})

@app.route("/api/admin/summary")
@roles_required("Admin")
def admin_summary():
    rows = dash.complaints("Admin")
    return jsonify({
        "labels":["Pending","Assigned","In Progress","Resolved","Reopened"],
        "status":[sum(r["status"]==s for r in rows) for s in
                  ["Pending","Assigned","In Progress","Resolved","Reopened"]],
        "departments":sorted(set(r["department"] for r in rows)),
        "department_counts":[sum(r["department"]==d for r in rows) for d in
                             sorted(set(r["department"] for r in rows))]
    })

if __name__ == "__main__":
    app.run(debug=True,port=5000)
