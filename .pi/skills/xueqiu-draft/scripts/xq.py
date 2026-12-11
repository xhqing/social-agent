#!/usr/bin/env python3
"""把 Markdown 写进雪球草稿箱（mp.xueqiu.com 创作平台的长文草稿）。

只写草稿，不发布。发布由作者在 mp.xueqiu.com 的草稿箱里人工完成。

用法：
  python3 xq.py login                          # 打开 Chrome 登录雪球，保存会话
  python3 xq.py whoami                         # 检查会话是否还有效
  python3 xq.py push 稿件.md                    # 把 Markdown 存成草稿
  python3 xq.py push 稿件.md --dry-run          # 只转格式、打印 HTML，不联网
  python3 xq.py show <id>                      # 读取已有草稿
  python3 xq.py delete <id>                    # 删除草稿

雪球这套接口没有公开文档，是创作平台前端在用的内部接口；参数细节见
../references/api.md。
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

MP = "https://mp.xueqiu.com"
EDITOR_URL = MP + "/writeV2/"
URL_DRAFT_SAVE = MP + "/xq/statuses/draft/save.json"
URL_DRAFT_SHOW = MP + "/xq/statuses/draft/show.json"
URL_DRAFT_DELETE = MP + "/xq/statuses/draft/delete.json"
URL_PHOTO_UPLOAD = MP + "/xq/photo/upload.json"

UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131 Safari/537.36"
)
HEADERS = {
    "Origin": MP,
    "Referer": MP + "/",
    "User-Agent": UA,
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9",
}

DEFAULT_SESSION = Path.home() / ".dev/private/social-agent/xueqiu-draft/session.json"


# ---------------------------------------------------------------- 会话与客户端


def session_path() -> Path:
    return Path(os.environ.get("XUEQIU_SESSION") or DEFAULT_SESSION).expanduser()


def load_state(path: Path | None = None) -> dict:
    p = path or session_path()
    if not p.is_file():
        die(f"没有找到会话文件 {p}\n先跑一次：python3 {sys.argv[0]} login", code=2)
    return json.loads(p.read_text(encoding="utf-8"))


def make_client(state: dict | None = None):
    """带浏览器 TLS 指纹的会话。雪球在 mp.xueqiu.com 前面有 WAF，
    裸 requests 的指纹容易被挡，curl_cffi 走 Chrome 指纹更稳。"""
    try:
        from curl_cffi import requests as creq
    except ImportError:
        die("缺依赖 curl_cffi，安装：python3 -m pip install --user curl_cffi", code=2)

    s = creq.Session(impersonate="chrome")
    s.headers.update(HEADERS)
    for c in (state or {}).get("cookies", []):
        host = (c.get("domain") or "").lstrip(".")
        if host and "xueqiu.com" not in host:
            continue
        try:
            s.cookies.set(c["name"], c["value"], domain=c.get("domain") or "", path=c.get("path") or "/")
        except TypeError:
            s.cookies.set(c["name"], c["value"])
    return s


def die(msg: str, code: int = 1) -> None:
    print(msg, file=sys.stderr)
    sys.exit(code)


def parse_current_user(html: str) -> dict | None:
    """从创作平台页面里取出 window.UOM_CURRENTUSER.currentUser。"""
    m = re.search(r"window\.UOM_CURRENTUSER\s*=\s*", html)
    if not m:
        return None
    rest = html[m.end():]
    depth = 0
    for i, ch in enumerate(rest):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(rest[: i + 1]).get("currentUser") or None
                except json.JSONDecodeError:
                    return None
    return None


def check_login(s) -> dict:
    r = s.get(EDITOR_URL, timeout=30)
    if r.status_code >= 400:
        die(f"打不开创作平台（HTTP {r.status_code}），可能是网络或风控问题")
    user = parse_current_user(r.text)
    if not user or not user.get("id"):
        die("会话失效：创作平台没有返回登录用户。\n重新跑一次：python3 %s login" % sys.argv[0], code=3)
    return {"uid": str(user.get("id")), "name": user.get("screen_name") or ""}


def cmd_whoami(args) -> int:
    s = make_client(load_state())
    who = check_login(s)
    print(f"登录有效：{who['name']}（uid {who['uid']}）")
    if args.json:
        print(json.dumps(who, ensure_ascii=False))
    return 0


def cmd_login(args) -> int:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        die("缺依赖 playwright，安装：python3 -m pip install --user playwright", code=2)

    path = session_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    print("即将打开 Chrome。请在里面登录雪球（扫码或账号密码）。登录成功后脚本会自动保存会话。")
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=False)
        ctx = browser.new_context()
        page = ctx.new_page()
        page.goto(EDITOR_URL, wait_until="domcontentloaded", timeout=60000)
        deadline = time.time() + args.timeout
        user = None
        while time.time() < deadline:
            try:
                user = page.evaluate(
                    "() => { const u = window.UOM_CURRENTUSER;"
                    " return u && u.currentUser && u.currentUser.id ? u.currentUser : null }"
                )
            except Exception:
                user = None
            if user:
                break
            if "account/login" not in page.url:
                # 登录表单消失后页面可能还没重新渲染，刷新一次再读
                try:
                    page.reload(wait_until="domcontentloaded", timeout=30000)
                except Exception:
                    pass
            page.wait_for_timeout(2000)
        if not user:
            print("超时：没有检测到登录态，未保存会话。", file=sys.stderr)
            browser.close()
            return 1
        ctx.storage_state(path=str(path))
        browser.close()
    print(f"已保存会话：{path}")
    print(f"登录账号：{user.get('screen_name')}（uid {user.get('id')}）")
    return 0


# ---------------------------------------------------------------- Markdown → 雪球 HTML


def split_front_matter(text: str) -> tuple[dict, str]:
    """支持最简单的 YAML 头（title / private / cover），不引第三方依赖。"""
    meta: dict = {}
    if not text.startswith("---"):
        return meta, text
    end = text.find("\n---", 3)
    if end == -1:
        return meta, text
    block = text[3:end]
    body = text[end + 4:].lstrip("\n")
    for line in block.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, _, value = line.partition(":")
        meta[key.strip().lower()] = value.strip().strip("\"'")
    return meta, body


def render_html(md_text: str) -> str:
    """Markdown → 雪球编辑器能吃的 HTML。

    雪球编辑器是 ProseMirror，只保留 h4 标题、段落、b/i、链接、图片和代码块。
    标题级别一律压成 h4，粗体用 b、斜体用 i，列表拆成段落（保留列表的样式
    会破坏雪球正文的行距）。
    """
    import markdown as mdpkg

    md = mdpkg.Markdown(extensions=["extra", "sane_lists", "nl2br", "fenced_code"], output_format="html5")
    html = md.convert(md_text)

    html = re.sub(r"<h[1-6][^>]*>", "<h4>", html)
    html = html.replace("</h1>", "</h4>").replace("</h2>", "</h4>").replace("</h3>", "</h4>")
    html = html.replace("</h4>", "</h4>").replace("</h5>", "</h4>").replace("</h6>", "</h4>")
    html = re.sub(r"<strong[^>]*>", "<b>", html).replace("</strong>", "</b>")
    html = re.sub(r"<em[^>]*>", "<i>", html).replace("</em>", "</i>")
    # 列表去掉外层包装，li 变段落
    html = re.sub(r"</?(ul|ol)[^>]*>\s*", "", html)
    html = re.sub(r"<li[^>]*>", "<p>", html).replace("</li>", "</p>")
    # 分隔线雪球不支持
    html = re.sub(r"<hr[^>]*/?>\s*", "", html)
    # 图片统一带 ke_img（雪球正文图的样式类）
    html = re.sub(r"<img\b", '<img class="ke_img"', html)
    # 清理空段落与多余空行
    html = re.sub(r"<p>\s*</p>", "", html)
    html = re.sub(r"\n{3,}", "\n\n", html).strip()
    return html


def strip_leading_h1(md_text: str) -> tuple[str | None, str]:
    m = re.match(r"\s*#\s+(.+?)\s*\n", md_text)
    if not m:
        return None, md_text
    return m.group(1).strip(), md_text[m.end():]


# ---------------------------------------------------------------- 图片上传


def upload_photo(s, data: bytes, filename: str) -> str:
    mime = mimetypes.guess_type(filename)[0] or "image/jpeg"
    try:
        r = s.post(URL_PHOTO_UPLOAD, files={"file": (filename, data, mime)}, timeout=120)
    except NotImplementedError:
        # curl_cffi 0.13 起移除了 files=，改用 CurlMime 组 multipart
        from curl_cffi import CurlMime

        mp = CurlMime()
        mp.addpart(name="file", content_type=mime, filename=filename, data=data)
        r = s.post(URL_PHOTO_UPLOAD, multipart=mp, timeout=120)
    try:
        res = r.json()
    except Exception:
        die(f"图片上传返回的不是 JSON（HTTP {r.status_code}）：{r.text[:200]}")
    url, name = res.get("url"), res.get("filename")
    if not url or not name:
        die(f"图片上传失败：{json.dumps(res, ensure_ascii=False)[:200]}")
    if url.startswith("//"):
        url = "https:" + url
    return f"{url.rstrip('/')}/{name}"


def fetch_remote(src: str) -> tuple[bytes, str]:
    try:
        from curl_cffi import requests as creq
    except ImportError:
        die("缺依赖 curl_cffi，安装：python3 -m pip install --user curl_cffi", code=2)
    r = creq.get(src, impersonate="chrome", timeout=60)
    if r.status_code >= 400:
        die(f"正文图片下载失败（HTTP {r.status_code}）：{src}")
    name = Path(urlparse(src).path).name or "image.jpg"
    return r.content, name


def replace_images(s, html: str, base_dir: Path, log) -> str:
    """把正文里的图片逐个传到雪球图床，换成平台地址。

    跳过已经是雪球图床的地址（重复上传会得到一堆无用的副本）。
    """

    def one(match: re.Match) -> str:
        tag = match.group(0)
        m = re.search(r'src="([^"]+)"', tag)
        if not m:
            return tag
        src = m.group(1)
        host = urlparse(src).netloc
        if "imedao.com" in host or host.endswith("xueqiu.com"):
            return tag
        if src.startswith(("http://", "https://")):
            data, name = fetch_remote(src)
        else:
            # 只剥 Markdown 惯用的 "./" 前缀；../ 与绝对路径要按路径语义原样解析
            raw = src[2:] if src.startswith("./") else src
            local = Path(raw)
            if not local.is_absolute():
                local = base_dir / local
            local = local.resolve()
            if not local.is_file():
                die(f"找不到正文图片：{src}（相对路径按 {base_dir} 解析）")
            data, name = local.read_bytes(), local.name
        url = upload_photo(s, data, name)
        log(f"  图片 {src[:60]} → {url}")
        return tag.replace(m.group(0), f'src="{url}"')

    return re.sub(r"<img\b[^>]*>", one, html)


# ---------------------------------------------------------------- 命令


def cmd_push(args) -> int:
    md_path = Path(args.file).expanduser().resolve()
    if not md_path.is_file():
        die(f"找不到文件：{md_path}")

    macro_field = {}
    text = md_path.read_text(encoding="utf-8")
    meta, body = split_front_matter(text)

    h1, body_no_h1 = strip_leading_h1(body)
    title = args.title or meta.get("title") or h1 or md_path.stem
    if not title.strip():
        die("标题为空，用 --title 或 front matter 的 title 指定")
    if "\n" in title:
        die("标题必须是单行")
    if h1 and not (args.title or meta.get("title")):
        body = body_no_h1

    html = render_html(body)
    if not html.strip():
        die("正文为空")

    private = args.private or str(meta.get("private", "")).lower() in {"true", "yes", "1"}

    if args.dry_run:
        out = {"title": title, "private": private, "html": html, "chars": len(re.sub(r"<[^>]+>", "", html))}
        if args.json:
            print(json.dumps(out, ensure_ascii=False, indent=2))
        else:
            print(f"标题：{title}\n私密：{private}\n正文 {out['chars']} 字\n---- HTML ----\n{html}")
        return 0

    s = make_client(load_state())
    who = check_login(s)

    if args.verbose:
        print(f"登录账号：{who['name']}（uid {who['uid']}）", file=sys.stderr)

    html = replace_images(s, html, md_path.parent, lambda m: print(m, file=sys.stderr) if args.verbose else None)

    cover_url = ""
    cover = args.cover or meta.get("cover")
    if cover:
        cpath = Path(cover).expanduser()
        if not cpath.is_absolute():
            cpath = (md_path.parent / cpath).resolve()
        if not cpath.is_file():
            die(f"找不到封面图：{cpath}")
        cover_url = upload_photo(s, cpath.read_bytes(), cpath.name)
        if args.verbose:
            print(f"  封面 → {cover_url}", file=sys.stderr)

    form = {
        "text": html,
        "title": title,
        "cover_pic": cover_url,
        "flags": "false",
        "original_event": "",
        "status_id": "",
        "legal_user_visible": "false",
        "is_private": "true" if private else "false",
    }
    r = s.post(URL_DRAFT_SAVE, data=form, timeout=60)
    try:
        res = r.json()
    except Exception:
        die(f"保存草稿返回的不是 JSON（HTTP {r.status_code}）：{r.text[:300]}")

    draft_id = res.get("id")
    if not draft_id:
        hint = ""
        if str(res.get("code")) == "400016" or res.get("error_code") == "400016" or "重新登录" in str(res.get("error_description", "")):
            hint = "\n会话失效，重新跑一次 login。"
        die(f"保存失败：{json.dumps(res, ensure_ascii=False)[:300]}{hint}", code=4)

    result = {
        "success": True,
        "id": str(draft_id),
        "title": title,
        "private": private,
        "chars": len(re.sub(r"<[^>]+>", "", html)),
        "draft_url": f"{MP}/writeV2/draft/{draft_id}",
        "account": who,
    }
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"已存草稿：{title}")
        print(f"草稿 ID：{draft_id}   正文 {result['chars']} 字")
        print(f"打开检查：{result['draft_url']}")
    return 0


def cmd_show(args) -> int:
    s = make_client(load_state())
    check_login(s)
    # 实测是 GET（POST 返回 405 Method Not Allowed）；正文在 text 与 parsed_text 两个字段里
    r = s.get(URL_DRAFT_SHOW, params={"id": args.id}, timeout=30)
    try:
        print(json.dumps(r.json(), ensure_ascii=False, indent=2))
    except Exception:
        die(f"读取草稿返回的不是 JSON（HTTP {r.status_code}）：{r.text[:300]}")
    return 0


def cmd_delete(args) -> int:
    s = make_client(load_state())
    check_login(s)
    r = s.post(URL_DRAFT_DELETE, data={"id": args.id}, timeout=30)
    try:
        res = r.json()
    except Exception:
        die(f"删除返回的不是 JSON（HTTP {r.status_code}）：{r.text[:200]}")
    ok = res.get("success") in (True, "true") or str(res.get("code")) == "200" or res.get("id")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Markdown → 雪球草稿箱")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("login", help="打开 Chrome 登录雪球并保存会话")
    p.add_argument("--timeout", type=int, default=600, help="等待登录的秒数，默认 600")
    p.set_defaults(func=cmd_login)

    p = sub.add_parser("whoami", help="检查会话是否有效")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_whoami)

    p = sub.add_parser("push", help="把 Markdown 存成草稿")
    p.add_argument("file")
    p.add_argument("--title", help="标题，默认取 front matter 或首个 h1 或文件名")
    p.add_argument("--cover", help="封面图路径")
    p.add_argument("--private", action="store_true", help="按私密可见保存")
    p.add_argument("--dry-run", action="store_true", help="只转格式，不联网")
    p.add_argument("--json", action="store_true")
    p.add_argument("--verbose", action="store_true")
    p.set_defaults(func=cmd_push)

    p = sub.add_parser("show", help="读取草稿")
    p.add_argument("id")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("delete", help="删除草稿")
    p.add_argument("id")
    p.set_defaults(func=cmd_delete)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
