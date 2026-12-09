"""Authenticated friend requests, friendships and persistent direct messages."""
from flask import Blueprint, jsonify, request, session
from sqlite3 import IntegrityError
from .db import get_db

social_bp = Blueprint("social", __name__)

def fail(message, status=400): return jsonify(error=message), status
def current_user_id(): return session.get("user_id")
def pair(left, right): return (left, right) if left < right else (right, left)
def avatar_url(filename): return f"/api/avatars/{filename}" if filename else None
def user_card(row):
    return {"id": row["id"], "account": row["account"], "name": row["name"], "nickname": row["name"], "avatar_url": avatar_url(row["avatar_filename"])}
def notify(db, user_id, kind, title, body):
    db.execute("INSERT INTO notifications(user_id,event_id,type,title,body) VALUES(?,NULL,?,?,?)", (user_id, kind, title, body))
def are_friends(db, left, right):
    low, high = pair(left, right)
    return db.execute("SELECT 1 FROM friendships WHERE user1_id=? AND user2_id=?", (low, high)).fetchone() is not None

@social_bp.get("/users/search")
def search_users():
    user_id = current_user_id()
    if not user_id: return fail("请先登录", 401)
    query = str(request.args.get("q", "")).strip()
    pattern = f"%{query}%"
    rows = get_db().execute("SELECT id,account,name,avatar_filename FROM users WHERE id!=? AND account IS NOT NULL AND (account LIKE ? OR name LIKE ?) ORDER BY name,id LIMIT 20", (user_id, pattern, pattern)).fetchall()
    db = get_db(); result = []
    for row in rows:
        item = user_card(row)
        if are_friends(db, user_id, row["id"]): item["relationship"] = "friend"
        elif db.execute("SELECT 1 FROM friend_requests WHERE sender_id=? AND receiver_id=? AND status='pending'", (user_id, row["id"])).fetchone(): item["relationship"] = "outgoing_pending"
        elif db.execute("SELECT 1 FROM friend_requests WHERE sender_id=? AND receiver_id=? AND status='pending'", (row["id"], user_id)).fetchone(): item["relationship"] = "incoming_pending"
        else: item["relationship"] = "none"
        result.append(item)
    return jsonify(result)

@social_bp.post("/friend-requests")
def create_friend_request():
    sender_id = current_user_id()
    if not sender_id: return fail("请先登录", 401)
    data = request.get_json(silent=True) or {}
    try: receiver_id = int(data.get("receiver_id"))
    except (TypeError, ValueError): return fail("receiver_id 格式不正确")
    if receiver_id == sender_id: return fail("不能添加自己为好友")
    db = get_db(); receiver = db.execute("SELECT id,name,account FROM users WHERE id=?", (receiver_id,)).fetchone()
    if not receiver or not receiver["account"]: return fail("用户不存在", 404)
    if are_friends(db, sender_id, receiver_id): return fail("你们已经是好友", 409)
    if db.execute("SELECT 1 FROM friend_requests WHERE sender_id=? AND receiver_id=? AND status='pending'", (receiver_id, sender_id)).fetchone(): return fail("对方已经向你发送好友申请，请处理该申请", 409)
    try:
        cursor = db.execute("INSERT INTO friend_requests(sender_id,receiver_id) VALUES(?,?)", (sender_id, receiver_id))
        sender = db.execute("SELECT name FROM users WHERE id=?", (sender_id,)).fetchone()
        notify(db, receiver_id, "friend_request", "新的好友申请", f"{sender['name']} 请求添加你为好友。")
        db.commit(); return jsonify(request={"id": cursor.lastrowid, "status": "pending"}), 201
    except IntegrityError:
        db.rollback(); return fail("好友申请已经发送", 409)

