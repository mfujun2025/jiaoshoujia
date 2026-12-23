# -*- coding: utf-8 -*-
"""
后处理：基于 fetch_original.py 的缓存，修正各栏目页解析、正文图片本地化、外链站内化。

产出（覆盖 original_data/pages.json、news.json）：
  pages.json  各栏目页正文 + 产品图集 + 案例图集 + 表单字段
  news.json   原站资讯文章（正文图片已本地化、外链已站内化）
"""
import os, re, io, json, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fetch_original import (BASE, OUT, IMG, fetch, clean_html, strip_tags,
                            block, inner_blocks, download_img, parse_qylist)

SITE = "https://xn--kpuo4jd6z.cn"


def localize_images(html_text):
    """把正文里的外站图片换成已下载到本站的相对路径。"""
    def rep(m):
        src = m.group(2)
        if not src or src.startswith("data:"):
            return m.group(0)
        local = download_img(src)
        if not local:
            return m.group(0)
        return "%s%s%s" % (m.group(1), "/original_data/" + local, m.group(3))
    return re.sub(r'(<img\b[^>]*\bsrc=")([^"]+)(")', rep, html_text)


def relink(html_text):
    """正文里的原站绝对链接改为站内对应路径。"""
    mapping = {
        "/news/dynamics/": "/news/dynamics/",
        "/news/industry/": "/news/industry/",
        "/products/": "/products/",
        "/about/": "/about/",
        "/case/": "/case/",
        "/contact/": "/contact/",
        "/feedback/": "/feedback/",
        "/news/": "/news/",
    }
    def rep(m):
        href = m.group(2)
        if href.startswith("http"):
            rest = href[len(BASE):] if href.startswith(BASE) else None
            if rest is None:
                return m.group(0)
            for pre in mapping:
                if rest.startswith(pre):
                    return '%s"%s%s"' % (m.group(1), rest, m.group(3))
        return m.group(0)
    return re.sub(r'(<a\b[^>]*\bhref=")([^"]+)(")', rep, html_text)


