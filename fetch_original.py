# -*- coding: utf-8 -*-
"""
抓取原站 www.jslqpk.com 的线上完整内容，落到 work/original_data/。

产出：
  original_data/pages.json   各栏目页的正文 HTML 与结构化数据
  original_data/news.json    原站资讯文章（公司动态 + 行业新闻）全文
  original_data/images/      下载下来的配图
"""
import os, re, io, json, time, html, urllib.request, hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "original_data")
IMG = os.path.join(OUT, "images")
os.makedirs(IMG, exist_ok=True)

BASE = "https://www.jslqpk.com"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
CACHE = os.path.join(OUT, "_cache")
os.makedirs(CACHE, exist_ok=True)


def fetch(url, tries=6, referer=None):
    """带本地缓存的抓取：抓成功后落 HTML 缓存，代理故障重跑不再丢数据。"""
    key = hashlib.md5(url.encode("utf-8")).hexdigest()[:16] + ".html"
    cpath = os.path.join(CACHE, key)
    if os.path.exists(cpath) and os.path.getsize(cpath) > 200:
        return io.open(cpath, encoding="utf-8", errors="ignore").read()
    for i in range(tries):
        try:
            hdr = {"User-Agent": UA}
            if referer:
                hdr["Referer"] = referer
            req = urllib.request.Request(url, headers=hdr)
            with urllib.request.urlopen(req, timeout=45) as r:
                data = r.read()
            for enc in ("utf-8", "gbk", "gb18030"):
                try:
                    txt = data.decode(enc)
                    break
                except UnicodeDecodeError:
                    continue
            else:
                txt = data.decode("utf-8", "ignore")
            io.open(cpath, "w", encoding="utf-8").write(txt)
            return txt
        except Exception as e:
            if i == tries - 1:
                print("  !! 抓取失败", url, str(e)[:80])
                return ""
            time.sleep([3, 6, 12, 20, 30][min(i, 4)])
    return ""


def clean_html(s):
    s = re.sub(r"(?is)<script[^>]*>.*?</script>", "", s)
    s = re.sub(r"(?is)<style[^>]*>.*?</style>", "", s)
    s = re.sub(r"(?is)<!--.*?-->", "", s)
    s = re.sub(r'(?is)<p[^>]*class="pageLink"[^>]*>.*?</p>', "", s)
    return s.strip()


