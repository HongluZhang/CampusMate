# 注册、昵称和头像前端联调说明

## 1. 注册

```http
POST /api/auth/register
Content-Type: multipart/form-data
```

表单字段：

| 字段 | 必填 | 规则 |
|---|---|---|
| `account` | 是 | 3～20位字母、数字或下划线，保存时转为小写 |
| `password` | 是 | 6～128位 |
| `nickname` | 是 | 1～30个字符 |
| `avatar` | 否 | PNG、JPEG、GIF或WebP，最大2MB |

前端示例：

```javascript
const data = new FormData(registerForm);
const response = await fetch('/api/auth/register', {
  method: 'POST',
  body: data,
  credentials: 'include'
});
const result = await response.json();
```

成功返回 `201`，并自动登录：

```json
{
  "message":"注册成功",
  "user":{
    "id":6,
    "account":"new_user",
    "name":"新奶娃",
    "nickname":"新奶娃",
    "avatar_url":"/api/avatars/随机文件名.png",
    "role":"校园用户"
  }
}
```

账号重复返回 `409`；其他校验失败返回 `400`。密码只保存安全哈希，响应中不会返回密码。

## 2. 登录界面改动

建议将页面切换为两个标签：

- 登录：继续调用 `POST /api/auth/login`。
- 注册：账号、密码、确认密码、昵称、头像选择与预览。

确认密码只在前端比较，不发送给后端。提交成功后后端已经建立登录 Cookie，可以直接进入系统。

## 3. 当前用户

```http
GET /api/auth/me
```

现在返回的 `user` 新增：

- `nickname`：显示昵称。
- `avatar_url`：未上传时为 `null`。
- `role`：普通注册账号为“校园用户”。

头像展示建议：有 `avatar_url` 时显示图片，否则显示昵称第一个字。

## 4. 修改昵称或头像

```http
PATCH /api/users/me
Content-Type: multipart/form-data
```

可只提交其中一个字段：

- `nickname`
- `avatar`

成功后返回更新后的完整 `user`。该接口必须登录。

## 5. 头像地址

后端返回的 `avatar_url` 可以直接放入：

```html
<img src="/api/avatars/随机文件名.png" alt="用户头像">
```

前端不要自行拼接文件名，也不要保存本地文件路径。

## 6. 部署说明

本课程版本将头像保存在服务器本地 `instance/avatars`。部署时必须为该目录配置持久化磁盘，否则平台重启后头像可能丢失。多服务器正式系统应改用对象存储，本次课堂演示无需实现。
