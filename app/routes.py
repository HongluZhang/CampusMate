from flask import Blueprint,render_template,request,jsonify
from sqlite3 import IntegrityError
from .db import get_db
from .matching import match_users
main_bp=Blueprint("main",__name__)
@main_bp.get("/")
def home(): return render_template("index.html")
@main_bp.get("/health")
def health(): return {"status":"ok","app":"CampusMate"}
api_bp=Blueprint("api",__name__)
@api_bp.get("/dashboard")
def dashboard():
 d=get_db()
 return jsonify(users=d.execute("SELECT COUNT(*) FROM users").fetchone()[0],courses=d.execute("SELECT COUNT(*) FROM courses").fetchone()[0],events=d.execute("SELECT COUNT(*) FROM events").fetchone()[0],registrations=d.execute("SELECT COUNT(*) FROM registrations").fetchone()[0])
@api_bp.get("/courses")
def courses():
 uid=request.args.get("user_id",1,type=int)
 return jsonify([dict(x) for x in get_db().execute("SELECT * FROM courses WHERE user_id=? ORDER BY weekday,start_time",(uid,))])
@api_bp.post("/courses")
def add_course():
 d=request.get_json(silent=True) or {}
 if any(k not in d for k in ("user_id","course_name","weekday","start_time","end_time")): return jsonify(error="缺少必填字段"),400
 try:
  day=int(d["weekday"])
  if day not in range(1,8) or d["start_time"]>=d["end_time"]: raise ValueError()
  db=get_db(); c=db.execute("INSERT INTO courses(user_id,course_name,weekday,start_time,end_time,location) VALUES(?,?,?,?,?,?)",(int(d["user_id"]),d["course_name"],day,d["start_time"],d["end_time"],d.get("location","")))
  db.commit(); return jsonify(id=c.lastrowid,message="课程添加成功"),201
 except ValueError: return jsonify(error="星期或时间格式不正确"),400
 except Exception: return jsonify(error="添加失败，请检查用户是否存在"),400
@api_bp.delete("/courses/<int:cid>")
def delete_course(cid):
 db=get_db(); c=db.execute("DELETE FROM courses WHERE id=?",(cid,)); db.commit()
 return (jsonify(message="课程已删除"),200) if c.rowcount else (jsonify(error="课程不存在"),404)
@api_bp.get("/matches")
def matches():
 uid=request.args.get("user_id",1,type=int); n=request.args.get("min_overlap",60,type=int)
 if n<0: return jsonify(error="min_overlap 不能小于 0"),400
 return jsonify(match_users(uid,n))
@api_bp.get("/events")
def events():
 rows=get_db().execute("SELECT e.*,u.name creator_name,(SELECT COUNT(*) FROM registrations r WHERE r.event_id=e.id) joined,(SELECT COUNT(*) FROM registrations r WHERE r.event_id=e.id AND r.user_id=1) joined_by_me FROM events e JOIN users u ON u.id=e.creator_id ORDER BY event_date,start_time")
 return jsonify([dict(x) for x in rows])
@api_bp.post("/events")
def add_event():
 d=request.get_json(silent=True) or {}
 required=("creator_id","title","category","event_date","start_time","end_time")
 if any(k not in d or not str(d[k]).strip() for k in required): return jsonify(error="缺少必填字段"),400
 if d["start_time"]>=d["end_time"]: return jsonify(error="结束时间必须晚于开始时间"),400
 try:
  db=get_db(); c=db.execute("INSERT INTO events(creator_id,title,category,event_date,start_time,end_time,location,description,capacity) VALUES(?,?,?,?,?,?,?,?,?)",(int(d["creator_id"]),d["title"],d["category"],d["event_date"],d["start_time"],d["end_time"],d.get("location",""),d.get("description",""),max(1,int(d.get("capacity",20)))))
  db.commit(); return jsonify(id=c.lastrowid,message="活动发布成功"),201
 except Exception: return jsonify(error="活动创建失败，请检查数据"),400
@api_bp.post("/events/<int:eid>/join")
def join(eid):
 d=request.get_json(silent=True) or {}; uid=int(d.get("user_id",1)); db=get_db()
 event=db.execute("SELECT capacity FROM events WHERE id=?",(eid,)).fetchone()
 if not event: return jsonify(error="活动不存在"),404
 count=db.execute("SELECT COUNT(*) FROM registrations WHERE event_id=?",(eid,)).fetchone()[0]
 if count>=event["capacity"]: return jsonify(error="活动名额已满"),409
 try:
  db.execute("INSERT INTO registrations(event_id,user_id) VALUES(?,?)",(eid,uid)); db.commit(); return jsonify(message="报名成功")
 except IntegrityError: return jsonify(error="你已经报名该活动"),409
 except Exception: return jsonify(error="报名失败，请检查用户信息"),400
@api_bp.delete("/events/<int:eid>/join")
def cancel(eid):
 d=request.get_json(silent=True) or {}; db=get_db()
 c=db.execute("DELETE FROM registrations WHERE event_id=? AND user_id=?",(eid,int(d.get("user_id",1)))); db.commit()
 return (jsonify(message="已取消报名"),200) if c.rowcount else (jsonify(error="未找到报名记录"),404)
