# 发给3号：活动智能推荐接口联调说明

后端分支：`feat/backend-pipeline-optimization`

## 1. 推荐活动列表

```http
GET /api/events/recommended?user_id=1
```

默认不返回与该用户课程冲突的活动。调试或展示冲突提示时使用：

```http
GET /api/events/recommended?user_id=1&include_conflicts=1
```

每个活动在原字段之外新增：

```json
{
  "recommendation_score": 0.7,
  "recommendation_percent": 70,
  "recommendation_reason": "符合你的兴趣：阅读；该时间段没有课程",
  "has_time_conflict": false,
  "conflicting_courses": [],
  "matched_interests": ["阅读"],
  "interest_score": 1.0,
  "time_score": 1.0,
  "history_score": 0.0,
  "same_category_attended": 0
}
```

推荐公式：`40% 兴趣 + 30% 无课程冲突 + 30% 同类活动实际参加历史`。结果已经按推荐分降序排列。

前端建议增加“为你推荐”区域，直接展示前3项：

- `recommendation_percent`：推荐度。
- `recommendation_reason`：推荐理由。
- `has_time_conflict`：为 `true` 时显示红色冲突提示。
- `conflicting_courses`：显示冲突课程名称和时间。

## 2. 发布活动

原接口不变：

```http
POST /api/events
```

以下字段现在全部必填：

```json
{
  "creator_id": 1,
  "title": "周末剧本杀",
  "category": "剧本杀",
  "event_date": "2026-12-12",
  "start_time": "14:00",
  "end_time": "17:00",
  "location": "大学生活动中心",
  "description": "新手友好",
  "capacity": 8
}
```

现有两套前端已经有类型、日期、时间和地点输入框，只需确保地点不能为空。

## 3. 报名与取消

接口路径不变：

```http
POST /api/events/<event_id>/join
DELETE /api/events/<event_id>/join
```

请求体仍为：

```json
{"user_id": 1}
```

取消后后端会保留历史记录，但前端操作方式不变。用户取消后仍可重新报名。

## 4. 记录实际参加状态

演示版由活动主办者在活动结束后操作：

```http
PATCH /api/events/<event_id>/participants/<user_id>
Content-Type: application/json

{"status": "attended"}
```

`status` 只能是：

- `attended`：已参加。
- `absent`：未参加。

前端可以增加两个按钮：“确认参加”和“标记未参加”。如果本次演示不展示主办者页面，暂时不接这两个按钮也不会影响推荐列表、发布、报名和取消功能。

## 5. 推荐的最小前端改动

1. 首页或活动页调用 `/api/events/recommended?user_id=1`。
2. 显示前三个活动的推荐度和推荐理由。
3. 活动发布时检查地点不能为空。
4. 可选：调用 `include_conflicts=1`，展示课程冲突警告。
5. 可选：增加实际参加状态按钮。
