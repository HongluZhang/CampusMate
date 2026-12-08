# 双账号前端真实后端联调契约

本文件是后端已实现的最终契约，用于替换 PR #2 中 `community-preview.js` 的 `sessionStorage` 模拟逻辑。

演示账号：

| 账号 | 密码 | 用户 | 角色 |
|---|---|---|---|
| `lin` | `demo123` | 林同学（ID=1） | 主办者 |
| `chen` | `demo123` | 陈同学（ID=2） | 参与者 |

登录状态由 Flask 的 HttpOnly Session Cookie 维护。前端不保存密码，不再信任前端传入的聊天发送者或活动取消者身份。

## 1. 登录、退出、当前用户

```http
POST /api/auth/login
Content-Type: application/json

{"account":"lin","password":"demo123"}
```

成功：

```json
{"user":{"id":1,"account":"lin","name":"林同学","role":"主办者"}}
```

账号或密码错误返回 `401`。

```http
GET /api/auth/me
POST /api/auth/logout
```

`GET /api/auth/me` 未登录时返回 `401`。前后端同源部署时浏览器会自动携带 Cookie；如果开发时跨源调用，需要 `fetch` 设置 `credentials: "include"`，并在后端另行配置限定来源的 CORS。

## 2. 报名与自动创建会话

旧报名接口保持不变：

```http
POST /api/events/<event_id>/join
Content-Type: application/json

{"user_id":2}
```

参与者报名成功后，后端会：

1. 保存报名状态。
2. 给参与者生成“报名成功”通知。
3. 给主办者生成“收到新报名”通知。
4. 自动创建主办者和该参与者的活动会话。

## 3. 主办者取消整个活动

必须先以活动创建者账号登录：

```http
POST /api/events/<event_id>/cancel
Content-Type: application/json

{"reason":"场地临时关闭"}
```

成功：

```json
{"event":{"id":1,"status":"cancelled","cancel_reason":"场地临时关闭"}}
```

规则：

- 未登录返回 `401`。
- 非创建者返回 `403`。
- 已取消活动返回 `409`。
- 取消后禁止新报名。
- 活动记录保留，`GET /api/events` 中可读取 `status`、`cancel_reason`、`cancelled_at`。
- 所有当时已报名参与者都会收到取消通知。

该接口与 `DELETE /api/events/<event_id>/join`（用户取消自己的报名）不同。

## 4. 通知

所有通知接口都使用当前登录用户，不接收前端传入的 `user_id`。

```http
GET /api/notifications?limit=50
```

结果按最新在前排序：

```json
{
  "unread_count": 1,
  "notifications": [
    {
      "id": 3,
      "event_id": 1,
      "type": "event_cancelled",
      "title": "活动已取消",
      "body": "「期末复习自习局」已取消。原因：场地临时关闭",
      "created_at": "2026-12-08 20:30:00",
      "read_at": null
    }
  ]
}
```

通知类型包括：

- `registration_success`：参与者报名成功。
- `new_registration`：主办者收到新报名。
- `event_cancelled`：活动被取消。
- `new_message`：收到聊天消息。

标记单条已读：

```http
PATCH /api/notifications/<notification_id>/read
```

全部已读：

```http
POST /api/notifications/read-all
```

前端演示建议每10秒轮询一次 `GET /api/notifications`，或者在切换到通知页时刷新；本版本不使用 WebSocket。

## 5. 会话与聊天消息

报名成功后才能看到对应活动会话。

```http
GET /api/conversations
```

返回：

```json
[
  {
    "id":1,
    "event_id":1,
    "event_title":"期末复习自习局",
    "creator_id":1,
    "creator_name":"林同学",
    "participant_id":2,
    "participant_name":"陈同学",
    "last_message":"你好，我会准时到。",
    "last_message_at":"2026-12-08 20:31:00"
  }
]
```

读取消息，`after_id` 可用于轮询新消息：

```http
GET /api/conversations/<conversation_id>/messages?after_id=0
```

发送消息：

```http
POST /api/conversations/<conversation_id>/messages
Content-Type: application/json

{"text":"你好，我会准时到。"}
```

成功返回 `201`：

```json
{
  "message":{
    "id":1,
    "conversation_id":1,
    "sender_id":2,
    "text":"你好，我会准时到。",
    "created_at":"2026-12-08 20:31:00"
  }
}
```

后端从 Cookie 判断 `sender_id`，前端不能指定。消息不能为空、去除首尾空格后最多500字。只有该会话的主办者和参与者能读取或发送，其他用户返回 `403`。

前端演示建议每3秒使用 `after_id` 轮询聊天消息。本版本不实现 WebSocket、已送达和正在输入状态。

## 6. 前端替换顺序

1. 把登录表单改为调用 `/api/auth/login`，页面加载调用 `/api/auth/me`。
2. `chen` 报名后请求 `/api/conversations` 获取真实 `conversation_id`。
3. 用 `/api/conversations/<id>/messages` 替换本地 `state.messages`。
4. 用 `/api/notifications` 替换本地 `state.notices`。
5. 用 `/api/events/<id>/cancel` 替换本地活动取消逻辑。
6. 删除预览页的密码校验和新增通知逻辑，所有权限和通知均以后端结果为准。

## 7. 完整演示流程

```text
lin 登录并发布活动 → 退出
chen 登录并报名 → 收到报名成功通知 → 给 lin 发消息 → 退出
lin 登录 → 看到新报名和新消息通知 → 回复消息 → 取消活动 → 退出
chen 登录 → 看到活动取消通知和原因
```

后端自动化测试已经覆盖上述主流程。
