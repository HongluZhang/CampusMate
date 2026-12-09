import sqlite3
from flask import current_app,g
SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,name TEXT NOT NULL,major TEXT DEFAULT '',interests TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS courses(id INTEGER PRIMARY KEY,user_id INTEGER NOT NULL,course_name TEXT NOT NULL,weekday INTEGER NOT NULL,start_time TEXT NOT NULL,end_time TEXT NOT NULL,location TEXT DEFAULT '',FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,creator_id INTEGER NOT NULL,title TEXT NOT NULL,category TEXT NOT NULL,event_date TEXT NOT NULL,start_time TEXT NOT NULL,end_time TEXT NOT NULL,location TEXT DEFAULT '',description TEXT DEFAULT '',capacity INTEGER DEFAULT 20,status TEXT NOT NULL DEFAULT 'active',cancel_reason TEXT DEFAULT '',cancelled_at TEXT,FOREIGN KEY(creator_id) REFERENCES users(id));
CREATE TABLE IF NOT EXISTS registrations(id INTEGER PRIMARY KEY,event_id INTEGER NOT NULL,user_id INTEGER NOT NULL,status TEXT NOT NULL DEFAULT 'registered',registered_at TEXT DEFAULT CURRENT_TIMESTAMP,cancelled_at TEXT,attended_at TEXT,UNIQUE(event_id,user_id),FOREIGN KEY(event_id) REFERENCES events(id) ON DELETE CASCADE,FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS notifications(id INTEGER PRIMARY KEY,user_id INTEGER NOT NULL,event_id INTEGER,type TEXT NOT NULL,title TEXT NOT NULL,body TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,read_at TEXT,FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,FOREIGN KEY(event_id) REFERENCES events(id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS conversations(id INTEGER PRIMARY KEY,event_id INTEGER NOT NULL,creator_id INTEGER NOT NULL,participant_id INTEGER NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,UNIQUE(event_id,participant_id),FOREIGN KEY(event_id) REFERENCES events(id) ON DELETE CASCADE,FOREIGN KEY(creator_id) REFERENCES users(id) ON DELETE CASCADE,FOREIGN KEY(participant_id) REFERENCES users(id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY,conversation_id INTEGER NOT NULL,sender_id INTEGER NOT NULL,text TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE,FOREIGN KEY(sender_id) REFERENCES users(id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS friend_requests(id INTEGER PRIMARY KEY,sender_id INTEGER NOT NULL,receiver_id INTEGER NOT NULL,status TEXT NOT NULL DEFAULT 'pending',created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,responded_at TEXT,CHECK(sender_id!=receiver_id),FOREIGN KEY(sender_id) REFERENCES users(id) ON DELETE CASCADE,FOREIGN KEY(receiver_id) REFERENCES users(id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS friendships(id INTEGER PRIMARY KEY,user1_id INTEGER NOT NULL,user2_id INTEGER NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,CHECK(user1_id<user2_id),UNIQUE(user1_id,user2_id),FOREIGN KEY(user1_id) REFERENCES users(id) ON DELETE CASCADE,FOREIGN KEY(user2_id) REFERENCES users(id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS direct_conversations(id INTEGER PRIMARY KEY,user1_id INTEGER NOT NULL,user2_id INTEGER NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,CHECK(user1_id<user2_id),UNIQUE(user1_id,user2_id),FOREIGN KEY(user1_id) REFERENCES users(id) ON DELETE CASCADE,FOREIGN KEY(user2_id) REFERENCES users(id) ON DELETE CASCADE);
CREATE TABLE IF NOT EXISTS direct_messages(id INTEGER PRIMARY KEY,conversation_id INTEGER NOT NULL,sender_id INTEGER NOT NULL,text TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(conversation_id) REFERENCES direct_conversations(id) ON DELETE CASCADE,FOREIGN KEY(sender_id) REFERENCES users(id) ON DELETE CASCADE);
CREATE INDEX IF NOT EXISTS idx_courses_user_day_time ON courses(user_id,weekday,start_time,end_time);
CREATE INDEX IF NOT EXISTS idx_events_date_time ON events(event_date,start_time);
CREATE INDEX IF NOT EXISTS idx_registrations_event ON registrations(event_id);
CREATE INDEX IF NOT EXISTS idx_friend_requests_receiver ON friend_requests(receiver_id,status,created_at);
CREATE UNIQUE INDEX IF NOT EXISTS idx_friend_requests_pending_pair ON friend_requests(sender_id,receiver_id) WHERE status='pending';
CREATE INDEX IF NOT EXISTS idx_friendships_users ON friendships(user1_id,user2_id);
CREATE INDEX IF NOT EXISTS idx_direct_messages_conversation ON direct_messages(conversation_id,id);
"""
def get_db():
 if "db" not in g:
  g.db=sqlite3.connect(current_app.config["DATABASE"])
  g.db.row_factory=sqlite3.Row
  g.db.execute("PRAGMA foreign_keys=ON")
 return g.db
def close_db(e=None):
 db=g.pop("db",None)
 if db: db.close()
def init_app(app): app.teardown_appcontext(close_db)
def init_db():
 db=get_db(); db.executescript(SCHEMA)
 # Additive migration for databases created by the baseline version.
 columns={row["name"] for row in db.execute("PRAGMA table_info(registrations)")}
 for name,definition in {
  "status":"TEXT NOT NULL DEFAULT 'registered'",
  "registered_at":"TEXT",
  "cancelled_at":"TEXT",
  "attended_at":"TEXT",
 }.items():
  if name not in columns: db.execute(f"ALTER TABLE registrations ADD COLUMN {name} {definition}")
 db.execute("UPDATE registrations SET status='registered' WHERE status IS NULL OR status='' ")
 event_columns={row["name"] for row in db.execute("PRAGMA table_info(events)")}
 for name,definition in {
  "status":"TEXT NOT NULL DEFAULT 'active'",
  "cancel_reason":"TEXT DEFAULT ''",
  "cancelled_at":"TEXT",
 }.items():
  if name not in event_columns: db.execute(f"ALTER TABLE events ADD COLUMN {name} {definition}")
 if "cancellation_reason" in event_columns:
  db.execute("UPDATE events SET cancel_reason=cancellation_reason WHERE COALESCE(cancel_reason,'')='' AND COALESCE(cancellation_reason,'')!=''")
 db.execute("UPDATE events SET status='active' WHERE status IS NULL OR status='' ")
 user_columns={row["name"] for row in db.execute("PRAGMA table_info(users)")}
 for name,definition in {"account":"TEXT", "password_hash":"TEXT", "avatar_filename":"TEXT", "school":"TEXT DEFAULT ''", "college":"TEXT DEFAULT ''", "grade":"TEXT DEFAULT ''", "gender":"TEXT DEFAULT ''", "bio":"TEXT DEFAULT ''"}.items():
  if name not in user_columns: db.execute(f"ALTER TABLE users ADD COLUMN {name} {definition}")
 db.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_account ON users(account) WHERE account IS NOT NULL")
 _migrate_communication_tables(db)
 db.execute("CREATE INDEX IF NOT EXISTS idx_notifications_user_read ON notifications(user_id,read_at,created_at)")
 db.execute("CREATE INDEX IF NOT EXISTS idx_conversations_users ON conversations(creator_id,participant_id,event_id)")
 db.execute("CREATE INDEX IF NOT EXISTS idx_messages_conversation ON messages(conversation_id,id)")
 db.commit()

def _migrate_communication_tables(db):
 """Upgrade short-lived preview schemas without asking users to delete local data."""
 notification_columns={row["name"] for row in db.execute("PRAGMA table_info(notifications)")}
 if notification_columns and not {"body","read_at"}.issubset(notification_columns):
  db.execute("ALTER TABLE notifications RENAME TO notifications_legacy")
  db.execute("CREATE TABLE notifications(id INTEGER PRIMARY KEY,user_id INTEGER NOT NULL,event_id INTEGER,type TEXT NOT NULL,title TEXT NOT NULL,body TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,read_at TEXT,FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,FOREIGN KEY(event_id) REFERENCES events(id) ON DELETE CASCADE)")
  db.execute("INSERT INTO notifications(id,user_id,event_id,type,title,body,created_at,read_at) SELECT id,user_id,event_id,type,title,content,created_at,CASE WHEN is_read=1 THEN created_at ELSE NULL END FROM notifications_legacy")
  db.execute("DROP TABLE notifications_legacy")

 message_columns={row["name"] for row in db.execute("PRAGMA table_info(messages)")}
 if message_columns and not {"conversation_id","text"}.issubset(message_columns):
  legacy=[dict(row) for row in db.execute("SELECT * FROM messages ORDER BY id")]
  db.execute("ALTER TABLE messages RENAME TO messages_legacy")
  db.execute("CREATE TABLE messages(id INTEGER PRIMARY KEY,conversation_id INTEGER NOT NULL,sender_id INTEGER NOT NULL,text TEXT NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE,FOREIGN KEY(sender_id) REFERENCES users(id) ON DELETE CASCADE)")
  for message in legacy:
   event=db.execute("SELECT creator_id FROM events WHERE id=?",(message["event_id"],)).fetchone()
   if not event: continue
   creator_id=event["creator_id"]
   participant_id=message["sender_id"] if message["sender_id"]!=creator_id else message["receiver_id"]
   if participant_id==creator_id: continue
   db.execute("INSERT OR IGNORE INTO conversations(event_id,creator_id,participant_id) VALUES(?,?,?)",(message["event_id"],creator_id,participant_id))
   conversation=db.execute("SELECT id FROM conversations WHERE event_id=? AND participant_id=?",(message["event_id"],participant_id)).fetchone()
   db.execute("INSERT INTO messages(id,conversation_id,sender_id,text,created_at) VALUES(?,?,?,?,?)",(message["id"],conversation["id"],message["sender_id"],message["content"],message["created_at"]))
  db.execute("DROP TABLE messages_legacy")
def seed_demo_data():
 db=get_db()
 if db.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
  _ensure_demo_accounts(db); return
 db.executemany("INSERT INTO users(name,major,interests,account) VALUES(?,?,?,?)",[
 ("林同学","计算机科学","编程,阅读,羽毛球,电影","lin"),("陈同学","软件工程","编程,篮球,阅读,摄影","chen"),
 ("周同学","数学","跑步,羽毛球,音乐,阅读",None),("王同学","新闻传播","摄影,电影,音乐,徒步",None),
 ("赵同学","电子信息","编程,篮球,徒步,游戏",None)])
 db.executemany("INSERT INTO courses(user_id,course_name,weekday,start_time,end_time,location) VALUES(?,?,?,?,?,?)",[
 (1,"数据库系统",1,"08:00","09:40","教学楼 A101"),(1,"算法设计",2,"10:00","11:40","教学楼 B203"),
 (1,"操作系统",4,"14:00","15:40","教学楼 A302"),(2,"软件工程",1,"10:00","11:40","教学楼 C201"),
 (2,"计算机网络",3,"08:00","09:40","教学楼 A201"),(3,"高等数学",2,"08:00","09:40","教学楼 B101"),
 (3,"概率统计",5,"14:00","15:40","教学楼 B303"),(4,"传播学",1,"14:00","15:40","文科楼 202"),
 (5,"电路原理",3,"10:00","11:40","实验楼 301")])
 db.execute("INSERT INTO events(creator_id,title,category,event_date,start_time,end_time,location,description,capacity) VALUES(1,?,?,?,?,?,?,?,?)",
 ("期末复习自习局","学习","2026-12-12","14:00","16:00","图书馆三楼","一起复习专业课，互相答疑。",8))
 db.execute("INSERT INTO events(creator_id,title,category,event_date,start_time,end_time,location,description,capacity) VALUES(2,?,?,?,?,?,?,?,?)",
 ("周末羽毛球","运动","2026-12-13","09:00","11:00","体育馆羽毛球场","新手友好，带上球拍和水。",10))
 db.execute("INSERT INTO events(creator_id,title,category,event_date,start_time,end_time,location,description,capacity) VALUES(4,?,?,?,?,?,?,?,?)",
 ("校园摄影散步","兴趣","2026-12-14","15:00","17:00","校园南门","边散步边拍校园冬日风景。",12))
 _ensure_demo_accounts(db)

def _ensure_demo_accounts(db):
 from werkzeug.security import generate_password_hash
 password_hash=generate_password_hash("demo123")
 db.execute("UPDATE users SET account='lin',password_hash=? WHERE id=1",(password_hash,))
 db.execute("UPDATE users SET account='chen',password_hash=? WHERE id=2",(password_hash,))
 db.commit()