@social_bp.get("/friend-requests")
def list_friend_requests():
    user_id = current_user_id()
    if not user_id: return fail("请先登录", 401)
    db = get_db()
    incoming = db.execute("SELECT f.id,f.status,f.created_at,u.id user_id,u.account,u.name,u.avatar_filename FROM friend_requests f JOIN users u ON u.id=f.sender_id WHERE f.receiver_id=? AND f.status='pending' ORDER BY f.id DESC", (user_id,)).fetchall()
    outgoing = db.execute("SELECT f.id,f.status,f.created_at,u.id user_id,u.account,u.name,u.avatar_filename FROM friend_requests f JOIN users u ON u.id=f.receiver_id WHERE f.sender_id=? AND f.status='pending' ORDER BY f.id DESC", (user_id,)).fetchall()
    def present(row):
        return {"id": row["id"], "status": row["status"], "created_at": row["created_at"], "user": {"id": row["user_id"], "account": row["account"], "nickname": row["name"], "avatar_url": avatar_url(row["avatar_filename"])}}
    return jsonify(incoming=[present(row) for row in incoming], outgoing=[present(row) for row in outgoing])

@social_bp.post("/friend-requests/<int:request_id>/accept")
def accept_friend_request(request_id):
    receiver_id = current_user_id()
    if not receiver_id: return fail("请先登录", 401)
    db = get_db(); friend_request = db.execute("SELECT * FROM friend_requests WHERE id=? AND receiver_id=? AND status='pending'", (request_id, receiver_id)).fetchone()
    if not friend_request: return fail("待处理的好友申请不存在", 404)
    low, high = pair(friend_request["sender_id"], receiver_id)
    db.execute("INSERT OR IGNORE INTO friendships(user1_id,user2_id) VALUES(?,?)", (low, high))
    conversation = db.execute("INSERT OR IGNORE INTO direct_conversations(user1_id,user2_id) VALUES(?,?)", (low, high))
    db.execute("UPDATE friend_requests SET status='accepted',responded_at=CURRENT_TIMESTAMP WHERE id=?", (request_id,))
    db.execute("UPDATE friend_requests SET status='accepted',responded_at=CURRENT_TIMESTAMP WHERE sender_id=? AND receiver_id=? AND status='pending'", (receiver_id, friend_request["sender_id"]))
    accepter = db.execute("SELECT name FROM users WHERE id=?", (receiver_id,)).fetchone()
    notify(db, friend_request["sender_id"], "friend_accepted", "好友申请已通过", f"{accepter['name']} 已同意你的好友申请。")
    db.commit()
    conversation_id = db.execute("SELECT id FROM direct_conversations WHERE user1_id=? AND user2_id=?", (low, high)).fetchone()["id"]
    return jsonify(friendship={"friend_id": friend_request["sender_id"], "conversation_id": conversation_id})

@social_bp.post("/friend-requests/<int:request_id>/reject")
def reject_friend_request(request_id):
    receiver_id = current_user_id()
    if not receiver_id: return fail("请先登录", 401)
    db = get_db(); cursor = db.execute("UPDATE friend_requests SET status='rejected',responded_at=CURRENT_TIMESTAMP WHERE id=? AND receiver_id=? AND status='pending'", (request_id, receiver_id)); db.commit()
    return jsonify(message="已拒绝好友申请") if cursor.rowcount else fail("待处理的好友申请不存在", 404)

@social_bp.get("/friends")
def friends():
    user_id = current_user_id()
    if not user_id: return fail("请先登录", 401)
    rows = get_db().execute("SELECT f.created_at,u.id,u.account,u.name,u.avatar_filename,c.id conversation_id FROM friendships f JOIN users u ON u.id=CASE WHEN f.user1_id=? THEN f.user2_id ELSE f.user1_id END LEFT JOIN direct_conversations c ON c.user1_id=f.user1_id AND c.user2_id=f.user2_id WHERE f.user1_id=? OR f.user2_id=? ORDER BY u.name,u.id", (user_id, user_id, user_id)).fetchall()
    return jsonify([{**user_card(row), "conversation_id": row["conversation_id"], "friends_since": row["created_at"]} for row in rows])