def parse_product(raw, key):
    """产品页：主图 + 说明 + 参数表 + 图集。"""
    out = {}
    sp = block(raw, r'<div class="SinglePage"[^>]*>', ends=("<div class=\"Pages\"", "<footer"))
    sp_clean = clean_html(sp)
    zoom = re.search(r'<div class="zoom-small-image"[^>]*>(.*?)</div>\s*</div>', sp, re.S)
    main_img = ""
    thumbs = []
    if zoom:
        z = zoom.group(1)
        mi = re.search(r'<img[^>]*src="([^"]+)"', z)
        main_img = mi.group(1) if mi else ""
        for ti in re.findall(r'<img[^>]*src="([^"]+)"', z)[1:]:
            thumbs.append(ti)
    # 真实展示区：cpdetails 里的产品图与说明
    cp = re.search(r'<div class="cpdetails"[^>]*>(.*?)(?:</div>\s*</div>\s*</div>|<footer)', sp, re.S)
    cp_html = clean_html(cp.group(1)) if cp else sp_clean
    gallery = []
    for src in re.findall(r'<img[^>]*src="([^"]+)"', cp_html):
        if src not in [g["src"] for g in gallery]:
            gallery.append({"src": src, "local": download_img(src)})
    out["main_img"] = main_img
    out["main_img_local"] = download_img(main_img) if main_img else ""
    out["thumbs"] = [{"src": t, "local": download_img(t)} for t in thumbs]
    out["gallery"] = gallery
    st = re.search(r'<div class="smalltxt"[^>]*>(.*?)</div>', sp, re.S)
    out["small_text"] = strip_tags(st.group(1)) if st else ""
    rows = []
    for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', cp_html, re.S):
        tds = [strip_tags(x) for x in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', tr, re.S)]
        if any(tds):
            rows.append(tds)
    out["spec_rows"] = rows
    ql = parse_qylist(raw)
    if ql:
        items = []
        for it in ql:
            it = dict(it)
            it["img_local"] = download_img(it["img"])
            items.append(it)
        out["items"] = items
    return out


def main():
    pages = json.load(io.open(os.path.join(OUT, "pages.json"), encoding="utf-8"))
    news = json.load(io.open(os.path.join(OUT, "news.json"), encoding="utf-8"))

    # ---------- 资讯文章：图片本地化 + 外链站内化 ----------
    for a in news:
        a["body"] = relink(localize_images(a["body"]))
        if a.get("thumb_local"):
            # 幂等：始终保持 "images/<file>" 形式，多次重跑不累积前缀
            a["thumb_local"] = "images/" + a["thumb_local"].split("/")[-1]
    print("资讯文章 %d 篇，图片本地化完成" % len(news))

    # ---------- 关于我们 4 个子页 ----------
    for key in ("about_honor", "about_vod", "about_factory"):
        raw = fetch(BASE + pages[key]["path"])
        seg = block(raw, r'<div class="trorh[^"]*"[^>]*>', ends=("<div class=\"Pages\"", "</footer>"))
        seg = clean_html(seg)
        txt = strip_tags(seg)
        imgs = []
        for src, alt in re.findall(r'<img[^>]*src="([^"]+)"[^>]*alt="([^"]*)"', seg):
            imgs.append({"src": src, "alt": alt, "local": download_img(src)})
        pages[key]["text"] = txt
        pages[key]["body"] = localize_images(seg)
        pages[key]["items"] = imgs
        print("[%s] %d 字，图片 %d 张" % (key, len(txt), len(imgs)))

    # ---------- 企业简介：图片本地化 ----------
    raw = fetch(BASE + pages["about_profile"]["path"])
    body = clean_html(block(raw, r'<div class="SinglePage"[^>]*>',
                            ends=("<div class=\"Pages\"", "<footer")))
    pages["about_profile"]["body"] = localize_images(body)
    pages["about_profile"]["text"] = strip_tags(body)
    print("[about_profile] %d 字" % len(pages["about_profile"]["text"]))

    # ---------- 产品 4 个子页 ----------
    for key in ("products", "products_pankou", "products_pankou60",
                "products_peitao", "products_peijian"):
        raw = fetch(BASE + pages[key]["path"])
        info = parse_product(raw, key)
        pages[key].update(info)
        body = clean_html(block(raw, r'<div class="SinglePage"[^>]*>',
                                ends=("<div class=\"Pages\"", "<footer")))
        pages[key]["body"] = localize_images(body)
        pages[key]["text"] = strip_tags(body)
        print("[%s] 说明 %d 字，图集 %d 项，主图 %s"
              % (key, len(pages[key]["text"]), len(info.get("items", [])),
                 info.get("main_img_local") or "无"))

    # ---------- 工程案例 ----------
    raw = fetch(BASE + pages["case"]["path"])
    seg = clean_html(block(raw, r'<div class="trorh[^"]*"[^>]*>',
                           ends=("<div class=\"Pages\"", "<footer")))
    items = []
    for li in re.findall(r'<li>(.*?)</li>', seg, re.S):
        im = re.search(r'<img[^>]*src="([^"]+)"[^>]*alt="([^"]*)"', li)
        lk = re.search(r'href="([^"]+)"', li)
        ti = re.search(r'<div class="boxtit"[^>]*>(.*?)</div>', li, re.S)
        if not im:
            continue
        title = strip_tags(ti.group(1)) if ti else im.group(2)
        url = lk.group(1) if lk else ""
        url = re.sub(r"\?v=\w+$", "", url)
        # 案例详情正文
        detail = ""
        if url:
            d = fetch(BASE + url)
            dbody = clean_html(block(d, r'<div class="SinglePage"[^>]*>',
                                    ends=("<div class=\"Pages\"", "<footer")))
            detail = localize_images(dbody)
        items.append({"img": im.group(1), "alt": im.group(2), "url": url,
                      "img_local": download_img(im.group(1)),
                      "title": title, "detail": detail})
    pages["case"]["items"] = items
    pages["case"]["body"] = localize_images(seg)
    pages["case"]["text"] = strip_tags(seg)
    print("[case] 案例 %d 个（详情已抓取）" % len(items))

    # ---------- 联系我们 ----------
    raw = fetch(BASE + pages["contact"]["path"])
    seg = clean_html(block(raw, r'<div class="SinglePage"[^>]*>',
                           ends=("<div class=\"Pages\"", "<footer")))
    pages["contact"]["body"] = localize_images(seg)
    pages["contact"]["text"] = strip_tags(seg)
    print("[contact] %d 字" % len(pages["contact"]["text"]))

    # ---------- 客户反馈：表单字段与标签 ----------
    raw = fetch(BASE + pages["feedback"]["path"])
    form = re.search(r"<form[^>]*>(.*?)</form>", raw, re.S)
    fbody = clean_html(form.group(1)) if form else ""
    fields = []
    for m in re.finditer(r'<p>(.*?)</p>', fbody, re.S):
        label = strip_tags(m.group(1))
        if label:
            fields.append({"label": label})
    pages["feedback"]["body"] = localize_images(fbody)
    pages["feedback"]["text"] = strip_tags(fbody)
    pages["feedback"]["labels"] = fields
    print("[feedback] 字段 %d 个：%s"
          % (len(fields), " / ".join(f["label"] for f in fields)))

    io.open(os.path.join(OUT, "pages.json"), "w", encoding="utf-8").write(
        json.dumps(pages, ensure_ascii=False, indent=1))
    io.open(os.path.join(OUT, "news.json"), "w", encoding="utf-8").write(
        json.dumps(news, ensure_ascii=False, indent=1))
    print("\n已更新 pages.json / news.json；本地图片 %d 张" % len(os.listdir(IMG)))


if __name__ == "__main__":
    main()
