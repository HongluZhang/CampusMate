import re
from datetime import date
from sqlite3 import IntegrityError
from flask import Blueprint, jsonify, render_template, request
from .db import get_db
from .matching import match_users
from .activity_recommendation import recommend_events

TIME_RE = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")
main_bp = Blueprint("main", __name__)
api_bp = Blueprint("api", __name__)

def error(message, status=400): return jsonify(error=message), status
def clean_text(value, max_length):
    value = str(value or "").strip()
    if not value or len(value) > max_length: raise ValueError()
    return value
def valid_time_range(start, end): return bool(TIME_RE.fullmatch(str(start)) and TIME_RE.fullmatch(str(end)) and start < end)
def user_exists(db, user_id): return db.execute("SELECT 1 FROM users WHERE id=?", (user_id,)).fetchone() is not None

@main_bp.get("/")
def home(): return render_template("index.html")

@main_bp.get("/health")
def health(): return {"status": "ok", "app": "CampusMate"}

@api_bp.get("/dashboard")
def dashboard():
    db = get_db()
    counts = db.execute("SELECT (SELECT COUNT(*) FROM users),(SELECT COUNT(*) FROM courses),(SELECT COUNT(*) FROM events),(SELECT COUNT(*) FROM registrations)").fetchone()
    return jsonify(users=counts[0], courses=counts[1], events=counts[2], registrations=counts[3])

@api_bp.get("/courses")
def courses():
    user_id = request.args.get("user_id", 1, type=int)
    if user_id is None or user_id < 1: return error("user_id 必须为正整数")
    rows = get_db().execute("SELECT * FROM courses WHERE user_id=? ORDER BY weekday,start_time", (user_id,))
    return jsonify([dict(row) for row in rows])

@api_bp.post("/courses")
def add_course():
    data = request.get_json(silent=True) or {}
    try:
        user_id, weekday = int(data["user_id"]), int(data["weekday"])
        name = clean_text(data["course_name"], 100)
        start, end = str(data["start_time"]), str(data["end_time"])
        location = str(data.get("location", "")).strip()[:100]
    except (KeyError, TypeError, ValueError): return error("缺少必填字段或字段格式不正确")
    if weekday not in range(1, 8): return error("星期必须为 1 到 7")
    if not valid_time_range(start, end): return error("时间须为 HH:MM，且结束时间必须晚于开始时间")
    db = get_db()
    if not user_exists(db, user_id): return error("用户不存在", 404)
    conflict = db.execute("SELECT 1 FROM courses WHERE user_id=? AND weekday=? AND start_time < ? AND end_time > ?", (user_id, weekday, end, start)).fetchone()
    if conflict: return error("该课程与已有课程时间冲突", 409)
    cursor = db.execute("INSERT INTO courses(user_id,course_name,weekday,start_time,end_time,location) VALUES(?,?,?,?,?,?)", (user_id, name, weekday, start, end, location))
    db.commit(); return jsonify(id=cursor.lastrowid, message="课程添加成功"), 201

@api_bp.delete("/courses/<int:course_id>")
def delete_course(course_id):
    db = get_db(); cursor = db.execute("DELETE FROM courses WHERE id=?", (course_id,)); db.commit()
    return (jsonify(message="课程已删除"), 200) if cursor.rowcount else error("课程不存在", 404)

@api_bp.get("/matches")
def matches():
    user_id = request.args.get("user_id", 1, type=int); threshold = request.args.get("min_overlap", 60, type=int)
    if user_id is None or user_id < 1: return error("user_id 必须为正整数")
    if threshold is None or threshold < 0 or threshold > 7 * 14 * 60: return error("min_overlap 必须在 0 到 5880 之间")
    if not user_exists(get_db(), user_id): return error("用户不存在", 404)
    return jsonify(match_users(user_id, threshold))

@api_bp.get("/events")
def events():
    user_id = request.args.get("user_id", 1, type=int)
    if user_id is None or user_id < 1: return error("user_id 必须为正整数")
    rows = get_db().execute("SELECT e.*,u.name creator_name,(SELECT COUNT(*) FROM registrations r WHERE r.event_id=e.id AND r.status IN ('registered','attended')) joined,(SELECT COUNT(*) FROM registrations r WHERE r.event_id=e.id AND r.user_id=? AND r.status IN ('registered','attended')) joined_by_me FROM events e JOIN users u ON u.id=e.creator_id ORDER BY event_date,start_time", (user_id,))
    return jsonify([dict(row) for row in rows])