def strip_tags(s):
    s = re.sub(r"(?i)<br\s*/?>", "\n", s)
    s = re.sub(r"(?i)</(p|div|li|tr|h[1-6]|dd|dt|td)>", "\n", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    lines = [re.sub(r"[ \t\xa0　]+", " ", l).strip() for l in s.split("\n")]
    return "\n".join([l for l in lines if l])


def block(raw, start_re, ends=("<div class=\"Pages\"", "</footer>")):
    """按起始正则取块，到最近的结束标记为止。"""
    m = re.search(start_re, raw, re.S)
    if not m:
        return ""
    start = m.end()
    best = len(raw)
    for e in ends:
        i = raw.find(e, start)
        if i > 0:
            best = min(best, i)
    return raw[start:best]


def div_block(raw, start_re):
    """按 div 标签深度配平，精确取某个 div 容器内部 HTML。

    start_re 是容器开标签的正则。原站文章页的 .SinglePage 之后既没有 .Pages 也没有
    </footer>，用「最近结束标记」的取法会把整段原站页脚（含原站备案号）一起吞进正文，
    必须靠标签配平来定界。
    """
    m = re.search(start_re, raw, re.S)
    if not m:
        return ""
    start = m.end()
    depth = 1
    for t in re.finditer(r'<div\b[^>]*>|</div>', raw[start:], re.I):
        if t.group(0).lower().startswith("</"):
            depth -= 1
            if depth == 0:
                return raw[start:start + t.start()]
        else:
            depth += 1
    return raw[start:]


def inner_blocks(raw, cls):
    """返回所有 class="cls" 的兄弟块（按出现顺序切分）。"""
    parts = re.split(r'(?=<div class="%s")' % re.escape(cls), raw)
    out = []
    for p in parts[1:]:
        out.append(p)
    return out


# ---------------------------------------------------------------- 列表解析
LI_RE = re.compile(
    r'<li>\s*<div class="img[^"]*"[^>]*>(.*?)</div>\s*'
    r'<div class="date"[^>]*>(.*?)</div>\s*'
    r'<div class="tit"[^>]*>(.*?)</div>\s*'
    r'<p class="p"[^>]*>(.*?)</p>', re.S)


def parse_news_list(url):
    raw = fetch(url)
    if not raw:
        return []
    seg = block(raw, r'<div class="NewsList"[^>]*>', ends=("<div class=\"Pages\"", "</footer>"))
    items = []
    for m in LI_RE.finditer(seg):
        imgblk, dateblk, titblk, pblk = m.groups()
        href = re.search(r'href="([^"]+)"', imgblk)
        src = re.search(r'src="([^"]+)"', imgblk)
        alt = re.search(r'alt="([^"]*)"', imgblk)
        date = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", dateblk)).strip()[:10]
        tlink = re.search(r'href="([^"]+)"[^>]*>(.*?)</a>', titblk, re.S)
        title = strip_tags(tlink.group(2)) if tlink else ""
        desc = strip_tags(pblk)
        if not href or not title:
            continue
        items.append({"url": href.group(1), "title": title, "date": date,
                      "desc": desc, "thumb": src.group(1) if src else "",
                      "thumb_alt": alt.group(1) if alt else title})
    return items


def parse_news_detail(url):
    raw = fetch(url)
    if not raw:
        return None
    ti = block(raw, r'<div class="Titleinfo"[^>]*>', ends=("<div class=\"SinglePage\"",))
    m = re.search(r'<h[12][^>]*class="tit"[^>]*>(.*?)</h[12]>', ti, re.S)
    title = strip_tags(m.group(1)) if m else ""
    m = re.search(r'发布时间：\s*([0-9\-: ]+)', ti)
    dt = m.group(1).strip() if m else ""
    body = clean_html(div_block(raw, r'<div class="SinglePage"[^>]*>'))
    return {"title": title, "datetime": dt, "body": body.strip()}


# ---------------------------------------------------------------- 图片下载
def download_img(rel):
    if not rel:
        return ""
    url = rel if rel.startswith("http") else BASE + rel
    ext = os.path.splitext(url.split("?")[0])[1].lower()
    if ext not in (".jpg", ".jpeg", ".png", ".gif", ".webp"):
        ext = ".jpg"
    name = hashlib.md5(url.encode("utf-8")).hexdigest()[:12] + ext
    dest = os.path.join(IMG, name)
    if os.path.exists(dest) and os.path.getsize(dest) > 500:
        return "images/" + name
    data = b""
    for i in range(3):
        try:
            headers = {"User-Agent": UA}
            # 只在图片属于原站时带原站 Referer：外站 CDN（如腾讯 inews.gtimg.com）
            # 会以「盗链」为由返回 403，带错 Referer 反而下载不到。
            if url.startswith(BASE):
                headers["Referer"] = BASE + "/"
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            break
        except Exception:
            time.sleep(1.5 * (i + 1))
    if len(data) < 500:
        return ""
    io.open(dest, "wb").write(data)
    return "images/" + name


def parse_qylist(raw):
    """产品列表（ul.qylist）：图片 + 名称 + 可选详情链接。"""
    m = re.search(r'<ul class="qylist"[^>]*>(.*?)</ul>', raw, re.S)
    if not m:
        return []
    out = []
    for li in re.findall(r'<li>(.*?)</li>', m.group(1), re.S):
        im = re.search(r'<img src="([^"]+)"[^>]*alt="([^"]*)"', li)
        if not im:
            im = re.search(r'<img src="([^"]+)"', li)
            if not im:
                continue
            alt = ""
        else:
            alt = im.group(2)
        tit = re.search(r'<div class="boxtit"[^>]*>(.*?)</div>', li, re.S)
        name = strip_tags(tit.group(1)) if tit else alt
        link = re.search(r'href="([^"]+)"', li)
        out.append({"name": name, "img": im.group(1), "alt": alt or name,
                    "url": link.group(1) if link else ""})
    return out


def main():
    pages = {}
    news = []

    # ---------------- 资讯文章 ----------------
    for ch, chname, listpath in (("dynamics", "公司动态", "/news/dynamics/"),
                                  ("industry", "行业新闻", "/news/industry/")):
        items = parse_news_list(BASE + listpath)
        print("[%s] 列表条目 %d" % (chname, len(items)))
        for it in items:
            det = parse_news_detail(BASE + it["url"])
            if not det or not det["body"]:
                print("   !! 正文为空", it["url"])
                continue
            it["channel"] = ch
            it["channel_name"] = chname
            it["datetime"] = det["datetime"]
            it["body"] = det["body"]
            it["thumb_local"] = download_img(it["thumb"])
            news.append(it)
            print("   -", it["date"], it["title"][:40])

    # ---------------- 栏目页 ----------------
    targets = [
        ("/about/profile/", "about_profile"),
        ("/about/honor/", "about_honor"),
        ("/about/vod/", "about_vod"),
        ("/about/factory/", "about_factory"),
        ("/products/", "products"),
        ("/products/pankou/", "products_pankou"),
        ("/products/pankou60/", "products_pankou60"),
        ("/products/peitao/", "products_peitao"),
        ("/products/peijian/", "products_peijian"),
        ("/case/", "case"),
        ("/contact/", "contact"),
        ("/feedback/", "feedback"),
    ]
    for path, key in targets:
        raw = fetch(BASE + path)
        if not raw:
            continue
        body = clean_html(div_block(raw, r'<div class="SinglePage"[^>]*>'))
        m = re.search(r'<h[12][^>]*class="tit"[^>]*>(.*?)</h[12]>', raw, re.S)
        title = strip_tags(m.group(1)) if m else ""
        entry = {"path": path, "title": title, "text": strip_tags(body), "body": body}
        # 产品列表页
        ql = parse_qylist(raw)
        if ql:
            entry["items"] = []
            for it in ql:
                it = dict(it)
                it["img_local"] = download_img(it["img"])
                entry["items"].append(it)
        # 案例页：图集
        case_items = []
        for seg in inner_blocks(raw, "case-item"):
            im = re.search(r'<img src="([^"]+)"[^>]*alt="([^"]*)"', seg)
            ti = re.search(r'<div class="tit"[^>]*>(.*?)</div>', seg, re.S)
            if im or ti:
                case_items.append({"img": im.group(1) if im else "",
                                   "alt": (im.group(2) if im else "") or "",
                                   "title": strip_tags(ti.group(1)) if ti else (im.group(2) if im else ""),
                                   "img_local": download_img(im.group(1)) if im else ""})
        if case_items:
            entry["items"] = case_items
        # 反馈页：表单字段
        if key == "feedback":
            fields = []
            for m2 in re.finditer(r'<(input|textarea)[^>]*name="([^"]+)"[^>]*>', raw, re.I):
                if m2.group(2) in ("submit", "bid", "ecmsfrom"):
                    continue
                fields.append({"type": m2.group(1).lower(), "name": m2.group(2)})
            entry["fields"] = fields
        pages[key] = entry
        print("[页面] %-24s %-22s (%d 字%s)"
              % (path, title[:22], len(strip_tags(body)),
                 "，产品 %d 项" % len(entry.get("items", [])) if entry.get("items") else ""))

    # ---------------- 首页区块 ----------------
    raw = fetch(BASE + "/")
    if raw:
        home = {}
        mq = block(raw, r'<div id="marquee1"[^>]*>', ends=("<div class=\"bi-more\"",))
        home["marquee"] = [strip_tags(x) for x in
                           re.findall(r'<div class="boxtit">\s*<a[^>]*>(.*?)</a>', mq, re.S)]
        inews = block(raw, r'<div class="inewslist"[^>]*>', ends=("</div>\n\t</div>\n</div>", "<footer"))
        home["news"] = []
        for b in inner_blocks(inews, "news-panel"):
            t = re.search(r'class="title"[^>]*>(.*?)</a>', b, re.S)
            ti = re.search(r'<div class="time"[^>]*>(.*?)</div>', b, re.S)
            dsc = re.search(r'<div class="text"[^>]*>(.*?)</div>', b, re.S)
            lnk = re.search(r'href="([^"]+)"[^>]*class="title"', b)
            th = re.search(r'background-image:url\(([^)]+)\)', b)
            if t:
                home["news"].append({
                    "title": strip_tags(t.group(1)),
                    "date": strip_tags(ti.group(1)) if ti else "",
                    "desc": strip_tags(dsc.group(1)) if dsc else "",
                    "url": lnk.group(1) if lnk else "",
                    "thumb": th.group(1) if th else "",
                    "thumb_local": download_img(th.group(1)) if th else ""})
        biz = block(raw, r'<div class="business clearfix"[^>]*>', ends=("<div class=\"compinfo\"",))
        home["business"] = []
        for b in inner_blocks(biz, "card"):
            ti = re.search(r'<h2 class="title">(.*?)</h2>', b, re.S)
            cp = re.search(r'<p class="copy">(.*?)</p>', b, re.S)
            lk = re.search(r'href="([^"]+)"', b)
            if ti:
                home["business"].append({"title": strip_tags(ti.group(1)),
                                         "copy": strip_tags(cp.group(1)) if cp else "",
                                         "url": lk.group(1) if lk else "/"})
        ci = block(raw, r'<div class="cp-left"[^>]*>', ends=("<div class=\"cp-right\"",))
        t2 = re.search(r'<div class="cl-title">(.*?)</div>', ci, re.S)
        c2 = re.search(r'<div class="cl-content">(.*?)</div>', ci, re.S)
        home["company_title"] = strip_tags(t2.group(1)) if t2 else ""
        home["company_text"] = strip_tags(c2.group(1)) if c2 else ""
        home["company_links"] = [{"text": strip_tags(a), "url": u} for u, a in
                                  re.findall(r'<a href="([^"]+)">([^<]+)</a>', ci)]
        fc = block(raw, r'<div class="foot-contact"[^>]*>', ends=("<div class=\"foot-focus\"",))
        home["footer_contact"] = [strip_tags(x) for x in re.findall(r'<li>(.*?)</li>', fc, re.S)]
        home["copyright"] = strip_tags(block(raw, r'<div class="foot-copytxt[^"]*"[^>]*>'))
        pages["home"] = {"path": "/", "title": "首页", "text": "", "body": "", "home": home}
        print("[首页] 跑马灯 %d / 新闻 %d / 领域 %d"
              % (len(home["marquee"]), len(home["news"]), len(home["business"])))

    io.open(os.path.join(OUT, "pages.json"), "w", encoding="utf-8").write(
        json.dumps(pages, ensure_ascii=False, indent=1))
    io.open(os.path.join(OUT, "news.json"), "w", encoding="utf-8").write(
        json.dumps(news, ensure_ascii=False, indent=1))
    print("\n文章 %d 篇 / 页面 %d 个 / 图片 %d 张"
          % (len(news), len(pages), len(os.listdir(IMG))))


if __name__ == "__main__":
    main()
