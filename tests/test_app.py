import os,tempfile,pytest
from app import create_app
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
 assert isinstance(client.get("/api/matches?min_overlap=30").json,list)
def test_event_duplicate_registration(client):
 eid=client.get("/api/events").json[0]["id"]
 assert client.post(f"/api/events/{eid}/join",json={"user_id":1}).status_code==200
 assert client.post(f"/api/events/{eid}/join",json={"user_id":1}).status_code==409