@api_bp.get("/events/recommended")
def recommended_events():
    user_id = request.args.get("user_id", 1, type=int)
    include_conflicts = request.args.get("include_conflicts", "0").lower() in {"1", "true", "yes"}
    if user_id is None or user_id < 1: return error("user_id 必须为正整数")
    if not user_exists(get_db(), user_id): return error("用户不存在", 404)
    return jsonify(recommend_events(user_id, include_conflicts))

@api_bp.post("/events")
def add_event():
    data = request.get_json(silent=True) or {}
    try:
        creator_id = int(data["creator_id"]); title = clean_text(data["title"], 100); category = clean_text(data["category"], 30)
        event_date = date.fromisoformat(str(data["event_date"])).isoformat(); start, end = str(data["start_time"]), str(data["end_time"])
        capacity = int(data.get("capacity", 20)); location = clean_text(data["location"], 100); description = str(data.get("description", "")).strip()[:1000]
    except (KeyError, TypeError, ValueError): return error("缺少必填字段或字段格式不正确")
    if not valid_time_range(start, end): return error("时间须为 HH:MM，且结束时间必须晚于开始时间")
    if not 1 <= capacity <= 1000: return error("人数上限必须在 1 到 1000 之间")
    db = get_db()
    if not user_exists(db, creator_id): return error("创建者不存在", 404)
    cursor = db.execute("INSERT INTO events(creator_id,title,category,event_date,start_time,end_time,location,description,capacity) VALUES(?,?,?,?,?,?,?,?,?)", (creator_id, title, category, event_date, start, end, location, description, capacity))
    db.commit(); return jsonify(id=cursor.lastrowid, message="活动发布成功"), 201

@api_bp.post("/events/<int:event_id>/join")
def join(event_id):
    data = request.get_json(silent=True) or {}
    try: user_id = int(data.get("user_id", 1))
    except (TypeError, ValueError): return error("user_id 格式不正确")
    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")
        event = db.execute("SELECT capacity FROM events WHERE id=?", (event_id,)).fetchone()
        if not event: db.rollback(); return error("活动不存在", 404)
        if not user_exists(db, user_id): db.rollback(); return error("用户不存在", 404)
        existing = db.execute("SELECT status FROM registrations WHERE event_id=? AND user_id=?", (event_id, user_id)).fetchone()
        if existing and existing["status"] in {"registered", "attended"}: db.rollback(); return error("你已经报名该活动", 409)
        count = db.execute("SELECT COUNT(*) FROM registrations WHERE event_id=? AND status IN ('registered','attended')", (event_id,)).fetchone()[0]
        if count >= event["capacity"]: db.rollback(); return error("活动名额已满", 409)
        if existing:
            db.execute("UPDATE registrations SET status='registered',registered_at=CURRENT_TIMESTAMP,cancelled_at=NULL,attended_at=NULL WHERE event_id=? AND user_id=?", (event_id, user_id))
        else:
            db.execute("INSERT INTO registrations(event_id,user_id,status,registered_at) VALUES(?,?,'registered',CURRENT_TIMESTAMP)", (event_id, user_id))
        db.commit(); return jsonify(message="报名成功", status="registered")
    except IntegrityError: db.rollback(); return error("你已经报名该活动", 409)

@api_bp.delete("/events/<int:event_id>/join")
def cancel(event_id):
    data = request.get_json(silent=True) or {}
    try: user_id = int(data.get("user_id", 1))
    except (TypeError, ValueError): return error("user_id 格式不正确")
    db = get_db(); cursor = db.execute("UPDATE registrations SET status='cancelled',cancelled_at=CURRENT_TIMESTAMP WHERE event_id=? AND user_id=? AND status='registered'", (event_id, user_id)); db.commit()
    return (jsonify(message="已取消报名", status="cancelled"), 200) if cursor.rowcount else error("未找到有效报名记录", 404)

@api_bp.patch("/events/<int:event_id>/participants/<int:user_id>")
def update_participation(event_id, user_id):
    """Demo/admin endpoint used after an activity to record actual attendance."""
    data = request.get_json(silent=True) or {}
    status = str(data.get("status", "")).strip().lower()
    if status not in {"attended", "absent"}: return error("status 只能是 attended 或 absent")
    db = get_db()
    event = db.execute("SELECT creator_id FROM events WHERE id=?", (event_id,)).fetchone()
    if not event: return error("活动不存在", 404)
    cursor = db.execute("UPDATE registrations SET status=?,attended_at=CASE WHEN ?='attended' THEN CURRENT_TIMESTAMP ELSE NULL END WHERE event_id=? AND user_id=? AND status='registered'", (status, status, event_id, user_id))
    db.commit()
    return (jsonify(message="参与状态已更新", status=status), 200) if cursor.rowcount else error("未找到待确认的报名记录", 404)
