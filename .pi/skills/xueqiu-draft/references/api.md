# 雪球草稿接口参考

雪球没有公开的内容发布 API，也没有面向个人的开放平台（`open.xueqiu.com` 对自动请求返回 403，没有任何可用文档）。下面这些路径来自创作平台前端 bundle 里的接口清单，属于内部接口：能用，但没有契约，雪球改版时可能变。

## 一、站点分工

| 站点 | 用途 |
|---|---|
| `www.xueqiu.com` | 社区主站（时间线、个股讨论、专栏阅读） |
| `mp.xueqiu.com` | 创作平台（长文编辑器、草稿箱、发布、内容管理） |

长文草稿只在 `mp.xueqiu.com` 上写。`www.xueqiu.com` 的 `/statuses/*` 路径前面挡住了一层阿里云 WAF，直接请求会拿到挑战页面。

## 二、认证

用浏览器登录后 `.xueqiu.com` 域下的 Cookie，关键几个：

| Cookie | 作用 |
|---|---|
| `xq_a_token` | 主登录令牌 |
| `xq_id_token` / `xq_r_token` | 配套令牌 |
| `u` | 用户标识 |
| `device_id` / `smidV2` | 设备标识，缺失容易触发风控 |

请求头必须带：

```
Origin: https://mp.xueqiu.com
Referer: https://mp.xueqiu.com/
User-Agent: <真实 Chrome UA>
```

判断会话是否有效：`GET https://mp.xueqiu.com/writeV2/`，页面 HTML 里有 `window.UOM_CURRENTUSER = {...}`，其中 `currentUser.id` 是用户 ID、`screen_name` 是昵称。没有这个变量或返回登录页，就是掉登录了。

## 三、接口

### 3.1 保存草稿

```
POST https://mp.xueqiu.com/xq/statuses/draft/save.json
Content-Type: application/x-www-form-urlencoded
```

| 字段 | 值 | 说明 |
|---|---|---|
| `text` | HTML 字符串 | 正文，格式见第四节 |
| `title` | 标题 | 单行，不能带换行 |
| `cover_pic` | 封面图 URL 或空串 | 留空则用正文首图 |
| `flags` | `false` | 固定值 |
| `original_event` | 空串 | 固定值 |
| `status_id` | 空串 | 新建草稿留空 |
| `legal_user_visible` | `false` | 固定值 |
| `is_private` | `true` / `false` | 分享范围 |

成功返回 `{"id": <草稿ID>}`，草稿打开地址为 `https://mp.xueqiu.com/writeV2/draft/<id>`（`/write/draft/<id>` 会 302 到这里）。失败返回 `{"error_description": "...", "error_code": "400016"}`，400016 表示未登录或会话失效。

### 3.2 图片上传

```
POST https://mp.xueqiu.com/xq/photo/upload.json
Content-Type: multipart/form-data  字段名 file
```

返回 `{"url": "//xqimg.imedao.com/xxxx", "filename": "yyy.jpg"}`，拼成 `https://xqimg.imedao.com/xxxx/yyy.jpg` 就是正文里可用的地址。返回的 `url` 以 `//` 开头，补协议头。

### 3.3 读取草稿

```
GET https://mp.xueqiu.com/xq/statuses/draft/show.json?id=<草稿ID>
```

POST 到同一路径返回 405 Method Not Allowed，必须用 GET。返回草稿的 `title`、`text`、`parsed_text`、`cover_pic` 等字段；正文里图片在 `text` 与 `parsed_text` 两个字段中位置一致（2026-12-11 实测）。

### 3.4 删除草稿

```
POST https://mp.xueqiu.com/xq/statuses/draft/delete.json  参数 id
```

### 3.5 正式发布（本 skill 不调用，列出供排查）

```
POST https://mp.xueqiu.com/xq/statuses/update.json
```

