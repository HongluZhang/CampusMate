import os,tempfile,pytest
from app import create_app
from app.matching import WEEK_MINUTES, free_intervals, interval_intersections
@pytest.fixture()
def client():
 fd,path=tempfile.mkstemp()
 app=create_app({"TESTING":True,"DATABASE":path,"SECRET_KEY":"test"})
 with app.test_client() as c: yield c
 os.close(fd); os.unlink(path)
def test_home_health(client):
 assert client.get("/").status_code==200
 assert client.get("/health").json["status"]=="ok"
def test_seeded_dashboard(client):
 d=client.get("/api/dashboard").json
 assert d["users"]>=5 and d["courses"]>=1
def test_course_create_delete(client):
 r=client.post("/api/courses",json={"user_id":1,"course_name":"测试课","weekday":6,"start_time":"09:00","end_time":"10:30"})
 assert r.status_code==201
 assert client.delete("/api/courses/"+str(r.json["id"])).status_code==200
def test_match_api(client):
 result=client.get("/api/matches?min_overlap=30").json
 assert isinstance(result,list) and result
 assert {"common_slots","common_interests","match_reason","total_score"} <= result[0].keys()
 assert 0 <= result[0]["time_score"] <= 1
 assert result == sorted(result,key=lambda x:(-x["total_score"],x["id"]))
def test_event_duplicate_registration(client):
 eid=client.get("/api/events").json[0]["id"]
 assert client.post(f"/api/events/{eid}/join",json={"user_id":1}).status_code==200
 assert client.post(f"/api/events/{eid}/join",json={"user_id":1}).status_code==409

def test_course_rejects_bad_and_conflicting_input(client):
 base={"user_id":1,"course_name":"测试课","weekday":1,"start_time":"10:00","end_time":"11:00"}
 assert client.post("/api/courses",json={**base,"course_name":"   "}).status_code==400
 assert client.post("/api/courses",json={**base,"start_time":"9:00"}).status_code==400
 assert client.post("/api/courses",json={**base,"start_time":"08:30","end_time":"09:00"}).status_code==409

def test_match_validation(client):
 assert client.get("/api/matches?user_id=999").status_code==404
 assert client.get("/api/matches?min_overlap=-1").status_code==400
 assert client.get(f"/api/matches?min_overlap={WEEK_MINUTES+1}").status_code==400

def test_free_intervals_merge_overlapping_courses():
 courses=[
  {"weekday":1,"start_time":"07:00","end_time":"09:00"},
  {"weekday":1,"start_time":"08:30","end_time":"10:00"},
  {"weekday":1,"start_time":"21:00","end_time":"23:00"},
 ]
 assert free_intervals(courses,1)==[(600,1260)]

def test_interval_intersections_returns_real_slots():
 assert interval_intersections([(480,600),(660,720)],[(540,690)])==[(540,600),(660,690)]

def test_event_validation_and_capacity(client):
 invalid={"creator_id":1,"title":"活动","category":"运动","event_date":"not-a-date","start_time":"09:00","end_time":"10:00","location":"体育馆"}
 assert client.post("/api/events",json=invalid).status_code==400
 event={**invalid,"event_date":"2026-12-20","capacity":1}
 created=client.post("/api/events",json=event)
 assert created.status_code==201
 eid=created.json["id"]
 assert client.post(f"/api/events/{eid}/join",json={"user_id":2}).status_code==200
 assert client.post(f"/api/events/{eid}/join",json={"user_id":3}).status_code==409

def test_recommended_events_detect_course_conflict(client):
 event={"creator_id":2,"title":"周一晨间活动","category":"学习","event_date":"2026-12-07","start_time":"08:30","end_time":"09:30","location":"图书馆","capacity":10}
 created=client.post("/api/events",json=event)
 assert created.status_code==201
 eid=created.json["id"]
 default=client.get("/api/events/recommended?user_id=1").json
 assert all(item["id"] != eid for item in default)
 all_events=client.get("/api/events/recommended?user_id=1&include_conflicts=1").json
 conflict=next(item for item in all_events if item["id"]==eid)
 assert conflict["has_time_conflict"] is True
 assert conflict["conflicting_courses"][0]["course_name"]=="数据库系统"
 assert conflict["time_score"]==0

def test_recommendation_uses_attendance_history(client):
 event=client.get("/api/events").json[0]
 eid=event["id"]
 assert client.post(f"/api/events/{eid}/join",json={"user_id":1}).status_code==200
 marked=client.patch(f"/api/events/{eid}/participants/1",json={"status":"attended"})
 assert marked.status_code==200
 recommended=client.get("/api/events/recommended?user_id=1&include_conflicts=1").json
 same_category=[item for item in recommended if item["category"]==event["category"]]
 assert same_category and same_category[0]["same_category_attended"]>=1
 assert same_category[0]["history_score"]==1
 assert "参加过" in same_category[0]["recommendation_reason"]

def test_cancel_keeps_history_and_allows_rejoin(client):
 eid=client.get("/api/events").json[0]["id"]
 assert client.post(f"/api/events/{eid}/join",json={"user_id":2}).status_code==200
 cancelled=client.delete(f"/api/events/{eid}/join",json={"user_id":2})
 assert cancelled.status_code==200 and cancelled.json["status"]=="cancelled"
 assert client.post(f"/api/events/{eid}/join",json={"user_id":2}).status_code==200
 assert client.patch(f"/api/events/{eid}/participants/2",json={"status":"absent"}).status_code==200

def test_event_requires_location(client):
 event={"creator_id":1,"title":"无地点活动","category":"学习","event_date":"2026-12-20","start_time":"09:00","end_time":"10:00"}
 assert client.post("/api/events",json=event).status_code==400
