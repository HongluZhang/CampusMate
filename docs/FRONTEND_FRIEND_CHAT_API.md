# 好友与真实私聊前端联调说明

本模块使用已有登录 Cookie。所有接口都从后端会话识别当前用户，前端不能指定消息发送者。

## 1. 搜索用户

```http
GET /api/users/search?q=昵称或账号
```

返回最多20个可登录用户：

```json
[
  {
    "id":2,
    "account":"chen",
    "nickname":"陈同学",
    "avatar_url":null,
    "relationship":"none"
  }
]
```

`relationship` 的值：

- `none`：可以发送申请。
- `friend`：已经是好友。
- `outgoing_pending`：我已发送，等待对方处理。
- `incoming_pending`：对方已申请我，应前往申请列表处理。

## 2. 好友申请

发送申请：

```http
POST /api/friend-requests
Content-Type: application/json

{"receiver_id":2}
```

查看收到和发出的待处理申请：

```http
GET /api/friend-requests
```

接受或拒绝：

```http
POST /api/friend-requests/<request_id>/accept
POST /api/friend-requests/<request_id>/reject
```

接受成功后，后端自动创建私聊，返回：

```json
{"friendship":{"friend_id":1,"conversation_id":1}}
```

好友申请和通过结果会进入现有 `/api/notifications` 通知列表，类型分别为 `friend_request` 和 `friend_accepted`。

## 3. 好友列表

```http
GET /api/friends
```

每个好友包含 `id`、`account`、`nickname`、`avatar_url`、`conversation_id` 和 `friends_since`。

删除好友：

```http
DELETE /api/friends/<friend_id>
```

删除后双方不能继续查看或发送私聊消息。课程演示版本会同时删除这段私聊记录。

## 4. 私聊会话

```http
GET /api/direct-conversations
```

返回好友会话、对方信息、最后一条消息和时间。它与活动报名产生的 `/api/conversations` 分开，前端可以在聊天页增加“好友私聊”和“活动聊天”两个分组。

读取私聊消息：

```http
GET /api/direct-conversations/<conversation_id>/messages?after_id=0
```

发送私聊消息：

```http
POST /api/direct-conversations/<conversation_id>/messages
Content-Type: application/json

{"text":"你好，我们一起参加活动吧！"}
```

成功返回 `201`：

```json
{
  "message":{
    "id":1,
    "conversation_id":1,
    "sender_id":2,
    "text":"你好，我们一起参加活动吧！",
    "created_at":"2026-12-09 14:30:00"
  }
}
```

消息最多500字。收到私聊时会生成 `direct_message` 通知。

## 5. 前端建议

好友页面包括：

1. 搜索框和“添加好友”按钮。
2. 收到的好友申请及接受、拒绝按钮。
3. 好友列表及“发消息”按钮。
4. 删除好友确认框。

聊天页面建议：

- 每3秒用 `after_id` 轮询新消息。
- 发送时立即禁用按钮，成功后再清空输入框。
- 根据 `sender_id === 当前用户ID` 判断消息显示在左侧还是右侧。
- 未登录、非好友或越权访问时根据401/403提示并停止轮询。

本课程版本是数据库持久化的真实好友和聊天，不是 `sessionStorage` 模拟；暂不使用 WebSocket，因此不同浏览器之间通过短轮询看到新消息。
