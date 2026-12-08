---
name: xueqiu-draft
description: 把 Markdown 文章写进雪球草稿箱（mp.xueqiu.com 创作平台的长文草稿），只落草稿、不发布，作者到草稿箱检查后再手动发出。MUST USE 当用户说「发到雪球」「写进雪球草稿」「雪球先存草稿」「把这篇推到雪球」「同步到雪球」或要把公众号 / 博客稿件复用成雪球专栏长文时；也用于排查雪球草稿写入失败（登录失效 400016、图片上传失败、正文格式丢失）。NOT for：雪球行情与内容抓取（用 agent-reach 的 xueqiu 通道）、雪球短帖 / 讨论（本 skill 只走长文编辑器）、网页端模拟点击发布。
---

# 雪球草稿箱

雪球的长文写作在独立站点 `mp.xueqiu.com`（创作平台），跟 `www.xueqiu.com` 不是同一套页面。创作平台的编辑器会自动把内容存成草稿，保存动作走内部接口 `POST /xq/statuses/draft/save.json`，一次提交就能把整篇 Markdown 落进草稿箱。

**这个 skill 只做一件事：把稿子放进草稿箱。** 不点发布、不自动发表。原因有两个：雪球对自动化发布的风控比对写入草稿严得多（处罚手段含禁言、关号、禁止重新注册），而草稿只有本人可见，人工过一遍再发风险最低；另外发布前还要勾选 AI 生成内容标识、核对金融合规，这些判断该由人来做。

## 前置

依赖三个 Python 包，本机通常已有：

```bash
python3 -m pip install --user curl_cffi markdown playwright
```

`playwright` 只在登录时用，它借系统装的 Chrome（`channel="chrome"`），不需要下载 Chromium。

会话文件默认存 `~/.dev/private/social-agent/xueqiu-draft/session.json`（该目录不进 git、由 Syncthing 在两台机器间同步）。换位置用环境变量 `XUEQIU_SESSION`。

## 首次登录

```bash
python3 .pi/skills/xueqiu-draft/scripts/xq.py login
```

会弹出一个 Chrome 窗口，打开雪球创作平台。在里面扫码或账号密码登录，脚本检测到登录态后自动保存会话、关掉窗口。**这一步需要作者本人在场操作**，agent 代替不了。

检查会话是否还有效：

```bash
python3 .pi/skills/xueqiu-draft/scripts/xq.py whoami
```

## 写草稿

```bash
python3 .pi/skills/xueqiu-draft/scripts/xq.py push docs/articles/复利怎么算.md
```

输出 `草稿 ID` 与 `打开检查` 链接（`https://mp.xueqiu.com/write/draft/<id>`），把链接给用户去草稿箱核对。

常用参数：

| 参数 | 作用 |
|---|---|
| `--title "标题"` | 指定标题，优先级高于 front matter 与文末 h1 |
| `--cover 封面.png` | 上传封面图 |
| `--private` | 按私密可见保存（默认公开可见，但草稿本身仍是私有的） |
| `--dry-run` | 只做 Markdown → HTML 转换并打印，不联网，用来先看格式对不对 |
| `--json` | 输出结构化结果，便于脚本串联 |

标题取用顺序：`--title` → front matter 的 `title` → 正文首个 `# 一级标题` → 文件名。用前两者之一时正文的 h1 会保留成正文标题，用第三个时那一行会从正文里移除，避免标题重复。

front matter 支持三个键：

```markdown
---
title: 复利怎么算
private: true
cover: images/cover.png
---
```

图片可以直接写在 Markdown 里，相对路径按稿件所在目录解析，本地图和网络图都会被下载并传到雪球图床（`xqimg.imedao.com`），返回的地址替换回正文。已经是雪球图床的图跳过，不重复上传。

## 正文会被改写成什么样

雪球编辑器是 ProseMirror，只吃有限的一组标签，脚本在提交前做这几处转换：

- `h1`–`h6` 全部压成 `h4`（雪球正文的标题只有一级字号）
- `strong` → `b`，`em` → `i`
- 列表去掉 `ul` / `ol` 包装，`li` 变成段落（保留列表结构会破坏正文行距）
- `hr` 分隔线删掉
- 图片统一加 `class="ke_img"`

代码块（`pre`）与引用块（`blockquote`）**保留原样**，雪球编辑器对它们的支持未经实测；正文里有大段代码时，先用 `--dry-run` 看一眼，存完到草稿箱确认渲染正常，再决定要不要改成纯文本段落。

## 出问题怎么看

| 现象 | 原因 | 处理 |
|---|---|---|
| `400016` / 「请重新登录帐号」 | 会话过期（雪球 Cookie 有效期数周） | 重跑 `login` |
| `400` 且返回 HTML 或 403 | 撞上 WAF 或网络异常 | 稍等重试；持续失败就换网络环境 |
| 图片上传失败 | 图床接口拒绝（格式 / 体积） | 换 JPG / PNG，单图压到 5MB 以内 |
| 草稿存上了但排版乱 | 用了雪球不支持的标签 | 看 `references/api.md` 的格式对照表 |

`show <id>` 可以读回草稿内容核对；`delete <id>` 删除草稿。这两个接口的参数是实测所得，若返回结构变了以实际返回为准。

## 合规提醒（每次写完草稿都过一遍）

草稿箱只是落脚点，不改变雪球的合规要求：

- **导流**：正文、标题、图片里都不能有微信号、二维码、站外链接。雪球把「第三方平台链接」直接写进「站外联系方式」的举例，违规代价包括限时加私、禁言、关号。
- **AI 标注**：创作平台发布时有「本文包含 AI 生成内容」的创作声明选项，发布那一步勾上。草稿阶段不用管。
- **金融内容**：不许出现具体标的推荐、买卖点、收益承诺、账户盈亏截图。方法论、机制推导、回测方法可以写。

完整的红线清单与处罚烈度见项目 `AGENTS.md` 与 `.pi/skills/social-media/references/xueqiu.md`。

## 进一步的细节

接口参数、返回结构、认证方式、以及「这些接口是怎么确认存在的」，写在 `references/api.md`。要改脚本行为或排查接口层问题（而不是排版问题）时读它。
