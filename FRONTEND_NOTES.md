# 3号成员前端成果：奶龙主题版

本分支是与另一套主题并列的候选方案，供小组选版与前后端联调。两套方案应择一合并；合并前由1号协调，2号确认接口字段。

## 运行

沿用主项目 README 的 Python 环境安装方法。首次运行自动生成本地演示数据库。

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python run.py
```

浏览器打开 http://127.0.0.1:5000/ 。该地址仅代表运行者自己的电脑，不是线上部署地址。

## 修改范围

- `app/templates/index.html`：首页重排，真实搭子与活动预览、快捷入口。
- `app/static/css/style.css`：奶黄与橘色、角色插画及贴纸气泡，响应式布局与可读性。
- `app/static/js/app.js`：表单校验、处理状态、防重复点击、删除确认、加载与重试、请求超时、旧请求保护、活动分类、首页更新、键盘弹窗操作。
- `app/static/images/nailong-campus.png`：内置 imagegen 生成的奶龙校园主题演绎插画。

后端、数据库结构、接口和匹配算法保持基础版本，便于与2号的后端改动合并。

## 验证

两套本地方案均已浏览器实测：课程保存及刷新、错误时间拦截、删除取消、活动发布、报名与取消、满员处理、分类与空状态、分类跳转、弹窗Escape及焦点恢复。测试数据已清理。

```sh
node frontend-interactions.cjs
```

16项前端自动检查覆盖校验、转义、错误响应、断线、超时、防重复点击和请求先后顺序。断线与超时使用模拟，不是生产网络测试。本检查不替代4号的正式功能测试及架构性能对比实验。

## 联调关注点

继续使用 `/api/dashboard`、`/api/courses`、`/api/matches`、`/api/events` 及报名接口。若2号修改匹配结果字段，需同步调整前端映射。当前固定演示用户 ID=1。

## 预览

![首页预览](frontend-preview.jpg)
