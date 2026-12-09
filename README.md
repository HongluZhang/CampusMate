# CampusMate（空课搭子）完整课程作业版

HTML + CSS + 原生 JavaScript + Flask + SQLite 的校园搭子智能匹配系统，采用现代简约风格。

## 功能
- 总览：学生、课程、活动、报名统计。
- 课表管理：查看、新增、删除课程。
- 搭子匹配：根据共同空闲时间筛选候选人，结合兴趣标签计算 Jaccard 相似度，并按综合分排序。
- 活动广场：浏览、发布活动，报名和取消报名。
- 活动智能推荐：结合兴趣、课表空闲和实际参加历史计算推荐分与理由。
- 双账号演示：Cookie 会话登录、报名通知、活动取消通知及主办者与参与者聊天。
- 用户账号：支持真实注册、昵称、头像上传和个人资料修改。
- 好友社交：支持搜索用户、好友申请、好友列表、删除好友和数据库持久化私聊。
- SQLite 持久化：用户、课程、活动、报名保存在 `instance/campusmate.sqlite3`。
- REST API：前端通过 `/api` 与 Flask 服务交互。

## 环境
建议 Python 3.10+。首次运行会自动建库并写入演示数据。

## Windows 启动
```powershell
cd CampusMate_HTML_Flask_SQLite
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py
```
浏览器访问 http://127.0.0.1:5000

若 PowerShell 不允许激活脚本，可使用 CMD：
```bat
.venv\Scripts\activate.bat
```

## macOS / Linux
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

## 手动测试
1. 打开首页，确认总览数字正常加载。
2. 进入“我的课表”，新增一门课程，确认列表出现；删除后确认消失。
3. 进入“搭子匹配”，切换最低共同空闲时间，观察候选列表和分数变化。
4. 进入“活动广场”，发布活动，确认卡片出现。
5. 点击“立即报名”，按钮变为“已报名”；再次点击取消报名。
6. 刷新页面，确认课程、活动和报名仍然存在（数据保存在 SQLite）。

## API 测试
| 方法 | 路径 | 用途 |
|---|---|---|
| GET | `/health` | 健康检查 |
| GET | `/api/dashboard` | 统计信息 |
| GET | `/api/courses?user_id=1` | 课程列表 |
| POST | `/api/courses` | 新增课程 |
| DELETE | `/api/courses/<id>` | 删除课程 |
| GET | `/api/matches?user_id=1&min_overlap=60` | 匹配结果 |
| GET | `/api/events` | 活动列表 |
| GET | `/api/events/recommended?user_id=1` | 个性化活动推荐 |
| POST | `/api/events` | 发布活动 |
| POST | `/api/events/<id>/join` | 报名 |
| DELETE | `/api/events/<id>/join` | 取消报名 |
| PATCH | `/api/events/<id>/participants/<user_id>` | 记录已参加或未参加 |
| POST | `/api/auth/login` | 双账号演示登录 |
| POST | `/api/auth/register` | 注册并可上传头像 |
| GET | `/api/auth/me` | 获取当前登录用户 |
| POST | `/api/auth/logout` | 退出登录 |
| PATCH | `/api/users/me` | 修改昵称或头像 |
| POST | `/api/events/<id>/cancel` | 主办者取消整个活动 |
| GET | `/api/notifications` | 当前用户通知列表 |
| GET | `/api/conversations` | 当前用户活动会话 |
| GET/POST | `/api/conversations/<id>/messages` | 读取或发送聊天消息 |
| GET | `/api/users/search` | 搜索可添加的用户 |
| GET/POST | `/api/friend-requests` | 查看或发送好友申请 |
| GET | `/api/friends` | 好友列表 |
| GET/POST | `/api/direct-conversations/<id>/messages` | 读取或发送好友私聊 |

新增课程 POST JSON 示例：
```json
{"user_id":1,"course_name":"数据结构","weekday":3,"start_time":"10:00","end_time":"11:40","location":"教学楼 A201"}
```

## 自动化测试
```bash
pip install -r requirements-dev.txt
pytest -q
```

2号成员的后端优化设计、接口兼容性和对比实验方法见 [`docs/BACKEND_OPTIMIZATION.md`](docs/BACKEND_OPTIMIZATION.md)。

3号前端联调统一使用 [`docs/FRONTEND_ALL_API.md`](docs/FRONTEND_ALL_API.md)，其他前端文档作为详细示例补充。

## 匹配算法
1. 将每天 08:00–22:00 视为可安排时段，减去课程占用区间得到空闲区间。
2. 计算当前用户与候选用户每天空闲区间的交集，并累加每周共同空闲分钟数。
3. 兴趣相似度使用 Jaccard：交集标签数 / 并集标签数。
4. 综合分：`0.7 × 时间分 + 0.3 × 兴趣分`。
5. 时间分按每周 7 天、每天 14 小时（08:00–22:00）的可安排总时长归一化；共同空闲时间低于阈值的候选人不进入结果。

权重是课程项目中的规则设定，不代表经用户研究验证的最优参数。

## 管道-过滤器设计
匹配逻辑已实现为可组合的管道—过滤器：请求校验 → 批量加载 → 候选过滤 → 共同空闲计算/过滤 → 兴趣相似度 → 综合评分 → 稳定排序与输出。各阶段是独立 Filter 类，并通过 `MatchContext` 传递数据。架构优化前后的性能结论应由4号成员使用相同数据、环境和测量方式进行实验，不应把演示界面中的数据当作正式实验结果。

## 目录
```text
CampusMate_HTML_Flask_SQLite/
├── app/
│   ├── __init__.py
│   ├── db.py
│   ├── matching.py
│   ├── routes.py
│   ├── templates/index.html
│   └── static/
│       ├── css/style.css
│       └── js/app.js
├── tests/test_app.py
├── instance/                 # 首次运行后自动生成数据库
├── config.py
├── requirements.txt
├── run.py
└── README.md
```

## 当前版本边界
这是课程项目本地演示版本，使用固定演示用户林同学（ID=1），尚未实现真实注册登录、密码认证、权限控制、多人实时同步和生产部署安全配置。正式部署前需更换 SECRET_KEY，补充身份认证、授权、CSRF 防护及更完整的数据校验。
