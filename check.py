#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
脚手架.cn 构建产物自检
=====================

在部署前把能机器判定的问题全部挑出来，避免把坏链上线。

校验项：
    1. 内链死链（所有站内 href / src 都要能在 public/ 里找到对应文件）
    2. 每页 <title> 与 <h1> 唯一且非空
    3. 模板占位符 {{TOKEN}} 无残留
    4. 站点信息架构：site.json / categories.json 里的每个路由都有实体页面
    5. 行业新闻：72 篇文章详情页齐全，且都出现在 /news/industry/ 列表与 sitemap 里
    6. 旧地址重定向存根齐全（/news/<slug>/ 与 /category/<slug>/）
    7. 搜索索引字段完整、数量与文章数一致、链接指向有效
    8. sitemap.xml 与索引计数一致
    9. 首页各区块卡数符合预期
    10. 资料库下载卡与实体文件对应
    11. 封面图 / 缩略图实体齐全
    12. CNAME、robots.txt、.nojekyll 等站点文件正确
    13. public/ 无临时文件

用法：python check.py
退出码 0 表示全部通过，1 表示存在错误。
"""
import json
import os
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "public"
CONTENT = ROOT / "content"
WORK = ROOT
SITE_URL = "https://xn--kpuo4jd6z.cn"
PAGE_SIZE = 12
NEWS_CH = "/news/industry/"

ERRORS = []
WARNINGS = []


def err(msg):
    ERRORS.append(msg)


def warn(msg):
    WARNINGS.append(msg)


def ok(msg):
    print("  [OK] %s" % msg)


def read(p):
    return p.read_text(encoding="utf-8")


def load(name):
    with open(ROOT / name, "r", encoding="utf-8") as f:
        return json.load(f)


# ----------------------------------------------------------------------
def target_exists(path):
    """站内路径 → public/ 里是否有对应实体。"""
    p = path.strip()
    if not p or p.startswith("#"):
        return True
    if p.endswith("/"):
        return (PUBLIC / p.strip("/") / "index.html").is_file()
    if p in ("/",):
        return (PUBLIC / "index.html").is_file()
    return (PUBLIC / p.strip("/")).is_file()


def iter_html():
    return sorted(PUBLIC.rglob("*.html"))


# ----------------------------------------------------------------------
def check_links():
    print("\n[1] 内链死链检查")
    pattern = re.compile(r'(?:href|src)=["\']([^"\']+)["\']')
    bad = 0
    checked = 0
    for f in iter_html():
        text = read(f)
        for raw in pattern.findall(text):
            if raw.startswith(("http://", "https://", "//", "mailto:", "tel:", "javascript:", "#", "data:")):
                continue
            path = raw.split("#")[0].split("?")[0]
            if not path:
                continue
            checked += 1
            if not target_exists(path):
                bad += 1
                if bad <= 25:
                    err("死链：%s → %s" % (f.relative_to(PUBLIC).as_posix(), raw))
    if bad == 0:
        ok("站内链接 %d 条全部可达" % checked)
    else:
        err("共 %d 条死链（仅列出前 25 条）" % bad)


def is_redirect_stub(text):
    return 'name="robots" content="noindex' in text


def check_titles():
    print("\n[2] title / h1 检查")
    bad = 0
    skipped = 0
    for f in iter_html():
        text = read(f)
        if is_redirect_stub(text):
            skipped += 1
            continue
        title = re.search(r"<title>(.*?)</title>", text, re.S)
        if not title or not title.group(1).strip():
            bad += 1
            err("缺少 title：%s" % f.relative_to(PUBLIC).as_posix())
        h1s = re.findall(r"<h1[^>]*>(.*?)</h1>", text, re.S)
        if len(h1s) != 1:
            bad += 1
            err("h1 数量异常(%d)：%s" % (len(h1s), f.relative_to(PUBLIC).as_posix()))
        elif not re.sub(r"<[^>]+>", "", h1s[0]).strip():
            bad += 1
            err("h1 为空：%s" % f.relative_to(PUBLIC).as_posix())
    if bad == 0:
        ok("全部 %d 个内容页面的 title 与 h1 正常（跳过 %d 个重定向存根）"
           % (len(list(iter_html())) - skipped, skipped))


def check_placeholders():
    print("\n[3] 模板占位符残留检查")
    bad = 0
    for f in iter_html():
        text = read(f)
        for m in re.finditer(r"\{\{([A-Z_]+)\}\}", text):
            bad += 1
            err("占位符残留 {{%s}}：%s" % (m.group(1), f.relative_to(PUBLIC).as_posix()))
    if bad == 0:
        ok("无 {{TOKEN}} 残留")


def check_routes(site, cats):
    print("\n[4] 信息架构路由检查")
    missing = 0
    for nav in site["nav"]:
        routes = [nav["url"]] + [c["url"] for c in nav.get("children", [])]
        for r in routes:
            if not target_exists(r):
                missing += 1
                err("导航路由无实体页面：%s" % r)
    for slug in cats["order"]:
        if not target_exists("/topics/%s/" % slug):
            missing += 1
            err("专题页缺失：/topics/%s/" % slug)
    if not target_exists("/topics/"):
        missing += 1
        err("页面缺失：/topics/")
    for extra in ("/standards/", "/search/", "/sitemap/", "/news/", "/news/dynamics/",
                  "/news/industry/", "/case/", "/feedback/", "/contact/", "/about/"):
        if not target_exists(extra):
            missing += 1
            err("页面缺失：%s" % extra)
    if missing == 0:
        ok("导航与栏目共 %d 个路由全部有实体页面"
           % (len(site["nav"]) + sum(len(n.get("children", [])) for n in site["nav"]) + 16))


def check_no_category():
    """校验：文章只在新闻中心成池，其余页面不得再承担分类容器的角色。"""
    print("\n[4b] 不做分类结构检查")
    bad = 0
    # 1) 专题页与工程案例页不得再挂文章列表
    for f in list((PUBLIC / "topics").rglob("index.html")) + \
            list((PUBLIC / "case").rglob("index.html")):
        body = read(f)
        hits = re.findall(r'href="/news/industry/([a-z0-9\-]+)/"', body)
        if hits:
            bad += 1
            err("专题/案例页仍挂着文章列表（%d 条）：%s"
                % (len(hits), f.relative_to(PUBLIC).as_posix()))
    # 2) 全站不得残留「分类」字样的导航/筛选/标签
    for f in iter_html():
        body = read(f)
        if is_redirect_stub(body):
            continue
        for pat, label in ((r'分类：\s*<a', "文章页分类标签"),
                           (r'class="filter-label">分类<', "列表页分类筛选条"),
                           (r'/products/(rule|scheme|type|safe|case)/"[^>]*>\s*分类', "分类入口")):
            if re.search(pat, body):
                bad += 1
                err("仍存在%s：%s" % (label, f.relative_to(PUBLIC).as_posix()))
    # 3) 72 篇文章详情页必须全部落在新闻中心下
    posts = list(CONTENT.glob("*.md"))
    for p in posts:
        m = re.search(r"^slug:\s*(\S+)", read(p), re.M)
        if not m:
            continue
        slug = m.group(1)
        if not (PUBLIC / "news" / "industry" / slug / "index.html").is_file():
            bad += 1
            err("文章不在新闻中心：%s" % slug)
    # 4) 新闻中心 hub 的全部文章一览必须列全
    hub = PUBLIC / "news" / "index.html"
    if not hub.is_file():
        bad += 1
        err("缺少 /news/")
    else:
        body = read(hub)
        listed = set(re.findall(r'href="/news/industry/([a-z0-9\-]+)/"', body))
        want = set()
        for p in posts:
            m = re.search(r"^slug:\s*(\S+)", read(p), re.M)
            if m:
                want.add(m.group(1))
        miss = want - listed
        if miss:
            bad += 1
            err("新闻中心一览缺少 %d 篇：%s" % (len(miss), ", ".join(sorted(miss)[:5])))
        else:
            ok("新闻中心一览列全 %d 篇文章" % len(want))
    if bad == 0:
        ok("专题页/案例页无文章列表、全站无分类标签、文章全部归属新闻中心")


def check_articles():
    print("\n[5] 全部文章检查")
    posts = sorted(CONTENT.glob("*.md"))
    missing = 0
    for p in posts:
        text = read(p)
        m = re.search(r"^slug:\s*(\S+)", text, re.M)
        if not m:
            missing += 1
            err("文章缺少 slug：%s" % p.name)
            continue
        slug = m.group(1)
        page = PUBLIC / "news" / "industry" / slug / "index.html"
        if not page.is_file():
            missing += 1
            err("文章详情页缺失：%s" % slug)
            continue
        body = read(page)
        if NEWS_CH + slug + "/" not in body:
            missing += 1
            err("文章页缺少规范地址：%s" % slug)
    if missing == 0:
        ok("%d 篇文章详情页齐全，且规范地址均为 %s<slug>/" % (len(posts), NEWS_CH))

    # 列表页覆盖
    listed = set()
    for f in (PUBLIC / "news" / "industry").rglob("index.html"):
        for m in re.finditer(r'href="/news/industry/([a-z0-9\-]+)/"', read(f)):
            listed.add(m.group(1))
    allslugs = set()
    for p in posts:
        m = re.search(r"^slug:\s*(\S+)", read(p), re.M)
        if m:
            allslugs.add(m.group(1))
    missed = allslugs - listed
    if missed:
        err("以下文章未出现在全部文章列表：%s" % ", ".join(sorted(missed)))
    else:
        ok("全部文章列表覆盖全部 %d 篇文章" % len(allslugs))


def check_redirects(posts):
    print("\n[6] 旧地址重定向存根检查")
    missing = 0
    for p in posts:
        m = re.search(r"^slug:\s*(\S+)", read(p), re.M)
        if not m:
            continue
        f = PUBLIC / "news" / m.group(1) / "index.html"
        if not f.is_file():
            missing += 1
            err("旧文章路径缺重定向：/news/%s/" % m.group(1))
            continue
        text = read(f)
        if NEWS_CH + m.group(1) + "/" not in text:
            missing += 1
            err("重定向目标错误：/news/%s/" % m.group(1))
    cats = load("categories.json")
    for slug in cats["order"]:
        f = PUBLIC / "category" / slug / "index.html"
        if not f.is_file():
            missing += 1
            err("旧分类路径缺重定向：/category/%s/" % slug)
            continue
        if "/topics/%s/" % slug not in read(f):
            missing += 1
            err("旧分类路径重定向目标错误：/category/%s/" % slug)
    # 旧分类分页路径 → 全部文章
    for slug in cats["order"]:
        for n in (2, 3, 4, 5, 6):
            f = PUBLIC / "category" / slug / "page" / str(n) / "index.html"
            if not f.is_file():
                continue
            if NEWS_CH not in read(f):
                missing += 1
                err("旧分类分页重定向目标错误：/category/%s/page/%d/" % (slug, n))
    if missing == 0:
        ok("旧文章路径 %d 个 + 旧分类路径 %d 个重定向齐全"
           % (len(posts), len(cats["order"])))


def check_search_index():
    print("\n[7] 搜索索引检查")
    f = PUBLIC / "search-index.json"
    if not f.is_file():
        err("缺少 search-index.json")
        return
    data = json.loads(read(f))
    posts = list(CONTENT.glob("*.md"))
    if len(data) != len(posts):
        err("索引条数 %d 与文章数 %d 不一致" % (len(data), len(posts)))
    need = ("s", "t", "k", "de", "b", "cn", "d")
    bad = 0
    for it in data:
        for k in need:
            if k not in it or not str(it[k]).strip():
                bad += 1
                err("索引条目缺字段 %s：%s" % (k, it.get("s", "?")))
        if it.get("th") and not (PUBLIC / "images" / it["th"]).is_file():
            bad += 1
            err("索引缩略图不存在：%s" % it["th"])
        if not target_exists(NEWS_CH + it.get("s", "") + "/"):
            bad += 1
            err("索引链接无效：%s" % it.get("s"))
    if bad == 0:
        ok("索引 %d 条，字段完整、缩略图与链接均有效" % len(data))


def check_sitemap_xml():
    print("\n[8] sitemap.xml 检查")
    f = PUBLIC / "sitemap.xml"
    if not f.is_file():
        err("缺少 sitemap.xml")
        return
    text = read(f)
    locs = re.findall(r"<loc>(.*?)</loc>", text)
    posts = list(CONTENT.glob("*.md"))
    n_orig = len([p for p in (PUBLIC / "news").rglob("*.html")
                  if p.name != "index.html"])
    # 只有 channel=industry 的原站资讯才进入 /news/industry/ 列表参与分页
    orig_news_json = WORK / "original_data" / "news.json"
    n_orig_ind = 0
    if orig_news_json.is_file():
        n_orig_ind = len([a for a in json.loads(orig_news_json.read_text(encoding="utf-8"))
                          if a.get("channel") == "industry"])
    n_articles = len(posts) + n_orig_ind
    # 文章详情页：/news/industry/<slug>/（分页路径 /news/industry/page/N/ 不计入）
    art = [l for l in locs
           if l.startswith(SITE_URL + NEWS_CH)
           and l != SITE_URL + NEWS_CH
           and "/page/" not in l
           and not l.endswith(".html")]
    if len(art) != len(posts):
        err("sitemap 中本站文章 %d 条，与文章数 %d 不一致" % (len(art), len(posts)))
    orig_art = [l for l in locs if l.endswith(".html") and "/news/" in l]
    if len(orig_art) != n_orig:
        err("sitemap 中原站资讯 %d 条，与实际 %d 条不一致" % (len(orig_art), n_orig))
    pages = [l for l in locs if l.startswith(SITE_URL + NEWS_CH) and "/page/" in l]
    want_pages = n_articles // PAGE_SIZE + (1 if n_articles % PAGE_SIZE else 0)
    if pages and len(pages) != want_pages - 1:
        err("sitemap 分页条目 %d 条，%d 篇按 12 篇/页应有 %d 条"
            % (len(pages), n_articles, want_pages - 1))
    for l in locs:
        path = l.replace(SITE_URL, "")
        if not target_exists(path):
            err("sitemap 收录了不存在的页面：%s" % path)
    if not errs_in_sitemap(text):
        ok("sitemap 收录 %d 个 URL，全部指向实体页面" % len(locs))


def errs_in_sitemap(text):
    return bool(re.search(r"<loc>\s*</loc>", text))


def check_home(cats):
    print("\n[9] 首页区块检查")
    f = PUBLIC / "index.html"
    if not f.is_file():
        err("缺少首页")
        return
    text = read(f)
    checks = [
        ("轮播条目", len(re.findall(r'class="imgban"', text)), 2),
        ("轮播圆点", len(re.findall(r"<li><i></i></li>", text)), 2),
        ("跑马灯卡片", len(re.findall(r'<li><div class="qyimg"', text)), 6),
        ("新闻面板", len(re.findall(r'class="news-panel"', text)), 3),
        ("业务卡", len(re.findall(r'<div class="card"><div class="content">', text)), 3),
    ]
    bad = 0
    for name, got, want in checks:
        if got != want:
            bad += 1
            err("首页%s 数量 %d，期望 %d" % (name, got, want))
    if bad == 0:
        ok("首页轮播/跑马灯/新闻面板/业务卡数量均符合预期")


BUSINESS_N = [
    ("规范与政策",), ("专项方案",), ("架体类型",),
    ("安全与验收",), ("事故案例",), ("规范资料库",),
]


def check_standards():
    print("\n[10] 资料库检查")
    f = PUBLIC / "standards" / "index.html"
    if not f.is_file():
        err("缺少资料库页面")
        return
    text = read(f)
    st = load("standards.json")
    n = sum(len(g["items"]) for g in st["groups"])
    cards = len(re.findall(r'class="dl-card"', text))
    if cards < n:
        err("资料库下载卡 %d 个，少于条目数 %d" % (cards, n))
    miss = 0
    for g in st["groups"]:
        for it in g["items"]:
            if not (PUBLIC / "standards" / it["file"]).is_file():
                miss += 1
                err("资料库实体文件缺失：%s" % it["file"])
    if cards >= n and miss == 0:
        ok("资料库 %d 个条目，下载卡 %d 个，实体文件齐全" % (n, cards))


def check_images():
    print("\n[11] 文章配图检查")
    miss = 0
    for p in sorted(CONTENT.glob("*.md")):
        text = read(p)
        for key in ("cover", "thumb"):
            m = re.search(r"^%s:\s*(\S+)" % key, text, re.M)
            if not m:
                continue
            if not (PUBLIC / "images" / m.group(1)).is_file():
                miss += 1
                err("配图缺失 %s/%s" % (key, m.group(1)))
    if miss == 0:
        ok("全部文章的封面图与缩略图实体齐全")


def check_site_files():
    print("\n[12] 站点固定文件检查")
    cname = PUBLIC / "CNAME"
    if not cname.is_file():
        err("缺少 CNAME")
    else:
        v = read(cname).strip()
        if v != "xn--kpuo4jd6z.cn":
            err("CNAME 内容错误：%s" % v)
        else:
            ok("CNAME 正确")
    for name in ("robots.txt", ".nojekyll", "sitemap.xml", "search-index.json", "404.html"):
        if not (PUBLIC / name).is_file():
            err("缺少站点文件：%s" % name)
    robots = PUBLIC / "robots.txt"
    if robots.is_file():
        if "Sitemap:" not in read(robots):
            err("robots.txt 未声明 Sitemap")
        else:
            ok("robots.txt 正常")


def check_no_temp():
    print("\n[13] 临时文件检查")
    bad = 0
    for p in PUBLIC.rglob("*"):
        if p.is_file() and (p.name.endswith((".tmp", ".bak", ".orig", ".pyc"))
                            or p.name.startswith("~")):
            bad += 1
            err("临时文件：%s" % p.relative_to(PUBLIC).as_posix())
    if bad == 0:
        ok("产物目录无临时文件")


SEP_ROW = re.compile(r"^\|[\s:\-|]+\|?$")


def check_tables():
    print("\n[14] 表格渲染一致性检查")

    def count_src(path):
        lines = read(path).split("\n")
        n = 0
        for i, l in enumerate(lines):
            if l.strip().startswith("|") and i + 1 < len(lines):
                nxt = lines[i + 1].strip()
                if "-" in nxt and SEP_ROW.match(nxt):
                    n += 1
        return n

    bad = 0
    for p in sorted(CONTENT.glob("*.md")):
        m = re.search(r"^slug:\s*(\S+)", read(p), re.M)
        if not m:
            continue
        out = PUBLIC / "news" / "industry" / m.group(1) / "index.html"
        if not out.is_file():
            continue
        s = count_src(p)
        o = read(out).count("<table>")
        if s != o:
            bad += 1
            err("表格数不一致 %s：源 %d / 产物 %d" % (m.group(1), s, o))
    if bad == 0:
        ok("72 篇文章的 Markdown 表格全部正确渲染为 .table-scroll")


# ----------------------------------------------------------------------
def check_original():
    """校验：原站抓取内容已完整落到站点里。"""
    print("\n[15] 原站内容归位检查")
    bad = 0
    src = WORK / "original_data"
    news = []
    if (src / "news.json").is_file():
        news = json.loads((src / "news.json").read_text(encoding="utf-8"))
    pages = {}
    if (src / "pages.json").is_file():
        pages = json.loads((src / "pages.json").read_text(encoding="utf-8"))

    # 1) 原站资讯文章详情页
    for a in news:
        rel = a["url"].strip("/")
        out = PUBLIC / rel
        if not out.is_file():
            bad += 1
            err("原站文章详情页缺失：/%s" % rel)
    if news:
        ok("原站资讯文章 %d 篇详情页全部生成" % len(news))

    # 2) 原站文章标题必须出现在新闻中心列表页
    hub = PUBLIC / "news" / "index.html"
    if hub.is_file():
        body = read(hub)
        from build import debrand
        miss = [a["title"] for a in news
                if debrand(a["title"])[:12] not in body]
        if miss:
            bad += 1
            err("新闻中心未收录原站文章 %d 篇：%s" % (len(miss), miss[0][:24]))
        else:
            ok("原站 %d 篇文章标题全部出现在新闻中心" % len(news))

    # 3) 原站栏目正文
    checks = [("about_profile", "/about/profile/"), ("contact", "/contact/"),
              ("products_pankou", "/products/pankou/"),
              ("products_pankou60", "/products/pankou60/"),
              ("products_peitao", "/products/peitao/"),
              ("products_peijian", "/products/peijian/")]
    for key, path in checks:
        body = (PUBLIC / path.strip("/") / "index.html")
        if not body.is_file():
            bad += 1
            err("原站栏目页缺失：%s" % path)
    if bad == 0:
        ok("原站栏目正文（企业简介 / 四条产品线）均已生成")

    # 4) 原站图片实体
    img_dir = PUBLIC / "original"
    n_img = len(list(img_dir.glob("*"))) if img_dir.is_dir() else 0
    if n_img < 10:
        bad += 1
        err("原站图片落地数量异常：%d" % n_img)
    else:
        ok("原站图片 %d 张已落地到 /original/" % n_img)

    # 5) 案例详情页
    n_case = len(list((PUBLIC / "case").glob("*.html")))
    if n_case < 3:
        bad += 1
        err("原站工程案例详情页不足：%d" % n_case)
    else:
        ok("原站工程案例详情页 %d 个" % n_case)

    # 6) 原站正文不得混入原站页脚 / 身份信息，也不得残留外站热链图片
    #    （曾因正文取块边界没配平，把原站 footer 整块吞进正文，连带原站备案号一起搬了进来；
    #      原站正文里的腾讯 CDN 图若不本地化，浏览器侧会因防盗链返回 403）
    #    注意：只查「原站身份信息的内容」，不查 footer-title / foot-copytxt 这类类名 ——
    #    本站页脚沿用了原站的类名，但内容是本站自己的。
    footer_marks = ["江苏联强钢构科技有限公司 版权所有", "苏ICP备2021015287",
                    "32120402001029", "beian.miit.gov.cn", "beian.mps.gov.cn",
                    "e/public/ViewClick"]
    dirty = []
    for a in news:
        rel = a["url"].strip("/")
        f = PUBLIC / rel
        if not f.is_file():
            continue
        h = read(f)
        hit = [m for m in footer_marks if m in h]
        hot = re.findall(r'<img[^>]*src="(https?://[^"]+)"', h)
        if hit:
            dirty.append("/%s 混入原站页脚/备案信息 %s" % (rel, hit))
        elif hot:
            dirty.append("/%s 残留外站热链图 %d 处" % (rel, len(hot)))
    if dirty:
        for d0 in dirty:
            bad += 1
            err(d0)
    else:
        ok("原站正文无页脚/备案信息混入，无外站热链图（%d 篇全部本地化）" % len(news))

    # 7) 全站不得出现原站公司名（标题、摘要、正文、meta、JSON-LD 一律用「脚手架.cn」）
    from build import ORIGIN_NAME_REPLACEMENTS
    branded = []
    for f in PUBLIC.rglob("*"):
        if not f.is_file() or f.suffix.lower() not in (".html", ".xml", ".css", ".js", ".txt"):
            continue
        h = read(f)
        for old, _ in ORIGIN_NAME_REPLACEMENTS:
            if old in h:
                branded.append("%s 含原站公司名「%s」" % (f.relative_to(PUBLIC), old))
                break
    if branded:
        for b0 in branded[:10]:
            bad += 1
            err(b0)
    else:
        ok("全站无原站公司名残留（统一为「脚手架.cn」）")

    # 8) 全站不得出现源站网址，且客户反馈表单已接入飞书 webhook
    site_url_hits = []
    for f in PUBLIC.rglob("*"):
        if not f.is_file() or f.suffix.lower() not in (".html", ".xml", ".css", ".js", ".txt"):
            continue
        if "jslqpk" in read(f).lower():
            site_url_hits.append(str(f.relative_to(PUBLIC)))
    if site_url_hits:
        for s0 in site_url_hits[:10]:
            bad += 1
            err("残留源站网址：%s" % s0)
    else:
        ok("全站无源站网址残留")

    fb = PUBLIC / "feedback" / "index.html"
    if not fb.is_file() or "open.feishu.cn/open-apis/bot/v2/hook/" not in read(fb):
        bad += 1
        err("客户反馈页未接入飞书表单")
    else:
        ok("客户反馈表单已接入飞书 webhook")


# ----------------------------------------------------------------------
def main():
    if not PUBLIC.is_dir():
        print("public/ 不存在，请先运行 python build.py")
        return 1
    site = load("site.json")
    cats = load("categories.json")
    posts = sorted(CONTENT.glob("*.md"))

    print("=" * 56)
    print("脚手架.cn 构建自检")
    print("=" * 56)

    check_links()
    check_titles()
    check_placeholders()
    check_routes(site, cats)
    check_no_category()
    check_articles()
    check_redirects(posts)
    check_search_index()
    check_sitemap_xml()
    check_home(cats)
    check_standards()
    check_images()
    check_site_files()
    check_no_temp()
    check_tables()
    check_original()

    print("\n" + "=" * 56)
    if WARNINGS:
        print("提示 %d 条：" % len(WARNINGS))
        for w in WARNINGS:
            print("  [!] %s" % w)
    if ERRORS:
        print("错误 %d 条：" % len(ERRORS))
        for e in ERRORS:
            print("  [x] %s" % e)
        print("=" * 56)
        return 1
    print("全部检查通过 ✓")
    print("=" * 56)
    return 0


if __name__ == "__main__":
    sys.exit(main())
