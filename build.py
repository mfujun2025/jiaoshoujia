#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
脚手架.cn 站点构建脚本
=====================

复刻原站 https://www.jslqpk.com/ 的版式与信息架构，同时把仓库原有的 72 篇
脚手架施工方案文章整体迁入「新闻中心 → 行业新闻」。

目录结构
--------
    content/*.md          文章（YAML front matter + Markdown 正文）
    content/pages/*.md    静态页面正文（不进入资讯流）
    templates/*.html      页面模板，使用 {{TOKEN}} 占位
    static/               静态资源（css / js / images / standards）
    public/               构建产物，部署到 gh-pages 分支

关键约定
--------
1. 模板渲染使用 str.replace 逐个替换 {{TOKEN}}，不使用 str.format，
   避免 CSS / JSON-LD 里的花括号与占位符互相干扰。
2. 文章规范地址：/news/industry/<slug>/
   旧地址 /news/<slug>/ 与 /category/<slug>/ 会生成重定向存根，避免外链断链。
3. 站点信息架构来自 site.json，内容分类来自 categories.json，
   资料库来自 standards.json，脚本本身不硬编码栏目结构。

用法：python build.py
"""
import hashlib
import html as html_mod
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent
CONTENT_DIR = ROOT / "content"
PAGES_DIR = CONTENT_DIR / "pages"
TPL_DIR = ROOT / "templates"
STATIC_DIR = ROOT / "static"
PUBLIC_DIR = ROOT / "public"

SITE_URL = "https://xn--kpuo4jd6z.cn"
PAGE_SIZE = 12
NEWS_CH = "/news/industry/"
DYN_CH = "/news/dynamics/"

# 原站首页轮播：两帧均使用原站 ban1.jpg 背景 + ban1-tit.png 烤字标题图
# （原站 SuperSlide 需要至少两帧才能轮播，因此两帧内容相同）
SLIDES = [
    {"img": "/original/ban1.jpg", "tit": "/original/ban1-tit.png",
     "alt": "盘扣式脚手架 Disc-Lock Scaffolding 安全 经济 高效 美观 环保"},
    {"img": "/original/ban1.jpg", "tit": "/original/ban1-tit.png",
     "alt": "盘扣式脚手架 Disc-Lock Scaffolding 安全 经济 高效 美观 环保"},
]

# 首页业务卡兜底（原站「产品使用领域」抓取失败时使用）
BUSINESS = [
    ("过街天桥", "一家专业做脚手架的企业 为客户提供一站式服务", "/case/"),
    ("建筑厂房工程", "一家专业做脚手架的企业 为客户提供一站式服务", "/case/"),
    ("室内外装修工程", "一家专业做脚手架的企业 为客户提供一站式服务", "/case/"),
]


# ======================================================================
# 基础工具
# ======================================================================
def esc(s):
    """HTML 文本转义（属性值同样安全）。"""
    return html_mod.escape(str(s), quote=True)


def cn_len(s):
    """中文按字计、英文按词计的内容长度，用于估算阅读时长。"""
    s = re.sub(r"<[^>]+>", "", str(s))
    cn = len(re.findall(r"[\u4e00-\u9fa5]", s))
    en = len(re.findall(r"[A-Za-z]+", s))
    num = len(re.findall(r"\d+(?:\.\d+)?", s))
    return cn + en + num


def read_min(text):
    n = cn_len(text)
    return max(1, int(round(n / 400.0)))


def load_json(name):
    with open(ROOT / name, "r", encoding="utf-8") as f:
        return json.load(f)


# ======================================================================
# Markdown → HTML
# ======================================================================
def parse_front_matter(text):
    """拆出 front matter，返回 (meta dict, body str)。"""
    meta = {}
    body = text
    if text.lstrip().startswith("---"):
        parts = text.split("---", 2)
        if len(parts) >= 3:
            fm, body = parts[1], parts[2]
            for line in fm.strip().splitlines():
                if ":" not in line:
                    continue
                k, v = line.split(":", 1)
                k = k.strip()
                v = v.strip()
                if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
                    v = v[1:-1]
                meta[k] = v
    return meta, body.strip()


def _inline(text):
    """行内 markdown：**加粗** *斜体* `代码` [链接](url) ![图](url)。"""
    s = html_mod.escape(text, quote=False)
    s = re.sub(r"!\[(.*?)\]\((.*?)\)", r'<img src="\2" alt="\1" loading="lazy">', s)
    s = re.sub(r"\[(.*?)\]\((.*?)\)", r'<a href="\2">\1</a>', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", s)
    return s


def _anchor(text, used):
    base = re.sub(r"[^0-9A-Za-z\u4e00-\u9fa5]+", "-", text.strip().lower()).strip("-")
    if not base:
        base = "sec"
    name = base
    n = 1
    while name in used:
        n += 1
        name = "%s-%d" % (base, n)
    used.add(name)
    return name


def md_to_html(md):
    """Markdown 转 HTML，返回 (html, toc)。toc 为 [(level, text, anchor)]。"""
    lines = md.split("\n")
    out = []
    toc = []
    used = set()
    i = 0
    n = len(lines)

    def is_table_row(idx):
        return (
            idx + 1 < n
            and lines[idx].strip().startswith("|")
            and re.match(r"^\|[\s:\-|]+\|$", lines[idx + 1].strip()) is not None
        )

    while i < n:
        line = lines[i]
        s = line.strip()

        if s == "":
            i += 1
            continue

        # 代码块
        if s.startswith("```"):
            i += 1
            buf = []
            while i < n and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1
            out.append("<pre><code>%s</code></pre>" % esc("\n".join(buf)))
            continue

        # 表格
        if s.startswith("|") and is_table_row(i):
            head = [c.strip() for c in s.strip("|").split("|")]
            i += 2
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            t = ['<div class="table-scroll"><table><thead><tr>']
            t += ["<th>%s</th>" % esc(c) for c in head]
            t.append("</tr></thead><tbody>")
            for r in rows:
                t.append("<tr>")
                t += ["<td>%s</td>" % _inline(c) for c in r]
                t.append("</tr>")
            t.append("</tbody></table></div>")
            out.append("".join(t))
            continue

        # 标题
        m = re.match(r"^(#{1,4})\s+(.*)$", s)
        if m:
            lvl = len(m.group(1))
            txt = m.group(2).strip()
            aid = _anchor(txt, used)
            if lvl == 2:
                toc.append((lvl, txt, aid))
            # 一级标题降为 h2：页面标题已由模板提供 h1，正文不再重复占用 h1
            out.append('<h%d id="%s">%s</h%d>' % (max(lvl, 2), aid, _inline(txt), max(lvl, 2)))
            i += 1
            continue

        # 分隔线
        if re.match(r"^(-{3,}|\*{3,}|_{3,})$", s):
            out.append("<hr>")
            i += 1
            continue

        # 引用
        if s.startswith(">"):
            buf = []
            while i < n and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip().lstrip(">").strip())
                i += 1
            out.append("<blockquote><p>%s</p></blockquote>" % _inline(" ".join(buf)))
            continue

        # 列表
        if re.match(r"^\s*([-*+]|\d+\.)\s+", line):
            ordered = re.match(r"^\s*\d+\.\s+", line) is not None
            items = []
            while i < n and re.match(r"^\s*([-*+]|\d+\.)\s+", lines[i]):
                items.append(re.sub(r"^\s*([-*+]|\d+\.)\s+", "", lines[i]).strip())
                i += 1
            tag = "ol" if ordered else "ul"
            out.append("<%s>%s</%s>" % (
                tag,
                "".join("<li>%s</li>" % _inline(x) for x in items),
                tag,
            ))
            continue

        # 独立图片
        m = re.match(r"^!\[(.*?)\]\((.*?)\)$", s)
        if m:
            out.append(
                '<figure class="article-cover"><img src="%s" alt="%s" loading="lazy">'
                "<figcaption>%s</figcaption></figure>"
                % (m.group(2), esc(m.group(1)), esc(m.group(1)))
            )
            i += 1
            continue

        # 段落
        buf = []
        while i < n:
            t = lines[i].strip()
            if (
                t == ""
                or t.startswith("#")
                or t.startswith("```")
                or t.startswith(">")
                or re.match(r"^\s*([-*+]|\d+\.)\s+", lines[i])
                or (t.startswith("|") and is_table_row(i))
            ):
                break
            buf.append(t)
            i += 1
        para = " ".join(buf).strip()
        if para:
            out.append("<p>%s</p>" % _inline(para))

    return "\n".join(out), toc


# ======================================================================
# 内容载入
# ======================================================================
def load_posts():
    """读取 content/*.md，按日期倒序。"""
    posts = []
    for p in sorted(CONTENT_DIR.glob("*.md")):
        raw = p.read_text(encoding="utf-8")
        meta, body = parse_front_matter(raw)
        if not meta.get("title") or not meta.get("slug"):
            continue
        # 正文首个一级标题与 front matter 标题重复，去掉以免页面上出现两个标题
        body_lines = body.split("\n")
        if body_lines and body_lines[0].startswith("# "):
            if body_lines[0].lstrip("# ").strip() == meta.get("title", "").strip():
                body = "\n".join(body_lines[1:]).strip()
        html, toc = md_to_html(body)
        posts.append({
            "meta": meta,
            "title": meta.get("title", ""),
            "slug": meta.get("slug", p.stem),
            "category": meta.get("category", "rule"),
            "date": meta.get("date", "2026-01-01"),
            "author": meta.get("author", ""),
            "cover": meta.get("cover", ""),
            "thumb": meta.get("thumb", ""),
            "cover_alt": meta.get("cover_alt", ""),
            "cover_caption": meta.get("cover_caption", ""),
            "desc": meta.get("desc", ""),
            "keywords": meta.get("keywords", ""),
            "featured": meta.get("featured", "false").lower() == "true",
            "raw": body,
            "html": html,
            "toc": toc,
            "read_min": read_min(body),
        })
    posts.sort(key=lambda x: (x["date"], x["slug"]), reverse=True)
    return posts


def load_static_pages():
    """读取 content/pages/*.md。"""
    pages = {}
    if not PAGES_DIR.is_dir():
        return pages
    for p in sorted(PAGES_DIR.glob("*.md")):
        raw = p.read_text(encoding="utf-8")
        meta, body = parse_front_matter(raw)
        html, _ = md_to_html(body)
        pages[p.stem] = {
            "title": meta.get("title", ""),
            "html": html,
            "body": body,
            "toc": [],
        }
    return pages


# ======================================================================
# 原站（www.jslqpk.com）抓取内容
# ======================================================================
ORIGINAL_DIR = CONTENT_DIR.parent / "original_data"


def load_original():
    """读取原站抓取结果：栏目页 pages + 资讯文章 news。"""
    pages, news = {}, []
    p = ORIGINAL_DIR / "pages.json"
    if p.is_file():
        pages = json.loads(p.read_text(encoding="utf-8"))
    p = ORIGINAL_DIR / "news.json"
    if p.is_file():
        news = json.loads(p.read_text(encoding="utf-8"))
    return pages, news


def orig_img(local):
    """原站图片的本地化路径（原站素材统一放在 /original/ 下）。"""
    if not local:
        return ""
    return "/original/" + local.split("/")[-1]


def orig_body(html_text):
    """原站正文里的图片路径转成站内路径。"""
    if not html_text:
        return ""
    return re.sub(r'(/original_data/)(images/[^"\']+)',
                  lambda m: "/original/" + m.group(2).split("/")[-1], html_text)


def orig_news_item(a):
    """原站资讯文章 → 列表卡片结构。"""
    return {
        "title": a["title"],
        "url": a["url"],
        "date": a["date"],
        "desc": a["desc"],
        "thumb": orig_img(a.get("thumb_local")),
        "catname": a.get("channel_name", "资讯"),
        "keywords": "",
    }



# ======================================================================
# 渲染
# ======================================================================
_TPL_CACHE = {}


def tpl(name):
    if name not in _TPL_CACHE:
        _TPL_CACHE[name] = (TPL_DIR / name).read_text(encoding="utf-8")
    return _TPL_CACHE[name]


def render(name, **kw):
    out = tpl(name)
    for k, v in kw.items():
        out = out.replace("{{%s}}" % k, "" if v is None else str(v))
    return out


def asset_ver():
    """静态资源指纹，用于缓存击穿。"""
    h = hashlib.md5()
    for p in sorted(STATIC_DIR.rglob("*")):
        if p.is_file() and p.suffix in (".css", ".js"):
            h.update(p.read_bytes())
    return h.hexdigest()[:8]


def url(path):
    if not path.startswith("/"):
        path = "/" + path
    return SITE_URL + path


# 全站不出现原站公司名：所有可见文本（含标题、摘要、正文、meta、JSON-LD）统一替换为本站名
ORIGIN_NAME_REPLACEMENTS = [
    ("江苏联强钢构科技有限公司", "脚手架.cn"),
    ("江苏联强钢构", "脚手架.cn"),
    ("联强钢构", "脚手架.cn"),
    ("江苏联强", "脚手架.cn"),
    ("联强", "脚手架.cn"),
]


def debrand(text):
    """把原站公司名替换为本站名，按长度从长到短依次替换。"""
    for old, new in ORIGIN_NAME_REPLACEMENTS:
        text = text.replace(old, new)
    return text


def write(rel, text):
    """写入 public/ 下的相对路径。"""
    p = PUBLIC_DIR / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(debrand(text), encoding="utf-8")


# ======================================================================
# 导航与页脚
# ======================================================================
def nav_html(site, current):
    """复刻原站浮层导航：hover 下拉子菜单 + 当前项高亮。"""
    items = []
    for nav in site["nav"]:
        url_ = nav["url"]
        active = _is_current(url_, current)
        li_class = "onnav" if active else ""
        sub = ""
        if nav.get("children"):
            dds = []
            for c in nav["children"]:
                c_active = _is_current(c["url"], current)
                dds.append(
                    '<dd><a href="%s"%s>%s</a></dd>'
                    % (c["url"], ' style="color:#7fc4ff;"' if c_active else "", esc(c["label"]))
                )
            sub = '<dl class="navlist">%s</dl>' % "".join(dds)
        items.append(
            '<li class="navlis%s"><a href="%s">%s</a><p></p>%s</li>'
            % (" onnav" if active else "", url_, esc(nav["label"]), sub)
        )
    return "".join(items)


def _is_current(target, current):
    if not current:
        return False
    if target == "/":
        return current == "/"
    return current == target or current.startswith(target.rstrip("/") + "/")


def footer_menu_html(site):
    """页脚多栏菜单。"""
    out = []
    for nav in site["nav"]:
        children = nav.get("children") or []
        links = [nav] + children
        dds = "".join('<dd><a href="%s">%s</a></dd>' % (x["url"], esc(x["label"])) for x in links)
        out.append("<dl><dt>%s</dt>%s</dl>" % (esc(nav["label"]), dds))
    extra = site.get("footer_extra") or [
        {"label": "规范资料库", "url": "/standards/"},
        {"label": "站内搜索", "url": "/search/"},
        {"label": "站点地图", "url": "/sitemap/"},
    ]
    for x in extra:
        dds = '<dd><a href="%s">%s</a></dd>' % (x["url"], esc(x["label"]))
        out.append("<dl><dt>%s</dt>%s</dl>" % (esc(x["label"]), dds))
    return "".join(out)


# ======================================================================
# 页面外壳
# ======================================================================
def build_page(rel, *, title, description, keywords="", canonical_path=None,
               og_type="website", og_image="/skin/images/banner1.jpg",
               body_id="", head_extra="", body_extra="", nav_current="",
               content="", site=None):
    """组装完整 HTML 页面并写入 public/。"""
    site = site or SITE
    canonical = url(canonical_path if canonical_path is not None else rel_to_path(rel))
    full_title = title if "脚手架.cn" in title else "%s - 脚手架.cn" % title
    og_image_url = url(og_image)
    og_image_tag = (
        '<meta property="og:image" content="%s">\n'
        '<meta name="twitter:card" content="summary_large_image">\n'
        '<meta name="twitter:image" content="%s">' % (og_image_url, og_image_url)
    )
    body = render(
        "layout.html",
        TITLE=esc(full_title),
        DESCRIPTION=esc(description),
        KEYWORDS=esc(keywords),
        CANONICAL=esc(canonical),
        OG_TYPE=og_type,
        OG_IMAGE_TAG=og_image_tag,
        SITE_NAME=esc(site["name"]),
        HEAD_EXTRA=head_extra,
        BODY_ID=body_id,
        ASSET_VER=asset_ver(),
        NAV=nav_html(site, nav_current),
        CONTENT=content,
        FOOTER_MENU=footer_menu_html(site),
        YEAR=str(time.localtime().tm_year),
        BODY_EXTRA=body_extra,
    )
    write(rel, body)


def rel_to_path(rel):
    """public/ 相对路径 → 站点路径。"""
    p = "/" + rel.replace("\\", "/")
    if p.endswith("/index.html"):
        p = p[:-len("index.html")]
    return p


# ======================================================================
# 首页组件
# ======================================================================
def slides_html():
    lis = []
    for s in SLIDES:
        lis.append(
            '<li><a href="javascript:;"><img class="imgban" src="%s" alt=""></a>'
            '<div class="banimg"><img class="imgone" src="%s" alt="%s"></div></li>'
            % (s["img"], s["tit"], esc(s["alt"]))
        )
    dots = "".join("<li><i></i></li>" for _ in SLIDES)
    return "".join(lis), dots


def marquee_cards_html(cats, orig_home=None):
    """首页跑马灯：原站的五个产品（立杆/横杆/斜拉杆/可调上下托/钢踏板）。"""
    names = []
    for n in (orig_home or {}).get("marquee", []):
        if n not in names:
            names.append(n)
    names = names[:5] or ["立杆", "横杆", "斜拉杆", "可调上下托", "钢踏板"]
    hrefs = ["/products/pankou/", "/products/pankou/", "/products/pankou60/",
             "/products/peitao/", "/products/peitao/"]
    out = []
    for i, name in enumerate(names):
        out.append(
            '<li><div class="qyimg"><a href="%s"><img src="/original/a%d.jpg" alt="%s"></a></div>'
            '<div class="box"><div class="boxtit"><a href="%s">%s</a><p>原站产品展示</p></div>'
            '<div class="boxline"><a href="%s" class="more1" aria-label="查看%s"></a></div></div></li>'
            % (hrefs[i], i + 1, esc(name), hrefs[i], esc(name), hrefs[i], esc(name))
        )
    out.append(
        '<li><div class="qyimg"><a href="/standards/"><img src="/skin/images/ly6.jpg" alt="规范资料库"></a></div>'
        '<div class="box"><div class="boxtit"><a href="/standards/">规范资料库</a><p>现行标准与部委文件索引</p></div>'
        '<div class="boxline"><a href="/standards/" class="more1" aria-label="查看规范资料库"></a></div></div></li>'
    )
    return "".join(out)


def news_panel_html(items):
    """首页新闻中心面板（严格复刻原站 .news-panel 结构）。"""
    panels = []
    for it in items:
        thumb = it["thumb"]
        if thumb and not thumb.startswith("/"):
            thumb = "/images/" + thumb
        panels.append(
            '<div class="news-panel">'
            '<div class="thumbnail-custom">'
            '<div class="content" style="background-image:url(%s)"></div>'
            "</div>"
            '<div class="info">'
            '<div class="time"><i class="iconfont icon-clock"></i>%s</div>'
            '<a href="%s" title="%s" class="title">%s</a>'
            '<div class="text">%s</div>'
            '<a href="%s" class="btn-more-arrow">了解更多 <i class="iconfont icon-more-circle"></i></a>'
            "</div></div>"
            % (esc(thumb), esc(it["date"]), it["url"], esc(it["title"]),
               esc(it["title"]), esc(it["desc"]), it["url"])
        )
    return "".join(panels)


def business_cards_html(orig_home=None):
    """产品使用领域卡片（复刻原站 .business .card 结构）。"""
    cards = (orig_home or {}).get("business") or []
    if not cards:
        cards = [{"title": n, "copy": c, "url": h} for n, c, h in BUSINESS]
    out = []
    for c in cards:
        out.append(
            '<div class="card"><div class="content">'
            '<h2 class="title">%s</h2><p class="copy">%s</p>'
            '<a href="%s"><button class="btn" type="button">查看详情</button></a>'
            "</div></div>" % (esc(c["title"]), esc(c.get("copy", "")), c.get("url") or "/case/")
        )
    return "".join(out)


def archive_groups(posts):
    """按发布月份把文章分组。

    文章只按发布时间归档，不再按内容分类拆分——这是「不做分类」的结构基础。
    """
    groups = {}
    for p in posts:
        groups.setdefault(p["date"][:7], []).append(p)
    return [(ym, groups[ym]) for ym in sorted(groups, reverse=True)]


def archive_chips_html(posts):
    """归档索引（按月跳转），取代原来的「分类」筛选条。

    锚点定义在新闻中心 hub 的「全部文章一览」里，这里用绝对路径带过去。
    """
    chips = []
    for ym, items in archive_groups(posts):
        chips.append('<a class="chip" href="/news/#archive-%s">%s 年 %s 月（%d）</a>'
                     % (ym, ym[:4], str(int(ym[5:7])), len(items)))
    return "".join(chips)


def news_archive_html(posts):
    """新闻中心 hub 的「全部文章一览」：按月分组，全部文章在同一页看得全。"""
    out = []
    for ym, items in archive_groups(posts):
        rows = "".join(
            '<li><span class="arc-date">%s</span>'
            '<a href="%s">%s</a></li>'
            % (esc(p["date"]), p.get("url") or (NEWS_CH + p["slug"] + "/"), esc(p["title"]))
            for p in items
        )
        out.append(
            '<details class="archive-group" id="archive-%s" open>'
            '<summary><span class="arc-ym">%s 年 %s 月</span>'
            '<span class="arc-count">%d 篇</span></summary>'
            '<ul class="archive-list">%s</ul></details>'
            % (ym, ym[:4], str(int(ym[5:7])), len(items), rows)
        )
    return "".join(out)


def news_list_html(items):
    """复刻原站 .NewsList：左图 + 日期 + 标题 + 摘要。"""
    out = []
    for it in items:
        thumb = it["thumb"]
        if thumb and not thumb.startswith("/"):
            thumb = "/images/" + thumb
        out.append(
            "<li>"
            '<div class="img Scale-img"><a href="%s"><img src="%s" alt="%s" loading="lazy"></a></div>'
            '<div class="date">%s<a href="%s" class="more"></a></div>'
            '<div class="tit"><a href="%s">%s</a></div>'
            '<p class="p">%s</p>'
            "</li>"
            % (it["url"], esc(thumb), esc(it["title"]), esc(it["date"]),
               it["url"], it["url"], esc(it["title"]), esc(it["desc"]))
        )
    return "".join(out)


def card_grid_html(items):
    """卡片网格（站内检索结果）。卡片角标只标「资讯」，不再暴露内容分类。"""
    out = []
    for it in items:
        out.append(
            '<a class="card" href="%s">'
            '<span class="card-thumb"><img src="/images/%s" alt="%s" loading="lazy"></span>'
            '<div class="card-top"><span class="card-tag">%s</span>'
            '<span class="card-date">%s</span></div>'
            "<h3>%s</h3><p>%s</p>"
            '<div class="card-foot"><span>关键词：%s</span>'
            '<span class="card-more">阅读全文 →</span></div></a>'
            % (it["url"], it["thumb"], esc(it["title"]), esc(it.get("tag", "资讯")),
               esc(it["date"]), esc(it["title"]), esc(it["desc"]), esc(it.get("keywords", "")))
        )
    return "".join(out)


def pager_html(base_path, current, total):
    """复刻原站 .Pages 分页。"""
    if total <= 1:
        return ""
    page_url = lambda p: (base_path if p == 1 else "%spage/%d/" % (base_path, p))
    parts = ['<div class="Pages">']
    if current > 1:
        parts.append('<span class="p_page"><a class="a_prev" href="%s" aria-label="上一页">‹</a></span>' % page_url(current - 1))
    else:
        parts.append('<span class="p_page"><span class="a_prev">‹</span></span>')
    for p in range(1, total + 1):
        cls = "a_cur" if p == current else ""
        parts.append('<span class="num"><a class="%s" href="%s">%d</a></span>' % (cls, page_url(p), p))
    if current < total:
        parts.append('<span class="p_page"><a class="a_next" href="%s" aria-label="下一页">›</a></span>' % page_url(current + 1))
    else:
        parts.append('<span class="p_page"><span class="a_next">›</span></span>')
    parts.append("</div>")
    return "".join(parts)


# ======================================================================
# 内页外壳
# ======================================================================
def side_menu_html(items, current):
    out = []
    for label, href in items:
        active = _is_current(href, current)
        out.append(
            '<li class="%s"><i></i><a href="%s">%s</a></li>'
            % ("links" if active else "", href, esc(label))
        )
    return "".join(out)


def breadcrumb_html(items):
    out = []
    for i, (label, href) in enumerate(items):
        last = i == len(items) - 1
        if last:
            out.append('<span class="cur">%s</span>' % esc(label))
        else:
            out.append('<a href="%s">%s</a> &gt; ' % (href, esc(label)))
    return "".join(out)


def inner_page(*, banner, page_title, page_title_en, crumbs, side_items,
               current, content, page_desc="", page_keywords="",
               og_image=None, body_extra=""):
    """组装 inner.html 外壳（横幅 + 面包屑 + 左栏目 + 右正文）。"""
    return render(
        "inner.html",
        BANNER=banner,
        PAGE_TITLE=esc(page_title),
        PAGE_TITLE_EN=esc(page_title_en),
        BREADCRUMB=breadcrumb_html(crumbs),
        SIDE_MENU=side_menu_html(side_items, current),
        CONTENT=content,
    )


# ======================================================================
# 栏目定义
# ======================================================================
ABOUT_MENU = [
    ("企业简介", "/about/profile/"),
    ("企业荣誉", "/about/honor/"),
    ("企业视频", "/about/vod/"),
    ("厂区一览", "/about/factory/"),
]

NEWS_MENU = [
    ("公司动态", DYN_CH),
    ("行业新闻", NEWS_CH),
]

# 原站产品线（照搬 www.jslqpk.com 的产品展示结构）
ORIGIN_PRODUCTS = [
    ("盘扣48系列", "/products/pankou/", "products_pankou"),
    ("盘扣60系列", "/products/pankou60/", "products_pankou60"),
    ("配套产品", "/products/peitao/", "products_peitao"),
    ("盘扣附件", "/products/peijian/", "products_peijian"),
]


def products_menu(cats=None):
    return [(label, url) for label, url, _ in ORIGIN_PRODUCTS]


def topics_menu(cats):
    return [(cats["items"][s]["name"], "/topics/%s/" % s) for s in cats["order"]]


# ======================================================================
# 各类页面
# ======================================================================
def build_home(site, cats, posts, pages, orig):
    oh = (orig.get("home", {}) or {}).get("home", {})
    lis, dots = slides_html()

    # 原站首页的 3 条新闻（缩略图已本地化）
    orig_news_items = []
    for n in oh.get("news", []):
        thumb = orig_img(n.get("thumb_local"))
        if not thumb:
            thumb = "/skin/images/ly%d.jpg" % (len(orig_news_items) % 3 + 1)
        orig_news_items.append({
            "title": n["title"],
            "url": n.get("url") or NEWS_CH,
            "date": n.get("date", ""),
            "desc": n.get("desc", ""),
            "thumb": thumb,
        })
    # 链接改指向站内对应文章
    for it in orig_news_items:
        m = re.search(r"/news/(dynamics|industry)/(\d+)\.html", it["url"])
        if m:
            it["url"] = "/news/%s/%s.html" % (m.group(1), m.group(2))

    company_links = oh.get("company_links") or [
        {"text": "企业简介", "url": "/about/profile/"},
        {"text": "企业荣誉", "url": "/about/honor/"},
        {"text": "企业视频", "url": "/about/vod/"},
        {"text": "厂区一览", "url": "/about/factory/"},
    ]
    # 原站按钮文案自带一个「+」（视觉上是箭头），统一规整成「文案 +」，别叠成「+ +」
    cb = "".join(
        '<div class="cb-item"><a href="%s">%s +</a></div>'
        % (c.get("url") or "/about/",
           esc(c.get("text", "").strip().rstrip("+").strip()))
        for c in company_links
    )
    company_text = oh.get("company_text") or ""
    if not company_text:
        company_text = (
            "脚手架.cn 收录 %d 篇脚手架施工方案文章，涵盖规范标准、专项方案编制、"
            "架体选型、安全验收与事故案例复盘，按发布时间倒序统一放在新闻中心。"
            % len(posts)
        )
    else:
        # 原站公司简介段落照搬，但标明出处 —— 不能让读者误以为这是本站主体介绍
        company_text = ("以下为原站「关于我们」栏目的原文介绍，"
                        "原企业名已统一替换为脚手架.cn：\n" + company_text)

    body = render(
        "home.html",
        SLIDE_DOTS=dots,
        SLIDES=lis,
        PRODUCT_CARDS=marquee_cards_html(cats, oh),
        NEWS_PANELS=news_panel_html(orig_news_items),
        BUSINESS_CARDS=business_cards_html(oh),
        ABOUT_TEXT=esc(company_text),
        ABOUT_TITLE=esc("公司简介"),
        ABOUT_BUTTONS=cb,
    )
    ld = json.dumps({
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": site["name"],
        "alternateName": site["domain_unicode"],
        "url": SITE_URL,
        "description": site["description"],
        "inLanguage": "zh-CN",
        "publisher": {
            "@type": "Organization",
            "name": site["name"],
            "url": SITE_URL,
        },
    }, ensure_ascii=False, indent=2)
    build_page(
        "index.html",
        title=site["name"] + " - " + site["tagline"],
        description=site["description"],
        keywords=site["keywords"],
        canonical_path="/",
        body_id="index",
        head_extra='<script type="application/ld+json">%s</script>' % ld,
        content=body,
        site=site,
    )


def post_item(p, cats):
    catname = cats["items"].get(p["category"], {}).get("name", "资讯")
    return {
        "title": p["title"],
        "url": NEWS_CH + p["slug"] + "/",
        "date": p["date"],
        "desc": p["desc"],
        "thumb": p["thumb"] or p["cover"] or "37ling-jiaoshoujia-mengkan-thumb.jpg",
        "catname": catname,
        "keywords": p["keywords"],
    }


def dynamics_items(posts):
    """公司动态：站点自身的更新动作（取最新几篇文章的上线记录）。"""
    out = []
    for p in posts[:4]:
        out.append({
            "title": "新增专题：%s" % p["title"][:26],
            "url": NEWS_CH + p["slug"] + "/",
            "date": p["date"],
            "desc": "本站新增一篇%s，归入行业新闻栏目，附依据文件与适用前提说明。" % p["desc"][:34],
            "thumb": p["thumb"] or p["cover"] or "37ling-jiaoshoujia-mengkan-thumb.jpg",
        })
    return out


def standards_items(cats):
    return [
        {"title": "GB 55023-2022 施工脚手架通用规范",
         "url": "/standards/", "date": "2026-09-15",
         "desc": "脚手架第一依据，覆盖材料构配件、设计、搭设、使用、拆除、检查验收全过程。",
         "thumb": "gb55023-2022-general-code-thumb.jpg"},
        {"title": "住建部令第 37 号 危险性较大的分部分项工程安全管理规定",
         "url": "/standards/", "date": "2026-09-15",
         "desc": "危大工程范围与专项方案的法定依据，配套建办质〔2018〕31 号文附件。",
         "thumb": "37ling-jiaoshoujia-mengkan-thumb.jpg"},
        {"title": "JGJ 59-2011 建筑施工安全检查标准",
         "url": "/standards/", "date": "2026-09-15",
         "desc": "JGJ 59-2011 评分表与检查要点，配套 2024 版实施细则的落地口径。",
         "thumb": "jgj59-jiaoshoujia-pingfen-biao-thumb.jpg"},
    ]


def build_about(site, cats, posts, pages, orig):
    """关于我们：hub + 四个子页（正文取自原站抓取内容）。"""
    intro = pages.get("about-profile", {}).get("html", "")
    op = orig.get("about_profile", {})

    # /about/ 汇总页
    cards = []
    for label, href in ABOUT_MENU:
        cards.append(
            '<a class="card" href="%s"><div class="card-top"><span class="card-tag">%s</span></div>'
            "<h3>%s</h3><p>%s</p>"
            '<div class="card-foot"><span>脚手架.cn</span>'
            '<span class="card-more">进入 →</span></div></a>'
            % (href, esc(label), esc(label), esc(ABOUT_DESC[href]))
        )
    # 主体先用原站 /about/ 的正文（企业简介 + 2 张实拍图），
    # 本站说明放到后面，避免栏目首页读起来像本站说明文档。
    origin_body = orig_body(orig.get("about_profile", {}).get("body", ""))
    content = (
        '<div class="Titleinfo"><h1 class="tit">关于我们</h1>'
        '<div class="date"><i>原站内容</i></div></div>'
        '<div class="SinglePage">%s</div>'
        '<div class="archive-note">以上为原站（www.jslqpk.com）「关于我们」栏目内容原文，'
        '原企业名已统一替换为脚手架.cn；本站为独立的脚手架施工方案资讯站。</div>'
        '<div class="std-h2">关于脚手架.cn</div>'
        '<div class="SinglePage">%s</div>'
        '<div class="std-h2">子栏目</div><div class="card-grid">%s</div>'
        % (origin_body, intro, "".join(cards))
    )
    body = inner_page(
        banner="/original/pan-about.jpg",
        page_title="关于我们",
        page_title_en="ABOUT US",
        crumbs=[("网站首页", "/"), ("关于我们", "/about/")],
        side_items=ABOUT_MENU,
        current="/about/",
        content=content,
    )
    build_page(
        "about/index.html",
        title="关于我们 - 脚手架.cn",
        description="脚手架.cn 站点简介、收录与荣誉、更新记录与站点全景。",
        keywords="脚手架.cn 简介,脚手架施工方案资讯站,站点说明",
        canonical_path="/about/",
        nav_current="/about/",
        body_id="about",
        content=body,
        site=site,
    )

    # 子页：正文优先用原站抓取内容，原站没有的栏目则给出本站说明
    sub_meta = [
        ("profile", "企业简介", "COMPANY PROFILE", "about_profile"),
        ("honor", "企业荣誉", "ENTERPRISE HONOR", "about_honor"),
        ("vod", "企业视频", "CORPORATE VIDEO", "about_vod"),
        ("factory", "厂区一览", "FACTORY PICTURE", "about_factory"),
    ]
    for slug, label, en, okey in sub_meta:
        ob = orig.get(okey, {})
        ob_html = orig_body(ob.get("body", ""))
        ob_text = ob.get("text", "")
        if slug == "profile":
            site_note = (
                '<div class="std-h2">关于脚手架.cn</div>'
                '<div class="SinglePage">%s</div>'
                '<div class="archive-note">上方企业简介为原站（www.jslqpk.com）公开内容原文，'
                '原企业名已统一替换为脚手架.cn；本站为独立的脚手架施工方案资讯站，'
                '文章版权与责任归属请见<a href="/contact/">联系我们</a>。</div>'
                % pages.get("about-profile", {}).get("html", "")
            )
        elif slug == "honor":
            site_note = (
                '<div class="std-h2">本站收录说明</div>'
                '<div class="SinglePage">%s</div>'
                % pages.get("about-honor", {}).get("html", "")
            )
        elif slug == "vod":
            site_note = (
                '<div class="std-h2">按月汇总</div>%s'
                % changelog_html(posts)
            )
        else:
            site_note = (
                '<div class="std-h2">站点全景</div>'
                '<div class="SinglePage">%s</div>'
                % pages.get("about-factory", {}).get("html", "")
            )
        if ob_text.strip() and "暂无任何新增信息" not in ob_text:
            content = (
                '<div class="Titleinfo"><h1 class="tit">%s</h1>'
                '<div class="date"><i>原站内容</i></div></div>'
                '<div class="SinglePage">%s</div>%s'
                % (esc(label), ob_html, site_note)
            )
        else:
            content = (
                '<div class="Titleinfo"><h1 class="tit">%s</h1>'
                '<div class="date"><i>原站该栏目暂无新增信息</i></div></div>'
                '<div class="SinglePage"><p>%s</p></div>%s'
                % (esc(label), esc(ob_text or "此栏目暂无任何新增信息"), site_note)
            )
        body = inner_page(
            banner="/original/pan-about.jpg",
            page_title=label,
            page_title_en=en,
            crumbs=[("网站首页", "/"), ("关于我们", "/about/"), (label, "")],
            side_items=ABOUT_MENU,
            current="/about/%s/" % slug,
            content=content,
        )
        build_page(
            "about/%s/index.html" % slug,
            title="%s - 脚手架.cn" % label,
            description=ABOUT_DESC["/about/%s/" % slug],
            keywords="%s,脚手架.cn,盘扣式脚手架" % label,
            canonical_path="/about/%s/" % slug,
            nav_current="/about/",
            body_id="about",
            content=body,
            site=site,
        )


ABOUT_DESC = {
    "/about/profile/": "原站企业简介原文，以及脚手架.cn 的站点定位说明。",
    "/about/honor/": "原站企业荣誉栏目说明与本站收录口径。",
    "/about/vod/": "原站企业视频栏目说明与本站按月更新的内容记录。",
    "/about/factory/": "原站厂区一览栏目说明与本站信息架构说明。",
}


def changelog_html(posts):
    """按月汇总文章上线情况。"""
    buckets = {}
    for p in posts:
        buckets.setdefault(p["date"][:7], []).append(p)
    months = sorted(buckets.keys(), reverse=True)
    out = ['<div class="std-h2">按月汇总</div><div class="table-scroll"><table><thead><tr>'
           "<th>月份</th><th>新增篇数</th><th>涉及板块</th></tr></thead><tbody>"]
    for m in months:
        items = buckets[m]
        cates = sorted(set(x["category"] for x in items))
        names = "、".join(CAT_NAMES.get(c, c) for c in cates)
        out.append("<tr><td>%s</td><td>%d</td><td>%s</td></tr>" % (m, len(items), esc(names)))
    out.append("</tbody></table></div>")
    return "".join(out)


CAT_NAMES = {
    "rule": "规范与政策",
    "scheme": "专项方案",
    "type": "架体类型",
    "safe": "安全与验收",
    "case": "事故案例",
}


def build_products(site, cats, posts, pages, orig):
    """产品展示：hub + 原站的四条产品线。

    产品线页面（盘扣48系列 / 盘扣60系列 / 配套产品 / 盘扣附件）整体照搬
    原站 www.jslqpk.com 的产品结构与图片；五个技术专题另置于 /topics/。
    """
    menu = products_menu(cats)

    # hub
    cards = []
    for label, path, key in ORIGIN_PRODUCTS:
        ob = orig.get(key, {})
        cover = ""
        gallery = ob.get("gallery") or []
        if gallery:
            cover = orig_img(gallery[0].get("local"))
        items = ob.get("items") or []
        if not cover and items:
            cover = orig_img(items[0].get("img_local"))
        cards.append(
            '<a class="card" href="%s">'
            '<span class="card-thumb"><img src="%s" alt="%s" loading="lazy"></span>'
            '<div class="card-top"><span class="card-tag">%s</span>'
            '<span class="card-date">原站产品</span></div>'
            "<h3>%s</h3><p>%s</p>"
            '<div class="card-foot"><span>脚手架.cn</span>'
            '<span class="card-more">进入产品 →</span></div></a>'
            % (path, cover or "/skin/images/ly%d.jpg" % (ORIGIN_PRODUCTS.index((label, path, key)) + 1),
               esc(label), esc(label), esc(label),
               esc(ob.get("title", label)))
        )
    topic_cards = []
    for slug in cats["order"]:
        c = cats["items"][slug]
        topic_cards.append(
            '<a class="card" href="/topics/%s/">'
            '<span class="card-thumb"><img src="/skin/images/ly%d.jpg" alt="%s" loading="lazy"></span>'
            '<div class="card-top"><span class="card-tag">技术专题</span>'
            '<span class="card-date">主题介绍</span></div>'
            "<h3>%s</h3><p>%s</p>"
            '<div class="card-foot"><span>脚手架.cn</span>'
            '<span class="card-more">进入专题 →</span></div></a>'
            % (slug, cats["order"].index(slug) + 1, esc(c["name"]),
               esc(c["name"]), esc(c["desc"]))
        )
    # 主体先用原站 /products/ 的正文（标题 + 4 张产品大图），
    # 本站产品线与专题地图后置，避免栏目首页读起来像本站说明文档。
    op = orig.get("products", {})
    origin_body = orig_body(op.get("body", ""))
    content = (
        '<div class="Titleinfo"><h1 class="tit">%s</h1>'
        '<div class="date"><i>原站内容</i></div></div>'
        '<div class="SinglePage">%s</div>'
        '<div class="archive-note">以上为原站（www.jslqpk.com）「产品展示」栏目内容原文，'
        '用于对照盘扣式脚手架的构配件形态；本站为资讯站，不从事产品销售与租赁。</div>'
        '<div class="std-h2">关于本页</div>'
        '<div class="SinglePage">%s</div>'
        '<div class="std-h2">产品线</div><div class="card-grid">%s</div>'
        '<div class="std-h2">技术专题</div>'
        '<div class="archive-note">下列五个专题说明本站文章的主题划分口径，'
        '文章正文全部收在<a href="%s">新闻中心</a>。</div>'
        '<div class="card-grid">%s</div>'
        % (esc(op.get("title") or "产品展示"), origin_body,
           pages.get("products-index", {}).get("html", ""), "".join(cards),
           NEWS_CH, "".join(topic_cards))
    )
    body = inner_page(
        banner="/original/pan-pro.jpg",
        page_title="产品展示",
        page_title_en="PRODUCTS",
        crumbs=[("网站首页", "/"), ("产品展示", "/products/")],
        side_items=menu,
        current="/products/",
        content=content,
    )
    build_page(
        "products/index.html",
        title="产品展示 - 脚手架.cn",
        description="盘扣48系列、盘扣60系列、配套产品与盘扣附件四条产品线，内容与图片取自原站 www.jslqpk.com。",
        keywords="盘扣式脚手架,盘扣48系列,盘扣60系列,盘扣附件,配套产品",
        canonical_path="/products/",
        nav_current="/products/",
        body_id="products",
        content=body,
        site=site,
    )

    # 四条产品线
    for label, path, key in ORIGIN_PRODUCTS:
        ob = orig.get(key, {})
        slug = path.strip("/").split("/")[-1]
        gallery = ob.get("gallery") or []
        gal_html = ""
        if gallery:
            imgs = "".join(
                '<img src="%s" alt="%s" loading="lazy">' % (orig_img(g["local"]), esc(label))
                for g in gallery if g.get("local"))
            gal_html = ('<div class="std-h2">产品图</div>'
                        '<div class="prod-gallery">%s</div>' % imgs)
        spec = ob.get("spec_rows") or []
        spec_html = ""
        if spec:
            head = spec[0]
            rows = spec[1:] if len(spec) > 1 else spec
            spec_html = (
                '<div class="std-h2">规格参数</div><div class="table-scroll"><table><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>'
                % ("".join("<th>%s</th>" % esc(x) for x in head),
                   "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % esc(x) for x in r)
                           for r in rows))
            )
        items = ob.get("items") or []
        item_html = ""
        if items:
            cards2 = []
            for it in items:
                # 原站的配件详情链接（/products/zhutibujian/<id>.html）线上已 404，
                # 因此保留图片与名称、不再挂失效链接。
                cards2.append(
                    '<div class="card prod-item">'
                    '<span class="card-thumb"><img src="%s" alt="%s" loading="lazy"></span>'
                    '<div class="card-top"><span class="card-tag">%s</span></div>'
                    "<h3>%s</h3></div>"
                    % (orig_img(it.get("img_local")) or "/skin/images/ly1.jpg",
                       esc(it.get("alt") or it.get("name")), esc(it.get("name")),
                       esc(it.get("name")))
                )
            item_html = ('<div class="std-h2">产品清单（%d 项）</div>'
                         '<div class="card-grid">%s</div>' % (len(items), "".join(cards2)))
        small = ob.get("small_text", "")
        small_html = ""
        if small and "机器特点" in small:
            small_html = ('<div class="std-h2">%s</div>'
                          '<div class="SinglePage"><p>%s</p></div>'
                          % (esc(small.split("：")[0]), esc(small)))
        pbody = render(
            "product.html",
            TITLE=esc(ob.get("title") or label),
            SUBTITLE=esc("原站产品线 · %s" % label),
            MAIN_IMG="",
            SMALL_TEXT=small_html,
            SPEC_TABLE=spec_html,
            ITEMS=gal_html + item_html,
        )
        body = inner_page(
            banner="/original/pan-pro.jpg",
            page_title=label,
            page_title_en="PRODUCTS",
            crumbs=[("网站首页", "/"), ("产品展示", "/products/"), (label, "")],
            side_items=menu,
            current=path,
            content=pbody,
        )
        build_page(
            "products/%s/index.html" % slug,
            title="%s - 产品展示 - 脚手架.cn" % label,
            description="%s：%s" % (label, ob.get("title") or label),
            keywords="%s,盘扣式脚手架,脚手架产品" % label,
            canonical_path=path,
            nav_current="/products/",
            body_id="products",
            content=body,
            site=site,
        )

    # 技术专题（原五个介绍页迁到 /topics/）
    build_topics(site, cats, posts, pages)


def build_topics(site, cats, posts, pages):
    """技术专题：五个主题介绍页，不承担文章分类容器的角色。"""
    menu = topics_menu(cats)
    cards = []
    for slug in cats["order"]:
        c = cats["items"][slug]
        cards.append(
            '<a class="card" href="/topics/%s/">'
            '<span class="card-thumb"><img src="/skin/images/ly%d.jpg" alt="%s" loading="lazy"></span>'
            '<div class="card-top"><span class="card-tag">技术专题</span>'
            '<span class="card-date">主题介绍</span></div>'
            "<h3>%s</h3><p>%s</p>"
            '<div class="card-foot"><span>脚手架.cn</span>'
            '<span class="card-more">进入专题 →</span></div></a>'
            % (slug, cats["order"].index(slug) + 1, esc(c["name"]),
               esc(c["name"]), esc(c["desc"]))
        )
    content = (
        '<div class="Titleinfo"><h1 class="tit">技术专题</h1></div>'
        '<div class="SinglePage"><p>五个专题说明本站文章的主题划分口径：'
        '每个专题回答哪一类问题、依据哪些现行文件。'
        '文章正文全部收在<a href="%s">新闻中心</a>，不按专题拆分列表。</p></div>'
        '<div class="card-grid">%s</div>'
        % (NEWS_CH, "".join(cards))
    )
    body = inner_page(
        banner="/original/pan-pro.jpg",
        page_title="技术专题",
        page_title_en="TOPICS",
        crumbs=[("网站首页", "/"), ("技术专题", "/topics/")],
        side_items=menu,
        current="/topics/",
        content=content,
    )
    build_page(
        "topics/index.html",
        title="技术专题 - 脚手架.cn",
        description="规范与政策、专项方案、架体类型、安全与验收、事故案例五个技术专题的说明与入口。",
        keywords="脚手架技术专题,规范与政策,专项方案,架体类型,安全与验收,事故案例",
        canonical_path="/topics/",
        nav_current="/products/",
        body_id="topics",
        content=body,
        site=site,
    )

    for slug in cats["order"]:
        c = cats["items"][slug]
        topic_body = pages.get("topic-%s" % slug, {}).get("html", "")
        if not topic_body:
            topic_body = "<p>%s</p>" % esc(c["desc"])
        cnt = len([q for q in posts if q["category"] == slug])
        related_html = (
            '<div class="std-h2">相关阅读</div>'
            '<div class="archive-note">本站不做分类，%d 篇相关文章统一收录在<b>新闻中心</b>，'
            '按发布时间倒序排列。<a href="%s">前往全部文章 →</a></div>'
            % (cnt, NEWS_CH)
        )
        content = (
            '<div class="Titleinfo"><h1 class="tit">%s</h1>'
            '<div class="date"><i>主题介绍</i></div></div>'
            '<div class="SinglePage">%s</div>%s'
            % (esc(c["name"]), topic_body, related_html)
        )
        body = inner_page(
            banner="/original/pan-pro.jpg",
            page_title=c["name"],
            page_title_en=c["name"].upper(),
            crumbs=[("网站首页", "/"), ("技术专题", "/topics/"), (c["name"], "")],
            side_items=menu,
            current="/topics/%s/" % slug,
            content=content,
        )
        build_page(
            "topics/%s/index.html" % slug,
            title="%s - 技术专题 - 脚手架.cn" % c["name"],
            description="%s：%s" % (c["name"], c["desc"]),
            keywords=c.get("keywords", ""),
            canonical_path="/topics/%s/" % slug,
            nav_current="/products/",
            body_id="topics",
            content=body,
            site=site,
        )


def build_case(site, cats, posts, pages, orig):
    """工程案例：原站的 3 个工程案例（图集 + 详情页）。"""
    menu = [("工程案例", "/case/")]
    items = orig.get("case", {}).get("items", [])
    cards = []
    for it in items:
        cards.append(
            '<a class="card" href="%s">'
            '<span class="card-thumb"><img src="%s" alt="%s" loading="lazy"></span>'
            '<div class="card-top"><span class="card-tag">工程案例</span>'
            '<span class="card-date">原站案例</span></div>'
            "<h3>%s</h3><p>%s</p>"
            '<div class="card-foot"><span>脚手架.cn</span>'
            '<span class="card-more">查看详情 →</span></div></a>'
            % (it.get("url") or "#", orig_img(it.get("img_local")) or "/skin/images/ly1.jpg",
               esc(it.get("alt") or it.get("title")), esc(it.get("title")),
               esc("原站工程案例：%s" % (it.get("title") or "")))
        )
    cnt = len([q for q in posts if q["category"] == "case"])
    # 主体直接用原站 /case/ 的 ul.qylist（3 张案例图 + 标题 + 详情页链接），
    # 去掉原站末尾的分页占位；本站说明放到案例后面。
    origin_html = re.sub(r'<div class="Pages".*$', "",
                         orig_body(orig.get("case", {}).get("body", "")), flags=re.S)
    content = (
        '<div class="Titleinfo"><h1 class="tit">工程案例</h1>'
        '<div class="date"><i>原站内容</i></div></div>'
        '<div class="SinglePage">%s</div>'
        '<div class="archive-note">以上为原站（www.jslqpk.com）「工程案例」栏目内容原文，'
        '配图与详情页一并搬入，详情页沿用原站地址。</div>'
        '<div class="std-h2">关于本栏目</div>'
        '<div class="SinglePage">%s</div>'
        '<div class="std-h2">相关阅读</div>'
        '<div class="archive-note">本站不做分类，%d 篇事故复盘文章统一收录在<b>新闻中心</b>，'
        '按发布时间倒序排列。<a href="%s">前往全部文章 →</a></div>'
        % (origin_html, pages.get("case-index", {}).get("html", ""), cnt, NEWS_CH)
    )
    body = inner_page(
        banner="/original/pan-about.jpg",
        page_title="工程案例",
        page_title_en="CASES",
        crumbs=[("网站首页", "/"), ("工程案例", "/case/")],
        side_items=menu,
        current="/case/",
        content=content,
    )
    build_page(
        "case/index.html",
        title="工程案例 - 脚手架.cn",
        description="原站工程案例：泰州姜堰南绕城快速化改造工程项目等 3 个盘扣式脚手架应用案例。",
        keywords="盘扣式脚手架工程案例,脚手架应用项目,泰州姜堰改造工程",
        canonical_path="/case/",
        nav_current="/case/",
        body_id="case",
        content=body,
        site=site,
    )

    # 案例详情页（沿用原站路径 /case/<id>.html）
    for it in items:
        url_ = it.get("url") or ""
        if not url_:
            continue
        detail = orig_body(it.get("detail", ""))
        if not detail.strip():
            detail = ('<div style="text-align:center;">'
                      '<img src="%s" alt="%s"></div>'
                      % (orig_img(it.get("img_local")), esc(it.get("alt") or it.get("title"))))
        dbody = inner_page(
            banner="/original/pan-about.jpg",
            page_title=it.get("title") or "工程案例",
            page_title_en="CASE",
            crumbs=[("网站首页", "/"), ("工程案例", "/case/"),
                    (it.get("title") or "案例", "")],
            side_items=menu,
            current="/case/",
            content=(
                '<div class="Titleinfo"><h1 class="tit">%s</h1>'
                '<div class="date"><i>原站工程案例</i></div></div>'
                '<div class="SinglePage">%s</div>'
                % (esc(it.get("title") or "工程案例"), detail)
            ),
        )
        rel = url_.strip("/")
        build_page(
            rel,
            title="%s - 工程案例 - 脚手架.cn" % (it.get("title") or "工程案例"),
            description="原站工程案例详情：%s。" % (it.get("title") or ""),
            keywords="盘扣式脚手架工程案例,%s" % (it.get("title") or ""),
            canonical_path="/" + url_,
            nav_current="/case/",
            body_id="case",
            content=dbody,
            site=site,
        )


def build_news(site, cats, posts, pages, orig_news):
    """新闻中心：hub + 公司动态 + 行业新闻。

    栏目结构与原站一致（公司动态 / 行业新闻），内容上除本站原有的 %d 篇
    施工方案文章外，也收录原站（www.jslqpk.com）全部 %d 篇资讯文章。
    """ % (len(posts), len(orig_news))
    orig_dyn = [a for a in orig_news if a["channel"] == "dynamics"]
    orig_ind = [a for a in orig_news if a["channel"] == "industry"]
    all_items = ([post_item(p, cats) for p in posts]
                 + [orig_news_item(a) for a in orig_ind]
                 + [orig_news_item(a) for a in orig_dyn])

    # hub
    dyn = dynamics_items(posts)
    panels = (
        '<div class="std-h2">最新文章</div>'
        '<div class="inewslist">' + news_panel_html([post_item(p, cats) for p in posts[:3]]) + "</div>"
        '<div class="std-h2">原站资讯</div>'
        '<div class="inewslist">' + news_panel_html([orig_news_item(a) for a in orig_news[:3]]) + "</div>"
        '<div class="std-h2">公司动态</div>'
        '<div class="inewslist">' + news_panel_html(dyn[:3]) + "</div>"
    )
    archive = (
        '<div class="std-h2">全部文章一览</div>'
        '<div class="archive-note">新闻中心共 %d 篇文章（本站 %d 篇 + 原站 %d 篇），'
        '统一收录于本栏目，按发布时间倒序排列，不做内容分类。下面按发布月份归档，可展开或收起。</div>'
        '<div class="archive">%s</div>'
        '<div class="archive-note">分页浏览：<a href="%s">第 1 页</a> · '
        '<a href="%s">下一页 →</a></div>'
        % (len(all_items), len(posts), len(orig_news),
           news_archive_html(all_items), NEWS_CH,
           "/news/industry/page/2/" if len(all_items) > PAGE_SIZE else NEWS_CH)
    )
    content = (
        '<div class="Titleinfo"><h1 class="tit">新闻中心</h1>'
        '<div class="date"><i>全站唯一文章库 · 共 %d 篇</i></div></div>'
        '<div class="SinglePage">%s</div>%s%s'
        % (len(all_items), pages.get("news-index", {}).get("html", ""), panels, archive)
    )
    body = inner_page(
        banner="/original/pan-news.jpg",
        page_title="新闻中心",
        page_title_en="NEWS",
        crumbs=[("网站首页", "/"), ("新闻中心", "/news/")],
        side_items=NEWS_MENU,
        current="/news/",
        content=content,
    )
    build_page(
        "news/index.html",
        title="新闻中心 - 脚手架.cn",
        description="脚手架.cn 的新闻中心，统一收录本站 %d 篇脚手架施工方案文章与原站 %d 篇资讯文章，按发布时间倒序排列，不做内容分类。"
                    % (len(posts), len(orig_news)),
        keywords="脚手架新闻,脚手架施工方案资讯,全部文章,脚手架资讯中心",
        canonical_path="/news/",
        nav_current="/news/",
        body_id="news",
        content=body,
        site=site,
    )

    # 公司动态：原站公司动态 + 站点自身更新记录
    dyn_items = [orig_news_item(a) for a in orig_dyn] + dynamics_items(posts)
    content = (
        '<div class="Titleinfo"><h1 class="tit">公司动态</h1>'
        '<div class="date"><i>原站 %d 篇 + 站点更新记录</i></div></div>'
        '<div class="SinglePage">%s</div>'
        '<div class="NewsList"><ul>%s</ul></div>'
        % (len(orig_dyn), pages.get("news-dynamics", {}).get("html", ""),
           news_list_html(dyn_items))
    )
    body = inner_page(
        banner="/original/pan-news.jpg",
        page_title="公司动态",
        page_title_en="COMPANY DYNAMICS",
        crumbs=[("网站首页", "/"), ("新闻中心", "/news/"), ("公司动态", "")],
        side_items=NEWS_MENU,
        current=DYN_CH,
        content=content,
    )
    build_page(
        "news/dynamics/index.html",
        title="公司动态 - 脚手架.cn",
        description="原站公司动态文章与脚手架.cn 站点自身的更新动作记录。",
        keywords="公司动态,盘扣式脚手架厂家动态,站点更新记录",
        canonical_path=DYN_CH,
        nav_current="/news/",
        body_id="news",
        content=body,
        site=site,
    )

    # 行业新闻 —— 本站 72 篇 + 原站 4 篇，统一按发布时间倒序
    items = ([post_item(p, cats) for p in posts]
             + [orig_news_item(a) for a in orig_ind])
    items.sort(key=lambda x: x["date"], reverse=True)
    total = max(1, (len(items) + PAGE_SIZE - 1) // PAGE_SIZE)
    chips = archive_chips_html(all_items)
    for page_no in range(1, total + 1):
        chunk = items[(page_no - 1) * PAGE_SIZE: page_no * PAGE_SIZE]
        list_body = render(
            "list.html",
            FILTER_CHIPS=chips,
            LIST_BODY=news_list_html(chunk),
            PAGER=pager_html(NEWS_CH, page_no, total),
        )
        content = (
            '<div class="Titleinfo"><h1 class="tit">行业新闻</h1>'
            '<div class="date"><i>共 %d 篇</i><i>按发布时间倒序</i><i>不做内容分类</i></div></div>'
            "%s" % (len(items), list_body)
        )
        body = inner_page(
            banner="/original/pan-news.jpg",
            page_title="行业新闻",
            page_title_en="INDUSTRY NEWS",
            crumbs=[("网站首页", "/"), ("新闻中心", "/news/"), ("行业新闻", "")],
            side_items=NEWS_MENU,
            current=NEWS_CH,
            content=content,
        )
        rel = ("news/industry/index.html" if page_no == 1
               else "news/industry/page/%d/index.html" % page_no)
        cpath = (NEWS_CH if page_no == 1 else "/news/industry/page/%d/" % page_no)
        build_page(
            rel,
            title="行业新闻 - 脚手架施工方案资讯 - 脚手架.cn" if page_no == 1
            else "行业新闻 第 %d 页 - 脚手架.cn" % page_no,
            description="脚手架施工方案文章与原站行业新闻全部收录，共 %d 篇，按发布时间倒序排列，统一置于新闻中心，不做内容分类。" % len(items),
            keywords="脚手架资讯,脚手架施工方案文章,脚手架规范解读,盘扣式脚手架行业新闻",
            canonical_path=cpath,
            nav_current="/news/",
            body_id="news",
            content=body,
            site=site,
        )


def build_articles(site, cats, posts, pages):
    """文章详情页：/news/industry/<slug>/"""
    ordered = sorted(posts, key=lambda x: (x["date"], x["slug"]))
    for idx, p in enumerate(ordered):
        catname = cats["items"].get(p["category"], {}).get("name", "行业新闻")
        toc = ""
        if p["toc"]:
            items = "".join(
                '<li><a href="#%s">%s</a></li>' % (a, esc(t))
                for lv, t, a in p["toc"] if lv == 2
            )
            if items:
                toc = ('<div class="article-toc"><h2>本文目录</h2><ol>%s</ol></div>' % items)

        cover = ""
        if p["cover"]:
            cover = (
                '<figure class="article-cover"><img src="/images/%s" alt="%s" loading="lazy">'
                "<figcaption>%s</figcaption></figure>"
                % (esc(p["cover"]), esc(p["cover_alt"] or p["title"]),
                   esc(p["cover_caption"] or p["cover_alt"] or p["title"]))
            )

        prev_p = ordered[idx - 1] if idx > 0 else None
        next_p = ordered[idx + 1] if idx + 1 < len(ordered) else None
        pn = []
        if prev_p:
            pn.append('<div class="pn-prev">上一篇：<a href="%s">%s</a></div>'
                      % (NEWS_CH + prev_p["slug"] + "/", esc(prev_p["title"])))
        if next_p:
            pn.append('<div class="pn-next">下一篇：<a href="%s">%s</a></div>'
                      % (NEWS_CH + next_p["slug"] + "/", esc(next_p["title"])))
        prev_next = ""
        if pn:
            prev_next = '<div class="PrevNextBox">%s</div>' % "".join(pn)

        detail = render(
            "detail.html",
            TITLE=esc(p["title"]),
            DATE=esc(p["date"]),
            CATEGORY=esc(p["category"]),
            CATEGORY_NAME=esc("行业新闻"),
            READ_MIN=str(p["read_min"]),
            TOC=toc,
            BODY=cover + p["html"],
            PREV_NEXT=prev_next,
        )
        body = inner_page(
            banner="/original/pan-news.jpg",
            page_title="行业新闻",
            page_title_en="INDUSTRY NEWS",
            crumbs=[("网站首页", "/"), ("新闻中心", "/news/"), ("行业新闻", "")],
            side_items=NEWS_MENU,
            current=NEWS_CH,
            content=detail,
        )
        ld = json.dumps({
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": p["title"],
            "description": p["desc"],
            "datePublished": p["date"],
            "dateModified": p["date"],
            "author": {"@type": "Organization", "name": p["author"] or site["author"]},
            "publisher": {"@type": "Organization", "name": site["name"], "url": SITE_URL},
            "mainEntityOfPage": {"@type": "WebPage", "@id": url(NEWS_CH + p["slug"] + "/")},
            "image": url("/images/" + p["cover"]) if p["cover"] else None,
            "keywords": p["keywords"],
            "articleSection": "行业新闻",
        }, ensure_ascii=False, indent=2)
        build_page(
            "news/industry/%s/index.html" % p["slug"],
            title="%s - 脚手架.cn" % p["title"],
            description=p["desc"],
            keywords=p["keywords"],
            canonical_path=NEWS_CH + p["slug"] + "/",
            og_type="article",
            og_image="/images/" + (p["cover"] or "37ling-jiaoshoujia-mengkan-cover.jpg"),
            nav_current="/news/",
            body_id="news",
            head_extra='<script type="application/ld+json">%s</script>' % ld,
            content=body,
            site=site,
        )


def build_original_articles(site, cats, orig_news):
    """原站资讯文章详情页：沿用原站路径 /news/<栏目>/<id>.html。"""
    for a in orig_news:
        ch = a["channel"]
        ch_name = "公司动态" if ch == "dynamics" else "行业新闻"
        ch_path = DYN_CH if ch == "dynamics" else NEWS_CH
        body_html = orig_body(a.get("body", ""))
        text = re.sub(r"<[^>]+>", " ", body_html)
        detail = render(
            "detail.html",
            TITLE=esc(a["title"]),
            DATE=esc(a.get("datetime") or a["date"]),
            CATEGORY=esc(ch),
            CATEGORY_NAME=esc(ch_name),
            READ_MIN=str(max(1, len(text.strip()) // 400)),
            TOC="",
            BODY=body_html,
            PREV_NEXT="",
        )
        body = inner_page(
            banner="/original/pan-news.jpg",
            page_title=ch_name,
            page_title_en="INDUSTRY NEWS" if ch == "industry" else "COMPANY DYNAMICS",
            crumbs=[("网站首页", "/"), ("新闻中心", "/news/"), (ch_name, "")],
            side_items=NEWS_MENU,
            current=ch_path,
            content=detail,
        )
        rel = a["url"].strip("/")
        if not rel.endswith(".html"):
            rel = rel + "/index.html"
        ld = json.dumps({
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": a["title"],
            "description": a.get("desc", ""),
            "datePublished": a.get("datetime") or a["date"],
            "dateModified": a.get("datetime") or a["date"],
            "author": {"@type": "Organization", "name": site["author"]},
            "publisher": {"@type": "Organization", "name": site["name"], "url": SITE_URL},
            "mainEntityOfPage": {"@type": "WebPage", "@id": url("/" + a["url"])},
            "isBasedOn": "https://www.jslqpk.com" + a["url"],
        }, ensure_ascii=False, indent=2)
        build_page(
            rel,
            title="%s - %s - 脚手架.cn" % (a["title"], ch_name),
            description=a.get("desc", "") or a["title"],
            keywords="盘扣式脚手架,%s,%s" % (ch_name, a["title"][:20]),
            canonical_path="/" + a["url"],
            og_type="article",
            nav_current="/news/",
            body_id="news",
            head_extra='<script type="application/ld+json">%s</script>' % ld,
            content=body,
            site=site,
        )


def build_feedback(site, cats, posts, pages, orig):
    menu = [("读者反馈", "/feedback/"), ("联系我们", "/contact/")]
    ofb = orig.get("feedback", {})
    labels = [l["label"] for l in ofb.get("labels", [])]
    # 按原站表单结构还原 6 个字段（两行各两项 + 留言内容 + 验证码 + 提交按钮）。
    # 原站验证码是 PHP 动态图 /e/ShowKey/，不搬；提交按钮也不代收，只提示用法。
    form_html = ""
    if labels:
        def field(i, name, cls=""):
            lb = labels[i] if i < len(labels) else ""
            return ('<li><p>%s</p><input type="text" name="%s"%s placeholder="%s"></li>'
                    % (esc(lb), name, (' class="%s"' % cls) if cls else "",
                       esc(re.sub(r"\s*\(必填\)", "", lb).rstrip("：").strip())))
        form_html = (
            '<form class="origin-feedback-form" onsubmit="return false;">'
            '<ul class="liuyan clearfix">%s%s</ul>'
            '<ul class="liuyan clearfix">%s%s</ul>'
            '<div class="neicon"><p>%s</p>'
            '<textarea name="saytext" placeholder="请描述问题、建议或需要补充的资料"></textarea></div>'
            '<ul class="liuyan lykong clearfix"><li><p>%s</p>'
            '<input type="text" class="yanzheng" name="key" maxlength="4" placeholder="验证码">'
            '<span class="captcha-box">原站验证码图</span></li></ul>'
            '<div class="neibtn"><button type="button" class="form_button" '
            'onclick="alert(\'本站为静态站点，不代收原站表单；反馈请通过联系我们页面提交。\')">提 交</button></div>'
            '</form>'
            % (field(0, "title"), field(1, "mycall"),
               field(2, "email"), field(3, "address"),
               esc(labels[4] if len(labels) > 4 else "留言内容： (必填)"),
               esc(labels[5] if len(labels) > 5 else "验证码： (必填)"))
        )
    content = (
        '<div class="Titleinfo"><h1 class="tit">客户反馈</h1>'
        '<div class="date"><i>原站内容</i></div></div>'
        '<div class="archive-note">以下为原站（www.jslqpk.com）客户反馈页的表单结构原文，'
        '原站表单提交至其自有后台，本站不代收、不转发；请通过<a href="/contact/">联系我们</a>反馈。</div>'
        '%s'
        '<div class="std-h2">关于本站反馈</div>'
        '<div class="SinglePage">%s</div>'
        '<div class="std-h2">提交入口</div>'
        '<div class="card-grid">'
        '<a class="card" href="/contact/"><div class="card-top"><span class="card-tag">反馈与勘误</span></div>'
        "<h3>内容勘误与纠错</h3><p>发现与现行标准不一致的表述、计算口径偏差、条文引用错误，请告诉我们并注明依据文件与条款号。</p>"
        '<div class="card-foot"><span>脚手架.cn</span><span class="card-more">前往 →</span></div></a>'
        '<a class="card" href="/contact/"><div class="card-top"><span class="card-tag">内容合作</span></div>'
        "<h3>内容合作与转载授权</h3><p>专题约稿、资料共建、整篇转载或用于对外培训材料，请先说明用途与内容方向。</p>"
        '<div class="card-foot"><span>脚手架.cn</span><span class="card-more">前往 →</span></div></a>'
        '<a class="card" href="/topics/rule/"><div class="card-top"><span class="card-tag">资料补充</span></div>'
        "<h3>已公开但未收录的资料</h3><p>你手上有公开可查的规范解读、事故调查报告或地方实施细则，欢迎提供线索。</p>"
        '<div class="card-foot"><span>脚手架.cn</span><span class="card-more">查看专题 →</span></div></a>'
        '<a class="card" href="/sitemap/"><div class="card-top"><span class="card-tag">选题建议</span></div>'
        "<h3>现场反复遇到但还没写清的问题</h3><p>本站采用选题队列制，选题来源以一线常见疑问为主，欢迎提出。</p>"
        '<div class="card-foot"><span>脚手架.cn</span><span class="card-more">查看 →</span></div></a>'
        "</div>"
        % (form_html, pages.get("feedback", {}).get("html", ""))
    )
    body = inner_page(
        banner="/original/pan-contact.jpg",
        page_title="客户反馈",
        page_title_en="FEEDBACK",
        crumbs=[("网站首页", "/"), ("客户反馈", "/feedback/")],
        side_items=menu,
        current="/feedback/",
        content=content,
    )
    build_page(
        "feedback/index.html",
        title="客户反馈 - 脚手架.cn",
        description="脚手架.cn 的读者反馈栏目：内容勘误、资料补充、分类建议与选题建议的处理路径与时效说明。",
        keywords="脚手架.cn 反馈,内容勘误,资料补充,选题建议",
        canonical_path="/feedback/",
        nav_current="/feedback/",
        body_id="feedback",
        content=body,
        site=site,
    )


def build_contact(site, cats, posts, pages, orig):
    menu = [("读者反馈", "/feedback/"), ("联系我们", "/contact/")]
    oc = orig.get("contact", {})
    origin_block = ""
    if oc.get("body"):
        origin_block = (
            '<div class="std-h2">原站联系方式</div>'
            '<div class="SinglePage">%s</div>'
            '<div class="archive-note">以下为原站（www.jslqpk.com）公开的联系方式原文，'
            '用于内容溯源；本站为独立资讯站，反馈与合作请使用上方的<a href="/feedback/">读者反馈</a>渠道。</div>'
            % orig_body(oc["body"])
        )
    content = (
        '<div class="Titleinfo"><h1 class="tit">联系我们</h1></div>'
        '<div class="SinglePage">%s</div>%s'
        '<div class="std-h2">提交前请准备</div>'
        '<div class="card-grid">'
        '<div class="card"><div class="card-top"><span class="card-tag">一</span></div><h3>页面链接</h3>'
        "<p>直接复制出问题的文章地址，我们按链接定位原文。</p></div>"
        '<div class="card"><div class="card-top"><span class="card-tag">二</span></div><h3>原文摘录</h3>'
        "<p>把有问题的两三句话原文贴出来，避免转述带来的偏差。</p></div>"
        '<div class="card"><div class="card-top"><span class="card-tag">三</span></div><h3>你的依据</h3>'
        "<p>标准条文写清标准号与条款号，地方要求写清文件名称与文号。</p></div>"
        '<div class="card"><div class="card-top"><span class="card-tag">四</span></div><h3>使用场景</h3>'
        "<p>一句话说明是哪个项目阶段遇到的，便于判断适用性。</p></div>"
        "</div>"
        % (pages.get("contact", {}).get("html", ""), origin_block)
    )
    body = inner_page(
        banner="/original/pan-contact.jpg",
        page_title="联系我们",
        page_title_en="CONTACT US",
        crumbs=[("网站首页", "/"), ("联系我们", "/contact/")],
        side_items=menu,
        current="/contact/",
        content=content,
    )
    build_page(
        "contact/index.html",
        title="联系我们 - 脚手架.cn",
        description="脚手架.cn 的内容合作、勘误反馈与资料补充联系方式，以及原站（www.jslqpk.com）公开的联系方式原文。",
        keywords="联系脚手架.cn,内容合作,勘误反馈,资料补充",
        canonical_path="/contact/",
        nav_current="/contact/",
        body_id="contact",
        content=body,
        site=site,
    )


def build_standards(site, cats, posts, pages):
    st = load_json("standards.json")
    menu = [("资料库首页", "/standards/"), ("规范与政策", "/topics/rule/"),
            ("专项方案", "/topics/scheme/"), ("架体类型", "/topics/type/"),
            ("安全与验收", "/topics/safe/")]

    total_size = 0
    for g in st["groups"]:
        for it in g["items"]:
            fp = STATIC_DIR / "standards" / it["file"]
            if fp.is_file():
                total_size += fp.stat().st_size

    scope = "".join("<p>%s</p>" % _inline(s) for s in st["scope"])

    groups = []
    for g in st["groups"]:
        items = []
        for it in g["items"]:
            fp = STATIC_DIR / "standards" / it["file"]
            exists = fp.is_file()
            size = ""
            if exists:
                size = "%.1f MB" % (fp.stat().st_size / 1024.0 / 1024.0)
            badge = '<span class="dl-badge is-self">本站整理</span>' if it.get("tag") == "核心" \
                else '<span class="dl-badge">%s</span>' % esc(it.get("tag", ""))
            items.append(
                '<div class="dl-card"><div class="dl-top">'
                '<span class="dl-code">%s</span>%s'
                '<span class="dl-fmt">%s%s</span></div>'
                "<h3>%s</h3>"
                '<p class="dl-note">%s</p>'
                '<div class="dl-meta"><span>来源：<b>%s</b></span><span>格式：<b>%s</b></span>%s</div>'
                "%s</div>"
                % (esc(it["code"]), badge, esc(it["format"]),
                   ("　%s" % size) if size else "", esc(it["name"]), esc(it["note"]),
                   esc(it["source"]), esc(it.get("fmt_note", "")),
                   ('<span>文件：<b>%s</b></span>' % esc(it["file"])),
                   ('<a class="dl-btn" href="/standards/%s">下载</a>' % esc(it["file"]))
                   if exists else '<span class="dl-btn" style="background:#b6bec8;cursor:not-allowed;">暂无文件</span>')
            )
        groups.append(
            '<div class="std-group"><div class="std-h2">%s</div>'
            '<div class="std-group-desc">%s</div>'
            '<div class="dl-grid">%s</div></div>'
            % (esc(g["title"]), esc(g["desc"]), "".join(items))
        )

    rows = "".join(
        "<tr><td>%s</td><td>%s</td><td>%s</td></tr>"
        % (esc(s.get("kind", "")), esc(s.get("channel", "")), esc(s.get("note", "")))
        for s in st["sources"]
    )
    source_table = (
        '<div class="table-scroll"><table><thead><tr><th>资料类型</th><th>获取渠道</th><th>说明</th></tr>'
        "</thead><tbody>%s</tbody></table></div>" % rows
    )

    related = []
    for r in st.get("related", []):
        related.append(
            '<a class="card" href="%s">'
            '<div class="card-top"><span class="card-tag">相关速查</span></div>'
            "<h3>%s</h3><p>%s</p>"
            '<div class="card-foot"><span>脚手架.cn</span>'
            '<span class="card-more">阅读全文 →</span></div></a>'
            % (NEWS_CH + r["slug"] + "/", esc(r["title"]), esc(r["desc"]))
        )

    content = render(
        "standards.html",
        TITLE=esc(st["title"]),
        FILE_COUNT=str(sum(len(g["items"]) for g in st["groups"])),
        TOTAL_SIZE="%.1f MB" % (total_size / 1024.0 / 1024.0),
        UPDATED=esc(st["updated"]),
        SCOPE_BLOCK=scope,
        DOWNLOAD_GROUPS="".join(groups),
        SOURCE_TABLE=source_table,
        RELATED_CARDS="".join(related),
        COPYRIGHT=_inline(st["copyright"]),
    )
    body = inner_page(
        banner="/original/pan-news.jpg",
        page_title="规范资料库",
        page_title_en="STANDARDS LIBRARY",
        crumbs=[("网站首页", "/"), ("规范资料库", "/standards/")],
        side_items=menu,
        current="/standards/",
        content=content,
    )
    build_page(
        "standards/index.html",
        title="规范资料库 - 脚手架.cn",
        description=st["intro"],
        keywords="脚手架规范下载,GB55023-2022,危大工程,脚手架标准资料库",
        canonical_path="/standards/",
        nav_current="/standards/",
        body_id="standards",
        content=body,
        site=site,
    )


def build_search(site, cats, posts, pages):
    menu = [("站内搜索", "/search/"), ("规范资料库", "/standards/"), ("站点地图", "/sitemap/")]
    content = render("search.html")
    body = inner_page(
        banner="/skin/images/ban-search.jpg" if (STATIC_DIR / "skin" / "images" / "ban-search.jpg").is_file()
        else "/original/pan-news.jpg",
        page_title="站内搜索",
        page_title_en="SEARCH",
        crumbs=[("网站首页", "/"), ("站内搜索", "/search/")],
        side_items=menu,
        current="/search/",
        content=content,
    )
    build_page(
        "search/index.html",
        title="站内搜索 - 脚手架.cn",
        description="在脚手架.cn 全部 %d 篇资讯中检索标题、摘要、关键词与正文。" % len(posts),
        keywords="脚手架搜索,脚手架方案检索",
        canonical_path="/search/",
        nav_current="/search/",
        body_id="search",
        content=body,
        site=site,
    )


def build_sitemap_page(site, cats, posts, pages, all_pages):
    menu = [("站点地图", "/sitemap/"), ("规范资料库", "/standards/"), ("站内搜索", "/search/")]
    blocks = []
    for group in all_pages:
        links = "".join(
            '<li><a href="%s">%s</a></li>' % (u, esc(t)) for t, u in group["items"]
        )
        blocks.append('<div class="std-group"><div class="std-h2">%s</div>'
                      '<ul style="columns:2;padding-left:20px;">%s</ul></div>'
                      % (esc(group["title"]), links))
    content = render(
        "sitemap.html",
        TITLE="站点地图",
        TOTAL_PAGES=str(sum(len(g["items"]) for g in all_pages)),
        SITEMAP_CONTENT="".join(blocks),
    )
    body = inner_page(
        banner="/original/pan-news.jpg",
        page_title="站点地图",
        page_title_en="SITEMAP",
        crumbs=[("网站首页", "/"), ("站点地图", "/sitemap/")],
        side_items=menu,
        current="/sitemap/",
        content=content,
    )
    build_page(
        "sitemap/index.html",
        title="站点地图 - 脚手架.cn",
        description="脚手架.cn 全站页面清单，按栏目分组。",
        keywords="脚手架.cn 站点地图",
        canonical_path="/sitemap/",
        nav_current="/sitemap/",
        body_id="sitemap",
        content=body,
        site=site,
    )


def build_redirects(site, cats, posts):
    """旧地址 → 新地址的重定向存根，避免外链与收录断链。"""

    def stub(target, note):
        return (
            "<!DOCTYPE html>\n<html lang=\"zh-CN\">\n<head>\n"
            '<meta charset="UTF-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            '<meta http-equiv="refresh" content="0; url=%s">\n'
            "<title>页面已迁移 - 脚手架.cn</title>\n"
            '<link rel="canonical" href="%s">\n'
            '<meta name="robots" content="noindex, follow">\n'
            "</head>\n<body>\n"
            "<p>%s 正在迁移至 <a href=\"%s\">%s</a>。</p>\n"
            "<script>location.replace('%s');</script>\n"
            "</body>\n</html>\n"
            % (target, url(target), esc(note), target, target, target)
        )

    # /news/<slug>/ → /news/industry/<slug>/
    for p in posts:
        target = NEWS_CH + p["slug"] + "/"
        write("news/%s/index.html" % p["slug"], stub(target, "本文"))

    # /category/<slug>/ → /topics/<slug>/（技术专题介绍页）
    for slug in cats["order"]:
        target = "/topics/%s/" % slug
        write("category/%s/index.html" % slug, stub(target, "本栏目"))

    # /category/<slug>/page/N/ → /news/industry/
    # 分类页已取消分页列表，文章统一在新闻中心，旧分页路径指向文章库首页
    for slug in cats["order"]:
        for n in (2, 3, 4, 5, 6):
            target = NEWS_CH
            write("category/%s/page/%d/index.html" % (slug, n),
                  stub(target, "本栏目第 %d 页" % n))

    # 上一版把技术专题放在 /products/<slug>/，本版迁至 /topics/<slug>/
    for slug in cats["order"]:
        write("products/%s/index.html" % slug, stub("/topics/%s/" % slug, "本专题"))

    # 上一版站点曾发布过的分页地址（板块分页 / 案例分页）→ 全部文章
    for slug in cats["order"]:
        for n in (2, 3):
            write("products/%s/page/%d/index.html" % (slug, n),
                  stub(NEWS_CH, "本板块第 %d 页" % n))
    for n in (2, 3):
        write("case/page/%d/index.html" % n, stub(NEWS_CH, "案例列表第 %d 页" % n))


def build_search_index(cats, posts):
    idx = []
    for p in posts:
        catname = cats["items"].get(p["category"], {}).get("name", "行业新闻")
        idx.append({
            "s": p["slug"],
            "t": p["title"],
            "k": p["keywords"],
            "de": p["desc"],
            "b": re.sub(r"\s+", " ", p["raw"])[:2000],
            "cn": catname,
            "d": p["date"],
            "th": p["thumb"] or p["cover"],
        })
    write("search-index.json", json.dumps(idx, ensure_ascii=False, separators=(",", ":")))


def build_sitemap_xml(cats, posts, all_paths):
    urls = []
    today = time.strftime("%Y-%m-%d")
    for path, lastmod, priority, changefreq in all_paths:
        urls.append(
            "  <url>\n    <loc>%s</loc>\n    <lastmod>%s</lastmod>\n"
            "    <changefreq>%s</changefreq>\n    <priority>%s</priority>\n  </url>"
            % (url(path), lastmod, changefreq, priority)
        )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls)
        + "\n</urlset>\n"
    )
    write("sitemap.xml", xml)


def build_robots(site):
    write("robots.txt",
          "User-agent: *\n"
          "Allow: /\n"
          "Disallow: /search/\n"
          "\n"
          "Sitemap: %s/sitemap.xml\n" % SITE_URL)


def build_404(site, cats):
    items = [
        ("返回首页", "/"),
        ("全部文章", NEWS_CH),
        ("规范资料库", "/standards/"),
        ("站点地图", "/sitemap/"),
    ]
    links = "".join('<a class="card" href="%s"><div class="card-top">'
                    '<span class="card-tag">快速跳转</span></div><h3>%s</h3></a>' % (u, esc(t))
                    for t, u in items)
    content = (
        '<div class="Titleinfo"><h1 class="tit">404 页面不存在</h1></div>'
        '<div class="SinglePage"><p>你访问的页面已经迁移或不存在。'
        "全站文章现统一归入「新闻中心 → 全部文章」，旧链接会自动跳转。</p>"
        '</div><div class="card-grid">%s</div>' % links
    )
    body = inner_page(
        banner="/original/pan-news.jpg",
        page_title="404",
        page_title_en="NOT FOUND",
        crumbs=[("网站首页", "/"), ("404", "")],
        side_items=[("返回首页", "/")],
        current="",
        content=content,
    )
    build_page(
        "404.html",
        title="404 页面不存在 - 脚手架.cn",
        description="页面不存在或已迁移。",
        keywords="404",
        canonical_path="/404.html",
        nav_current="",
        body_id="404",
        content=body,
        site=site,
    )


def copy_static():
    """复制静态资源到 public/。"""
    ignore = {"app.js", "style.css"}   # 旧站遗留，新站不引用
    for p in sorted(STATIC_DIR.rglob("*")):
        if not p.is_file():
            continue
        if p.name in ignore:
            continue
        rel = p.relative_to(STATIC_DIR)
        dst = PUBLIC_DIR / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dst)
    # 原站抓取的配图（新闻、产品、案例）
    src_img = ORIGINAL_DIR / "images"
    if src_img.is_dir():
        dst_dir = PUBLIC_DIR / "original"
        dst_dir.mkdir(parents=True, exist_ok=True)
        for p in sorted(src_img.iterdir()):
            if p.is_file():
                shutil.copy2(p, dst_dir / p.name)
    # 站点固定文件
    write("CNAME", site_domain() + "\n")
    write(".nojekyll", "")


def site_domain():
    return SITE_URL.replace("https://", "")


# ======================================================================
# 主流程
# ======================================================================
SITE = {}


def main():
    global SITE
    t0 = time.time()

    if PUBLIC_DIR.exists():
        shutil.rmtree(PUBLIC_DIR)
    PUBLIC_DIR.mkdir(parents=True, exist_ok=True)

    SITE = load_json("site.json")
    cats = load_json("categories.json")
    posts = load_posts()
    pages = load_static_pages()
    orig_pages, orig_news = load_original()

    print("本站文章 %d 篇 · 静态页 %d 个 · 原站资讯 %d 篇 · 原站栏目 %d 个"
          % (len(posts), len(pages), len(orig_news), len(orig_pages)))

    build_home(SITE, cats, posts, pages, orig_pages)
    build_about(SITE, cats, posts, pages, orig_pages)
    build_products(SITE, cats, posts, pages, orig_pages)
    build_case(SITE, cats, posts, pages, orig_pages)
    build_news(SITE, cats, posts, pages, orig_news)
    build_articles(SITE, cats, posts, pages)
    build_original_articles(SITE, cats, orig_news)
    build_feedback(SITE, cats, posts, pages, orig_pages)
    build_contact(SITE, cats, posts, pages, orig_pages)
    build_standards(SITE, cats, posts, pages)
    build_search(SITE, cats, posts, pages)

    # 站点地图页 + sitemap.xml
    art_links = [(p["title"], NEWS_CH + p["slug"] + "/") for p in posts]
    orig_links = [(a["title"], "/" + a["url"]) for a in orig_news]
    all_pages = [
        {"title": "主导航", "items": [(n["label"], n["url"]) for n in SITE["nav"]]},
        {"title": "关于我们", "items": ABOUT_MENU},
        {"title": "产品展示", "items": products_menu(cats)},
        {"title": "技术专题", "items": topics_menu(cats)},
        {"title": "新闻中心", "items": [("新闻中心", "/news/"), ("公司动态", DYN_CH),
                                       ("行业新闻", NEWS_CH)]},
        {"title": "工具与说明", "items": [("规范资料库", "/standards/"), ("站内搜索", "/search/"),
                                           ("站点地图", "/sitemap/"), ("客户反馈", "/feedback/"),
                                           ("联系我们", "/contact/")]},
        {"title": "本站文章（%d 篇）" % len(art_links), "items": art_links},
        {"title": "原站资讯（%d 篇）" % len(orig_links), "items": orig_links},
    ]
    build_sitemap_page(SITE, cats, posts, pages, all_pages)

    build_redirects(SITE, cats, posts)
    build_search_index(cats, posts)

    # sitemap.xml
    today = time.strftime("%Y-%m-%d")
    paths = [
        ("/", today, "1.0", "daily"),
        ("/news/", today, "0.9", "daily"),
        (NEWS_CH, today, "0.9", "daily"),
        (DYN_CH, today, "0.6", "weekly"),
        ("/products/", today, "0.8", "weekly"),
        ("/topics/", today, "0.7", "weekly"),
        ("/case/", today, "0.7", "weekly"),
        ("/about/", today, "0.5", "monthly"),
        ("/standards/", today, "0.8", "weekly"),
        ("/feedback/", today, "0.4", "monthly"),
        ("/contact/", today, "0.4", "monthly"),
        ("/search/", today, "0.3", "monthly"),
        ("/sitemap/", today, "0.3", "monthly"),
    ]
    for label, path, _key in ORIGIN_PRODUCTS:
        paths.append((path, today, "0.6", "weekly"))
    for slug in cats["order"]:
        paths.append(("/topics/%s/" % slug, today, "0.6", "weekly"))
    n_all_items = len(posts) + len(orig_news)
    for n in range(2, max(1, (n_all_items + PAGE_SIZE - 1) // PAGE_SIZE) + 1):
        paths.append(("/news/industry/page/%d/" % n, today, "0.5", "weekly"))
    for p in posts:
        paths.append((NEWS_CH + p["slug"] + "/", p["date"], "0.6", "monthly"))
    for a in orig_news:
        paths.append(("/" + a["url"], a["date"], "0.5", "monthly"))
    for it in orig_pages.get("case", {}).get("items", []):
        if it.get("url"):
            paths.append((it["url"], today, "0.5", "monthly"))
    build_sitemap_xml(cats, posts, paths)

    build_robots(SITE)
    build_404(SITE, cats)
    copy_static()

    n_html = len(list(PUBLIC_DIR.rglob("*.html")))
    n_all = len([p for p in PUBLIC_DIR.rglob("*") if p.is_file()])
    print("构建完成：HTML %d 个，产物共 %d 个文件，用时 %.1fs"
          % (n_html, n_all, time.time() - t0))


if __name__ == "__main__":
    main()