@social_bp.delete("/friends/<int:friend_id>")
def delete_friend(friend_id):
    user_id = current_user_id()
    if not user_id: return fail("请先登录", 401)
    if friend_id == user_id: return fail("好友不存在", 404)
    low, high = pair(user_id, friend_id); db = get_db()
    cursor = db.execute("DELETE FROM friendships WHERE user1_id=? AND user2_id=?", (low, high))
    if not cursor.rowcount: db.rollback(); return fail("好友不存在", 404)
    db.execute("DELETE FROM direct_conversations WHERE user1_id=? AND user2_id=?", (low, high))
    db.commit(); return jsonify(message="已删除好友")

@social_bp.get("/direct-conversations")
def direct_conversations():
    user_id = current_user_id()
    if not user_id: return fail("请先登录", 401)
    rows = get_db().execute("SELECT c.id,c.user1_id,c.user2_id,u.id friend_id,u.account,u.name,u.avatar_filename,(SELECT text FROM direct_messages m WHERE m.conversation_id=c.id ORDER BY m.id DESC LIMIT 1) last_message,(SELECT created_at FROM direct_messages m WHERE m.conversation_id=c.id ORDER BY m.id DESC LIMIT 1) last_message_at FROM direct_conversations c JOIN friendships f ON f.user1_id=c.user1_id AND f.user2_id=c.user2_id JOIN users u ON u.id=CASE WHEN c.user1_id=? THEN c.user2_id ELSE c.user1_id END WHERE c.user1_id=? OR c.user2_id=? ORDER BY COALESCE(last_message_at,c.created_at) DESC", (user_id, user_id, user_id)).fetchall()
    return jsonify([{**dict(row), "nickname": row["name"], "avatar_url": avatar_url(row["avatar_filename"])} for row in rows])

def accessible_direct_conversation(db, conversation_id, user_id):
    conversation = db.execute("SELECT * FROM direct_conversations WHERE id=? AND (user1_id=? OR user2_id=?)", (conversation_id, user_id, user_id)).fetchone()
    if not conversation or not are_friends(db, conversation["user1_id"], conversation["user2_id"]): return None
    return conversation

@social_bp.get("/direct-conversations/<int:conversation_id>/messages")
def direct_messages(conversation_id):
    user_id = current_user_id()
    if not user_id: return fail("请先登录", 401)
    db = get_db(); conversation = accessible_direct_conversation(db, conversation_id, user_id)
    if not conversation: return fail("无权查看该私聊", 403)
    after_id = max(request.args.get("after_id", 0, type=int) or 0, 0)
    rows = db.execute("SELECT id,conversation_id,sender_id,text,created_at FROM direct_messages WHERE conversation_id=? AND id>? ORDER BY id LIMIT 100", (conversation_id, after_id)).fetchall()
    return jsonify([dict(row) for row in rows])

@social_bp.post("/direct-conversations/<int:conversation_id>/messages")
def send_direct_message(conversation_id):
    sender_id = current_user_id()
    if not sender_id: return fail("请先登录", 401)
    data = request.get_json(silent=True) or {}; text = str(data.get("text", "")).strip()
    if not text or len(text) > 500: return fail("消息不能为空且不能超过500字")
    db = get_db(); conversation = accessible_direct_conversation(db, conversation_id, sender_id)
    if not conversation: return fail("无权发送到该私聊", 403)
    receiver_id = conversation["user2_id"] if sender_id == conversation["user1_id"] else conversation["user1_id"]
    cursor = db.execute("INSERT INTO direct_messages(conversation_id,sender_id,text) VALUES(?,?,?)", (conversation_id, sender_id, text))
    sender = db.execute("SELECT name FROM users WHERE id=?", (sender_id,)).fetchone()
    notify(db, receiver_id, "direct_message", "收到好友消息", f"{sender['name']} 给你发来一条消息。")
    db.commit(); message = db.execute("SELECT id,conversation_id,sender_id,text,created_at FROM direct_messages WHERE id=?", (cursor.lastrowid,)).fetchone()
    return jsonify(message=dict(message)), 201
