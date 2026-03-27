# routes.py (รวมเต็ม)
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_login import LoginManager, login_user, login_required, logout_user, current_user # type: ignore
from sqlalchemy import text
from resturant import app, db, bcrypt
from resturant.models import Room, Promotion, Reservation, User
import os
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta
import json

# ----------------- Upload Config -----------------
UPLOAD_FOLDER = os.path.join('resturant', 'static', 'uploads')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ----------------- JSON Reservation Status -----------------
STATUS_FILE = os.path.join(app.root_path, "reservation_status.json")

def load_status():
    """Load reservation_status.json. Always return a dict."""
    try:
        if os.path.exists(STATUS_FILE):
            with open(STATUS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
                return {}
        return {}
    except Exception:
        return {}

def save_status(data):
    """Save JSON file safely."""
    try:
        with open(STATUS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print("Error saving status file:", e)

@app.context_processor
def inject_reservation_status():
    return dict(reservation_status=load_status())

@app.context_processor
def inject_time_utils():
    return dict(now=lambda: datetime.now(), timedelta=timedelta)

# ----------------- Login Manager -----------------
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ----------------- Helpers -----------------
def parse_reservation_datetime(reserv: Reservation):
    dr = getattr(reserv, "date_reserv", None)
    tr = getattr(reserv, "time_reserv", None)
    if not dr or not tr:
        return None
    ds = str(dr).strip()
    ts = str(tr).strip()
    combined = f"{ds} {ts}"
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M:%S.%f"):
        try:
            return datetime.strptime(combined, fmt)
        except Exception:
            continue
    try:
        hhmm = ts.split(":")
        hhmm2 = f"{hhmm[0]}:{hhmm[1]}"
        combined2 = f"{ds} {hhmm2}"
        return datetime.strptime(combined2, "%Y-%m-%d %H:%M")
    except Exception:
        return None

def process_status_transitions_for_reservations(reservations):
    data = load_status()
    now = datetime.now()
    reserv_map = {str(r.id): r for r in reservations}
    changed = False

    for rid, entry in list(data.items()):
        if isinstance(entry, str):
            entry = {"status": entry}
        if not isinstance(entry, dict):
            continue

        status = entry.get("status", "Pending")

        # ✅ Confirmed -> Completed หลังเวลาจองไปแล้ว 3 ชั่วโมง
        if status == "Confirmed":
            r_obj = reserv_map.get(rid)
            if r_obj:
                dt = parse_reservation_datetime(r_obj)
                if dt and now >= dt + timedelta(hours=3):
                    entry["status"] = "Completed"
                    entry["status_updated_at"] = now.isoformat()
                    entry["archived_at"] = now.isoformat()
                    data[rid] = entry
                    changed = True

        # ✅ Cancelling / CancelPending -> Cancelled ทันที 
        elif status in ("Cancelling", "CancelPending"):
            entry["status"] = "Cancelled"
            entry["status_updated_at"] = now.isoformat()
            entry["archived_at"] = now.isoformat()
            data[rid] = entry
            changed = True

    if changed:
        save_status(data)

# ----------------- Routes -----------------
@app.route("/")
def home():
    rooms = Room.query.all()
    promotions = Promotion.query.filter_by(active=True).all()
    return render_template("home.html", rooms=rooms, promotions=promotions)

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        user = User.query.filter_by(username=username).first()
        if user:
            try:
                valid = bcrypt.check_password_hash(user.password, password)
            except ValueError:
                hashed = bcrypt.generate_password_hash(user.password).decode("utf-8")
                user.password = hashed
                db.session.commit()
                valid = bcrypt.check_password_hash(user.password, password)
            if valid:
                login_user(user)
                flash("เข้าสู่ระบบสำเร็จ", "success")
                if user.role_id == 1:
                    return redirect(url_for("admin_dashboard"))
                elif user.role_id == 2:
                    return redirect(url_for("customer_dashboard"))
        flash("ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง", "danger")
        return redirect(url_for("login"))
    return render_template("login.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        fullname = request.form.get("fullname")
        mobile = request.form.get("mobile")

        if User.query.filter_by(username=username).first():
            flash("ชื่อผู้ใช้ซ้ำ", "danger")
            return redirect(url_for("register"))
        if not password:
            flash("กรุณากรอกรหัสผ่าน", "danger")
            return redirect(url_for("register"))

        hashed_password = bcrypt.generate_password_hash(password).decode("utf-8")

        user = User(
            username=username,
            password=hashed_password,
            fullname=fullname,
            mobile=mobile,
            role_id=2
        )
        db.session.add(user)
        db.session.commit()

        flash("สมัครสมาชิกสำเร็จ", "success")
        return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/logout")
@login_required
def user_logout():
    logout_user()
    flash("ออกจากระบบเรียบร้อย", "success")
    return redirect(url_for("home"))

@app.route("/admin/logout", endpoint="admin_logout")
@login_required
def admin_logout():
    logout_user()
    flash("ออกจากระบบเรียบร้อย", "success")
    return redirect(url_for("home"))

# alias compatibility: some templates may call book_room
@app.route("/book_room", methods=["POST"])
@login_required
def book_room():
    return reserve_room()

def is_archived_for_user(reserv_id_str, viewer_role, viewer_user_id=None):
    data = load_status()
    entry = data.get(str(reserv_id_str), {})
    if not isinstance(entry, dict):
        return False
    if viewer_role == 2:
        return entry.get("archived_by_user", False)
    elif viewer_role == 1:
        return entry.get("archived_by_admin", False)
    return False

@app.route("/admin/dashboard")
@login_required
def admin_dashboard():
    if current_user.role_id != 1:
        return redirect(url_for("home"))
    rooms = Room.query.all()
    promotions = Promotion.query.all()
    reservations = Reservation.query.all()

    process_status_transitions_for_reservations(reservations)
    status_data = load_status()

    for reserv in reservations:
        data = status_data.get(str(reserv.id), {})
        if isinstance(data, str):
            data = {"status": data}
        reserv.status = data.get("status", "Pending")
        reserv.adults = data.get("adults", reserv.people)
        reserv.children = data.get("children", 0)
        reserv.archived_by_admin = data.get("archived_by_admin", False)
        reserv.archived_by_user = data.get("archived_by_user", False)

    promo_room_ids = {}
    for promo in promotions:
        result = db.session.execute(
            text("SELECT room_id FROM promotion_room WHERE promotion_id = :pid"),
            {"pid": promo.id}
        )
        promo_room_ids[promo.id] = [row[0] for row in result]

    visible_reservations = [r for r in reservations if not getattr(r, "archived_by_admin", False)]

    return render_template("admin/dashboard.html", rooms=rooms, promotions=promotions,
                           reservations=visible_reservations, promo_room_ids=promo_room_ids,
                           current_user=current_user)

@app.route("/admin/room_management", methods=["GET", "POST"])
@login_required
def room_management():
    if current_user.role_id != 1:
        return redirect(url_for("home"))
    rooms = Room.query.all()
    return render_template('admin/room_management.html', rooms=rooms)

@app.route("/admin/promotion_management", methods=["GET", "POST"])
@login_required
def promotion_management():
    if current_user.role_id != 1:
        return redirect(url_for("home"))
    promotions = Promotion.query.all()
    rooms = Room.query.all()
    promo_room_ids = {}
    for promo in promotions:
        result = db.session.execute(
            text("SELECT room_id FROM promotion_room WHERE promotion_id = :pid"),
            {"pid": promo.id}
        )
        promo_room_ids[promo.id] = [row[0] for row in result]
    return render_template('admin/promotion_management.html',
                           promotions=promotions, rooms=rooms, promo_room_ids=promo_room_ids)

@app.route("/admin/reservation_management", methods=["GET"])
@login_required
def reservation_management():
    if current_user.role_id != 1:
        return redirect(url_for("home"))
    
    # ดึงข้อมูลการจองทั้งหมด
    reservations = Reservation.query.all()
    
    # อัปเดตสถานะอัตโนมัติ เช่น Completed, Cancelled
    process_status_transitions_for_reservations(reservations)
    status_data = load_status()

    # รวมข้อมูลจาก JSON เข้ากับแต่ละ Reservation
    for reserv in reservations:
        data = status_data.get(str(reserv.id), {})
        if isinstance(data, str):
            data = {"status": data}
        reserv.status = data.get("status", "Pending")
        reserv.adults = data.get("adults", reserv.people)
        reserv.children = data.get("children", 0)
        reserv.archived_by_admin = data.get("archived_by_admin", False)
        reserv.archived_by_user = data.get("archived_by_user", False)
    
    # กรองเฉพาะที่ยัง Active (Pending หรือ Confirmed)
    visible_reservations = [r for r in reservations if r.status in ("Pending", "Confirmed") and not getattr(r, "archived_by_admin", False)]

    return render_template('admin/reservation_management.html', reservations=visible_reservations)

@app.route("/admin/history_management", methods=["GET"])
@login_required
def history_management():
    if current_user.role_id != 1:
        return redirect(url_for("home"))
    
    reservations = Reservation.query.all()
    process_status_transitions_for_reservations(reservations)
    status_data = load_status()

    for reserv in reservations:
        data = status_data.get(str(reserv.id), {})
        if isinstance(data, str):
            data = {"status": data}
        reserv.status = data.get("status", "Pending")
        reserv.adults = data.get("adults", reserv.people)
        reserv.children = data.get("children", 0)
        reserv.archived_by_admin = data.get("archived_by_admin", False)
        reserv.archived_by_user = data.get("archived_by_user", False)
    
    # กรองเฉพาะ Completed / Cancelled (ที่ไม่ถูกลบฝั่งแอดมิน)
    history_reservations = [r for r in reservations if r.status in ("Completed", "Cancelled") and not getattr(r, "archived_by_admin", False)]

    return render_template('admin/history_management.html', reservations=history_reservations)

@app.route("/customer/dashboard")
@login_required
def customer_dashboard():
    if current_user.role_id != 2:
        return redirect(url_for("home"))

    rooms = Room.query.all()
    promotions = Promotion.query.filter_by(active=True).all()

    reservations = Reservation.query.filter_by(user_id=current_user.id).order_by(Reservation.id.desc()).all()
    all_reservations = Reservation.query.all()

    process_status_transitions_for_reservations(all_reservations)
    status_data = load_status()

    for reserv in reservations:
        data = status_data.get(str(reserv.id), {})
        if isinstance(data, str):
            data = {"status": data}
        reserv.status = data.get("status", "Pending")
        reserv.adults = data.get("adults", reserv.people)
        reserv.children = data.get("children", 0)
        reserv.archived_by_user = data.get("archived_by_user", False)
        reserv.archived_by_admin = data.get("archived_by_admin", False)

    confirmed_reservations = []
    for reserv in all_reservations:
        data = status_data.get(str(reserv.id), {})
        if isinstance(data, str):
            data = {"status": data}
        status = data.get("status", "Pending")
        reserv.status = status
        reserv.adults = data.get("adults", reserv.people)
        reserv.children = data.get("children", 0)
        if status == "Confirmed":
            confirmed_reservations.append(reserv)

    active_reservations = [r for r in reservations if r.status in ("Pending", "Confirmed") and not r.archived_by_user]
    history_reservations = [r for r in reservations if r.status in ("Completed", "Cancelled") and not r.archived_by_user]

    return render_template(
        "customer/dashboard.html",
        rooms=rooms,
        promotions=promotions,
        active_reservations=active_reservations,
        history_reservations=history_reservations,
        confirmed_reservations=confirmed_reservations,
        all_reservations=all_reservations,
        current_user=current_user,
        datetime=datetime
    )

@app.route("/reserve", methods=["POST"])
@login_required
def reserve_room():
    if current_user.role_id != 2:
        return redirect(url_for("home"))
    room_id = request.form.get("room_id")
    date = request.form.get("date")
    time = request.form.get("time")
    try:
        adults = int(request.form.get("adults", 0))
    except ValueError:
        adults = 0
    try:
        children = int(request.form.get("children", 0))
    except ValueError:
        children = 0
    people = adults + children
    note = request.form.get("note", "")

    reserv = Reservation(
        date_reserv=date,
        time_reserv=time,
        people=people,
        note=note,
        user_id=current_user.id,
        room_id=room_id
    )
    db.session.add(reserv)
    db.session.commit()

    status_data = load_status()
    status_data[str(reserv.id)] = {
        "status": "Pending",
        "adults": adults,
        "children": children,
        "created_at": datetime.now().isoformat(),
        "status_updated_at": datetime.now().isoformat(),
        "archived_by_user": False,
        "archived_by_admin": False
    }
    save_status(status_data)

    flash("จองสำเร็จ! กรุณารอการยืนยันจากแอดมิน", "success")
    return redirect(url_for("customer_dashboard"))

@app.route("/reservation/edit/<int:reserv_id>", methods=["POST"])
@login_required
def edit_reservation(reserv_id):
    reserv = Reservation.query.get_or_404(reserv_id)
    status_entry = load_status().get(str(reserv.id), {})
    status = status_entry.get("status", "Pending") if isinstance(status_entry, dict) else status_entry

    if reserv.user_id != current_user.id or status != "Pending":
        flash("ไม่สามารถแก้ไขการจองนี้ได้", "danger")
        return redirect(url_for("customer_dashboard"))

    reserv.date_reserv = request.form.get("date")
    reserv.time_reserv = request.form.get("time")
    adults = int(request.form.get("adults", 0))
    children = int(request.form.get("children", 0))
    reserv.people = adults + children
    reserv.note = request.form.get("note", "")
    db.session.commit()

    data = load_status()
    entry = data.get(str(reserv.id), {})
    if isinstance(entry, str):
        entry = {"status": "Pending"}
    entry["adults"] = adults
    entry["children"] = children
    entry["status_updated_at"] = datetime.now().isoformat()
    entry.setdefault("archived_by_user", False)
    entry.setdefault("archived_by_admin", False)
    data[str(reserv.id)] = entry
    save_status(data)

    flash("แก้ไขการจองเรียบร้อยแล้ว", "success")
    return redirect(url_for("customer_dashboard"))

@app.route("/admin/room/add", methods=["POST"])
@login_required
def add_room():
    if current_user.role_id != 1:
        return redirect(url_for("home"))
    name = request.form["name"]
    capacity = request.form["capacity"]
    price = request.form["price"]
    status = request.form.get("status")
    image_file = request.files.get("image")
    filename = None
    if image_file and allowed_file(image_file.filename):
        filename = secure_filename(image_file.filename)
        image_file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
    elif image_file and not allowed_file(image_file.filename):
        flash("ไฟล์รูปภาพไม่ถูกต้อง", "danger")
        return redirect(url_for("admin_dashboard"))
    room = Room(name=name, capacity=capacity, price=price,
                status=status, image=filename)
    db.session.add(room)
    db.session.commit()
    flash("เพิ่มห้องสำเร็จ", "success")
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/room/edit/<int:room_id>", methods=["POST"])
@login_required
def edit_room(room_id):
    room = Room.query.get_or_404(room_id)
    room.name = request.form["name"]
    room.capacity = request.form["capacity"]
    room.price = request.form["price"]
    room.status = request.form.get("status")
    image_file = request.files.get("image")
    if image_file and allowed_file(image_file.filename):
        filename = secure_filename(image_file.filename)
        image_file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        room.image = filename
    elif image_file and not allowed_file(image_file.filename):
        flash("ไฟล์รูปภาพไม่ถูกต้อง", "danger")
        return redirect(url_for("admin_dashboard"))
    db.session.commit()
    flash("แก้ไขห้องสำเร็จ", "success")
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/room/delete/<int:room_id>", methods=["POST"])
@login_required
def delete_room(room_id):
    room = Room.query.get_or_404(room_id)
    db.session.delete(room)
    db.session.commit()
    flash("ลบห้องสำเร็จ", "success")
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/promotion/add", methods=["POST"])
@login_required
def add_promotion():
    title = request.form["title"]
    description = request.form.get("description")
    discount = request.form["discount"]
    start_date_str = request.form.get("start_date")
    start_date = datetime.strptime(start_date_str, "%Y-%m-%d").date() if start_date_str else None
    days = int(request.form.get("days")) if request.form.get("days") and request.form.get("days").isdigit() else None
    active = "active" in request.form
    image_file = request.files.get("image")
    filename = None
    if image_file and allowed_file(image_file.filename):
        filename = secure_filename(image_file.filename)
        image_file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
    elif image_file and not allowed_file(image_file.filename):
        flash("ไฟล์รูปภาพไม่ถูกต้อง", "danger")
        return redirect(url_for("admin_dashboard"))
    promo = Promotion(title=title, description=description, discount=discount,
                      start_date=start_date, days=days, active=active, image=filename)
    db.session.add(promo)
    db.session.commit()
    room_ids = request.form.getlist("rooms")
    for rid in room_ids:
        db.session.execute(
            text("INSERT INTO promotion_room (promotion_id, room_id) VALUES (:pid, :rid)"),
            {"pid": promo.id, "rid": rid}
        )
    db.session.commit()
    flash("เพิ่มโปรโมชั่นสำเร็จ", "success")
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/promotion/edit/<int:promo_id>", methods=["POST"])
@login_required
def edit_promotion(promo_id):
    promo = Promotion.query.get_or_404(promo_id)
    promo.title = request.form["title"]
    promo.description = request.form.get("description")
    promo.discount = request.form["discount"]
    start_date_str = request.form.get("start_date")
    if start_date_str:
        promo.start_date = datetime.strptime(start_date_str, "%Y-%m-%d").date()
    days = request.form.get("days")
    promo.days = int(days) if days and days.isdigit() else None
    promo.active = "active" in request.form
    image_file = request.files.get("image")
    if image_file and allowed_file(image_file.filename):
        filename = secure_filename(image_file.filename)
        image_file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        promo.image = filename
    db.session.execute(text("DELETE FROM promotion_room WHERE promotion_id = :pid"),
                       {"pid": promo_id})
    room_ids = request.form.getlist("rooms")
    for rid in room_ids:
        db.session.execute(
            text("INSERT INTO promotion_room (promotion_id, room_id) VALUES (:pid, :rid)"),
            {"pid": promo.id, "rid": rid}
        )
    db.session.commit()
    flash("แก้ไขโปรโมชั่นสำเร็จ", "success")
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/promotion/delete/<int:promo_id>", methods=["POST"])
@login_required
def delete_promotion(promo_id):
    db.session.execute(text("DELETE FROM promotion_room WHERE promotion_id = :pid"),
                       {"pid": promo_id})
    db.session.commit()
    promo = Promotion.query.get_or_404(promo_id)
    db.session.delete(promo)
    db.session.commit()
    flash("ลบโปรโมชั่นสำเร็จ", "success")
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/reservation/confirm/<int:reserv_id>", methods=["POST"])
@login_required
def confirm_reservation(reserv_id):
    if current_user.role_id != 1:
        flash("คุณไม่มีสิทธิ์", "danger")
        return redirect(url_for("home"))

    data = load_status()
    entry = data.get(str(reserv_id), {})
    if isinstance(entry, str):
        entry = {"status": entry}
    now = datetime.now().isoformat()
    entry["status"] = "Confirmed"
    entry["status_updated_at"] = now
    entry.setdefault("archived_by_admin", False)
    entry.setdefault("archived_by_user", False)
    data[str(reserv_id)] = entry
    save_status(data)
    flash("ยืนยันการจองแล้ว", "success")
    return redirect(url_for("reservation_management"))

@app.route("/cancel_reservation/<int:reserv_id>", methods=["POST"])
@login_required
def cancel_reservation(reserv_id):
    reserv = Reservation.query.get_or_404(reserv_id)

    if current_user.role_id != 1 and reserv.user_id != current_user.id:
        flash("คุณไม่มีสิทธิ์ยกเลิกการจองนี้", "danger")
        return redirect(url_for("home"))

    data = load_status()
    entry = data.get(str(reserv_id), {})
    if isinstance(entry, str):
        entry = {"status": entry}

    now = datetime.now().isoformat()
    entry["status"] = "Cancelled"
    entry["status_updated_at"] = now
    entry["cancel_requested_at"] = now
    entry.setdefault("archived_by_admin", False)
    entry.setdefault("archived_by_user", False)
    data[str(reserv_id)] = entry
    save_status(data)

    flash("ทำการยกเลิกการจองแล้ว", "success")

    if current_user.role_id == 1:
        return redirect(url_for("reservation_management"))
    else:
        return redirect(url_for("customer_dashboard"))

@app.route("/delete_reservations", methods=["POST"])
@login_required
def delete_reservations():
    ids = request.form.getlist("reserv_ids")
    if not ids:
        flash("กรุณาเลือกการจองที่จะลบ", "warning")
        return redirect(url_for("customer_dashboard"))

    data = load_status()
    changed = False
    for rid in ids:
        reserv = Reservation.query.filter_by(id=rid, user_id=current_user.id).first()
        if reserv:
            entry = data.get(str(rid), {})
            if isinstance(entry, str):
                entry = {"status": entry}
            entry["archived_by_user"] = True
            entry.setdefault("archived_by_admin", False)
            entry.setdefault("status_updated_at", datetime.now().isoformat())
            data[str(rid)] = entry
            changed = True
    if changed:
        save_status(data)
    flash("ลบการจองที่เลือก เรียบร้อยแล้ว", "success")
    return redirect(url_for("customer_dashboard"))

@app.route("/admin/delete_reservations", methods=["POST"])
@login_required
def admin_delete_reservations():
    if current_user.role_id != 1:
        flash("คุณไม่มีสิทธิ์เข้าถึงหน้านี้", "danger")
        return redirect(url_for("home"))

    ids = request.form.getlist("reserv_ids")
    if not ids:
        flash("กรุณาเลือกรายการที่จะลบ", "warning")
        return redirect(url_for("admin_dashboard"))

    data = load_status()
    changed = False
    for rid in ids:
        entry = data.get(str(rid), {})
        if isinstance(entry, str):
            entry = {"status": entry}
        entry["archived_by_admin"] = True
        entry.setdefault("archived_by_user", False)
        entry.setdefault("status_updated_at", datetime.now().isoformat())
        data[str(rid)] = entry
        changed = True

    if changed:
        save_status(data)
    flash("ลบการจองจากฝั่งแอดมิน เรียบร้อยแล้ว", "success")
    return redirect(url_for("admin_dashboard"))