参数（2026-12-11 从网页端发布请求实测）：`title`、`status`（正文 HTML）、`show_cover_pic`、`original`、`original_event_active`、`legal_user_visible`、`is_private`、`legal_user_state`、`ai_disclose`、`draft_id`、`allow_reward`、`session_token`。返回 `id`、`user_id`、`title`、`text`、`is_private`。

网页端提交的 `status` 里，图片位置与草稿一致（`<p><img class="ke_img" ...></p>` 夹在文字段落之间）。**但手机 App 发布会把图片全部收到文末**，那篇出现图片堆积的文章 `source` 就是 `Android`（详见 SKILL.md 的"发布必须在网页端"节）。

### 3.6 创作平台里其它已知路径

```
/xq/statuses/edit.json                 编辑已发布内容
/xq/statuses/ai_disclose/list.json     AI 生成内容声明选项
/xq/statuses/draft/*.json              草稿读写删
/xq/query/v1/search/long               内容管理列表（已发布）
```

## 四、正文格式

雪球编辑器是 ProseMirror，接受下面这些标签：

| 标签 | 说明 |
|---|---|
| `h4` | 唯一的标题级别，h1–h6 都会被编辑器压成它 |
| `p` | 段落 |
| `b` / `i` | 粗体 / 斜体（`strong`、`em` 也能进，但编辑器内部用 b/i） |
| `a` | 链接 |
| `img class="ke_img"` | 正文图 |
| `pre` / `code` | 代码块，支持情况随版本变化 |
| `blockquote` | 引用，同上 |

`ul` / `ol` / `li` 会破坏正文行距，脚本把它们拆成段落。`hr` 直接删掉。

图片用 `<p><img class="ke_img" src="..."></p>` 独占一段提交，位置在草稿、网页编辑器、网页端发布三个环节都能保留；图片统一排到文末只发生在手机 App 发布时。

## 五、这些接口是怎么确认存在的

2026-12-08 的探测记录，供日后复核：

1. 抓 `mp.xueqiu.com/writeV2/` 页面引用的 5 个 JS bundle（`assets.imedao.com/mpstatic/js/*`），提取 `/xq/` 路径，得到 `draft/save`、`draft/show`、`draft/delete`、`update`、`photo/upload` 等路径，以及「草稿箱」「长文草稿」「讨论草稿」「视频草稿」等界面文案。
2. 未登录探测：`POST /xq/zzz_not_exist_98765.json` 返回 `403 Forbidden`（Nginx 层拒绝），而 `POST /xq/statuses/draft/save.json` 返回 `400` + 应用层 JSON `{"error_code":"400016","error_uri":"/statuses/draft/save.json"}`。两者响应层不同，说明草稿接口是真实路由，不是拼路径都能命中。
3. 交叉核对三个独立开源实现，接口路径与参数一致：
   - `wechatsync/Wechatsync`（`packages/core/src/adapters/platforms/xueqiu.ts`）—— 声明 `capabilities: ['article', 'draft', 'image_upload']`，用 `draft/save.json` 写草稿，图片走 `photo/upload.json`
   - `dreammis/social-auto-upload`（`uploader/xueqiu_uploader/`）—— 走浏览器自动化填 `writeV2` 编辑器，等「已经保存至草稿」，发布时抓 `POST /xq/statuses/update.json`
   - `027xiguapi/code-box`、`loks666/blogSync` 等衍生实现，路径相同

## 六、风险

- **无文档、无承诺**：雪球改版随时可能改路径或加签名，脚本报错时先按第五节重新探测，不要反复重试。
- **风控**：高频写入、异常 IP、缺失设备 Cookie 都可能触发验证码或限流。一个账号一天写几篇草稿属于正常使用范围。
- **发布更危险**：雪球《社区规则》里的处理手段包括删除内容、限时加私、禁言、关闭账号、禁止重新注册。自动发布一旦被判定为营销自动化，代价是账号，所以本 skill 停在草稿。
- **Cookie 是凭证**：`session.json` 等于账号钥匙，只放不进 git 的私有目录，不要提交、不要贴进对话。
