from .db import get_db
def mins(t):
 h,m=map(int,t.split(":")); return h*60+m
def free(courses,day):
 busy=sorted((mins(c["start_time"]),mins(c["end_time"])) for c in courses if c["weekday"]==day)
 out=[]; cur=480
 for a,b in busy:
  if a>cur: out.append((cur,a))
  cur=max(cur,b)
 if cur<1320: out.append((cur,1320))
 return out
def intersect(a,b):
 return sum(max(0,min(x2,y2)-max(x1,y1)) for x1,x2 in a for y1,y2 in b)
def match_users(uid=1,threshold=60):
 db=get_db(); me=db.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone()
 if not me: return []
 mine=db.execute("SELECT * FROM courses WHERE user_id=?",(uid,)).fetchall()
 mt={x.strip().lower() for x in me["interests"].split(",") if x.strip()}
 result=[]
 for u in db.execute("SELECT * FROM users WHERE id!=?",(uid,)).fetchall():
  other=db.execute("SELECT * FROM courses WHERE user_id=?",(u["id"],)).fetchall()
  total=0; slots=[]
  for day in range(1,8):
   n=intersect(free(mine,day),free(other,day)); total+=n
   if n: slots.append({"weekday":day,"overlap_minutes":n})
  tags={x.strip().lower() for x in u["interests"].split(",") if x.strip()}
  union=mt|tags; interest=len(mt&tags)/len(union) if union else 0
  time_score=min(total/(7*8*60),1); score=.7*time_score+.3*interest
  if total>=threshold:
   result.append({"id":u["id"],"name":u["name"],"major":u["major"],"interests":sorted(tags),
    "common_minutes":total,"common_hours":round(total/60,1),"common_slots":slots,
    "time_score":round(time_score,3),"interest_score":round(interest,3),"total_score":round(score,3)})
 return sorted(result,key=lambda x:x["total_score"],reverse=True)
