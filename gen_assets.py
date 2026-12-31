# -*- coding: utf-8 -*-
"""
生成脚手架.cn 复刻站所需的图片资源。

原则：复刻原站 jslqpk.com 的版式与视觉语言，但所有图片素材自行生成，
不搬运原站（江苏联强钢构）的品牌图、产品图与二维码。

产出（写入 static/skin/images/）：
  logo.png          210x70   站标
  banner1.jpg       1920x750 首页轮播图 1
  banner2.jpg       1920x780 首页轮播图 2
  news-bg.jpg       1920x759 新闻中心深蓝底
  about-bg.jpg      1920x500 关于区块底图
  （内页横幅不再自制：直接用原站 pan-about / pan-news / pan-contact / pan-pro 四张原图）
  qrcode.jpg        120x120  站点二维码
"""
import os
import sys
import math
import random

from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "static", "skin", "images")
SRC_IMAGES = os.path.join(ROOT, "static", "images")
os.makedirs(OUT, exist_ok=True)

FONT_BOLD = "C:/Windows/Fonts/msyhbd.ttc"
FONT_REG = "C:/Windows/Fonts/msyh.ttc"

# 取自原站设计系统的品牌色（蓝色系）
BLUE = (0, 84, 163)      # #0054a3
BLUE_LT = (0, 105, 208)  # #0069d0
NAVY = (24, 40, 70)
SLATE = (44, 62, 80)     # #2c3e50
WHITE = (255, 255, 255)


def font(path, size):
    return ImageFont.truetype(path, size)


def save(img, name):
    p = os.path.join(OUT, name)
    if img.mode == "RGBA":
        img.save(p, "PNG" if name.endswith(".png") else "PNG")
    else:
        img.save(p, "JPEG", quality=88, optimize=True)
    print("  %-18s %s" % (name, img.size))
    return p


# ----------------------------------------------------------------------
# 1. 站标：脚手架.cn
# ----------------------------------------------------------------------
def make_logo():
    W, H = 420, 140          # 输出 2 倍，原站尺寸 210x70
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # 左侧标记：脚手架立面网格（立杆 + 横杆 + 斜撑）
    gx, gy, gw, gh = 14, 18, 92, 104
    d.rectangle([gx, gy, gx + 5, gy + gh], fill=BLUE)
    d.rectangle([gx + gw - 5, gy, gx + gw, gy + gh], fill=BLUE)
    for i in range(1, 4):
        y = gy + gh * i // 4
        d.rectangle([gx, y, gx + gw, y + 4], fill=BLUE_LT)
    # 斜撑
    for i in range(3):
        x0 = gx + 8 + i * 26
        d.line([(x0, gy + gh - 8), (x0 + 22, gy + 12)], fill=BLUE_LT, width=4)

    # 文字
    f_main = font(FONT_BOLD, 50)
    f_dot = font(FONT_BOLD, 40)
    f_sub = font(FONT_REG, 22)
    d.text((122, 26), "脚手架", font=f_main, fill=SLATE)
    w = d.textlength("脚手架", font=f_main)
    d.text((122 + w + 2, 40), ".cn", font=f_dot, fill=BLUE)
    d.text((124, 88), "盘扣式脚手架销售", font=f_sub, fill=(150, 158, 168))
    return save(img, "logo.png")


# ----------------------------------------------------------------------
# 2. 首页轮播图：取仓库自有封面图，裁剪成横幅并压一层左暗右亮渐变
# ----------------------------------------------------------------------
def cover_source():
    """挑几张横向构图好的封面图做轮播底图。"""
    prefer = [
        "pankou-shi-jiaoshoujia-cover.jpg",
        "xuantiao-jiaoshoujia-gaishu-cover.jpg",
        "jiaoshoujia-shouban-pu-she-cover.jpg",
        "gaochu-zuoye-diaolan-bushi-xiao-pajia-cover.jpg",
        "jiaoshoujia-wuti-daji-cover.jpg",
    ]
    out = []
    for n in prefer:
        p = os.path.join(SRC_IMAGES, n)
        if os.path.isfile(p):
            out.append(p)
    if not out:
        out = [os.path.join(SRC_IMAGES, f) for f in sorted(os.listdir(SRC_IMAGES))
               if f.endswith("-cover.jpg")][:5]
    return out


def crop_fill(im, W, H):
    """等比裁剪填满目标尺寸。"""
    sw, sh = im.size
    scale = max(W / sw, H / sh)
    nw, nh = max(W, int(sw * scale + 0.5)), max(H, int(sh * scale + 0.5))
    im = im.resize((nw, nh), Image.LANCZOS)
    left = (nw - W) // 2
    top = (nh - H) // 2
    return im.crop((left, top, left + W, top + H))


def make_banner(src_path, W, H, name):
    im = Image.open(src_path).convert("RGB")
    im = crop_fill(im, W, H)

    # 底部压深，便于叠加白色文字
    grad = Image.new("L", (1, H), 0)
    gd = ImageDraw.Draw(grad)
    for y in range(H):
        t = y / float(H - 1)
        gd.point((0, y), fill=int(120 * (t ** 1.8)))
    dark = Image.new("RGB", (W, H), (10, 22, 40))
    im = Image.composite(dark, im, grad.resize((W, H)))

    # 轻微冷色统一
    tint = Image.new("RGB", (W, H), (16, 60, 110))
    im = Image.blend(im, tint, 0.10)
    return save(im, name)


# ----------------------------------------------------------------------
# 3. 新闻中心深蓝渐变底（仿原站 news-bg.jpg 的观感）
# ----------------------------------------------------------------------
def make_news_bg():
    W, H = 1920, 759
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    # 底色
    for y in range(H):
        t = y / float(H - 1)
        d.line([(0, y), (W, y)], fill=(8, 40, 78))
    im = im.filter(ImageFilter.GaussianBlur(1))

    # 大面积柔光
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([-300, -420, 1150, 700], fill=(26, 108, 196))
    gd.ellipse([900, 120, 2350, 1100], fill=(14, 74, 150))
    gd.ellipse([420, 380, 1500, 1050], fill=(20, 92, 172))
    glow = glow.filter(ImageFilter.GaussianBlur(150))
    im = Image.blend(im, glow, 0.72)

    # 细网格纹理（呼应脚手架意象）
    tex = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    td = ImageDraw.Draw(tex)
    step = 46
    for x in range(0, W, step):
        td.line([(x, 0), (x, H)], fill=(255, 255, 255, 12), width=1)
    for y in range(0, H, step):
        td.line([(0, y), (W, y)], fill=(255, 255, 255, 10), width=1)
    im = Image.alpha_composite(im.convert("RGBA"), tex).convert("RGB")

    # 右侧点阵渐隐
    dots = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dd = ImageDraw.Draw(dots)
    random.seed(7)
    for r in range(0, 22):
        for c in range(0, 34):
            x = 980 + c * 28
            y = 300 + r * 22
            a = max(0, 120 - r * 6 - c * 2)
            if a > 6:
                dd.ellipse([x, y, x + 4, y + 4], fill=(150, 205, 255, a))
    im = Image.alpha_composite(im.convert("RGBA"), dots).convert("RGB")
    return save(im, "news-bg.jpg")


# ----------------------------------------------------------------------
# 4. 关于区块底图（1920x500 浅色工程感）
# ----------------------------------------------------------------------
def make_about_bg():
    W, H = 1920, 500
    im = Image.new("RGB", (W, H), (243, 246, 249))
    d = ImageDraw.Draw(im)
    # 淡蓝线性渐层
    for x in range(W):
        t = x / float(W - 1)
        d.line([(x, 0), (x, H)], fill=(int(247 - 14 * t), int(250 - 12 * t), int(252 - 4 * t)))

    # 远处脚手架剪影
    sil = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sil)
    random.seed(11)
    base = H + 10
    for x in range(-40, W + 40, 46):
        sd.rectangle([x, 120, x + 5, base], fill=(198, 212, 226, 205))
    for y in range(150, base, 52):
        sd.rectangle([0, y, W, y + 4], fill=(203, 216, 229, 175))
    for x in range(0, W, 92):
        sd.line([(x, base), (x + 46, 150)], fill=(207, 219, 231, 130), width=3)
    sil = sil.filter(ImageFilter.GaussianBlur(1.1))
    im = Image.alpha_composite(im.convert("RGBA"), sil).convert("RGB")

    # 底部白色渐隐
    grad = Image.new("L", (1, H), 0)
    gd = ImageDraw.Draw(grad)
    for y in range(H):
        t = y / float(H - 1)
        gd.point((0, y), fill=int(255 * min(1.0, max(0.0, (t - 0.35) / 0.65))))
    white = Image.new("RGB", (W, H), (255, 255, 255))
    im = Image.composite(white, im, grad.resize((W, H)))
    return save(im, "about-bg.jpg")


# ----------------------------------------------------------------------
# 5. 内页横幅（1920x500）——统一蓝底 + 网格 + 中文主标题 + 英文副标
# ----------------------------------------------------------------------
def make_inner_banner(key, cn, en):
    W, H = 1920, 500
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    for x in range(W):
        t = x / float(W - 1)
        d.line([(x, 0), (x, H)],
               fill=(int(6 + 10 * t), int(52 + 26 * (1 - t)), int(104 + 40 * (1 - t))))

    glow = Image.new("RGB", (W, H), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([-200, -300, 1000, 620], fill=(24, 104, 190))
    gd.ellipse([1200, 100, 2200, 700], fill=(12, 66, 138))
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    im = Image.blend(im, glow, 0.6)

    tex = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    td = ImageDraw.Draw(tex)
    for x in range(0, W, 54):
        td.line([(x, 0), (x, H)], fill=(255, 255, 255, 14), width=1)
    for y in range(0, H, 54):
        td.line([(0, y), (W, y)], fill=(255, 255, 255, 12), width=1)
    im = Image.alpha_composite(im.convert("RGBA"), tex).convert("RGB")

    d = ImageDraw.Draw(im)
    f_cn = font(FONT_BOLD, 58)
    f_en = font(FONT_REG, 30)
    d.text((300, 196), cn, font=f_cn, fill=(255, 255, 255))
    d.text((304, 272), en, font=f_en, fill=(168, 200, 232))
    # 标题左侧竖条
    d.rectangle([252, 200, 260, 306], fill=(94, 178, 255))
    return save(im, "ban-%s.jpg" % key)


# ----------------------------------------------------------------------
# 6. 二维码（指向本站）
# ----------------------------------------------------------------------
def make_qr():
    import qrcode
    qr = qrcode.QRCode(version=None, box_size=10, border=1)
    qr.add_data("https://xn--kpuo4jd6z.cn/")
    qr.make(fit=True)
    im = qr.make_image(fill_color=(44, 62, 80), back_color="white").convert("RGB")
    im = im.resize((120, 120), Image.LANCZOS)
    return save(im, "qrcode.jpg")


def main():
    print("生成图片资源 ...")
    make_logo()

    covers = cover_source()
    if len(covers) >= 1:
        make_banner(covers[0], 1920, 750, "banner1.jpg")
    if len(covers) >= 2:
        make_banner(covers[1], 1920, 780, "banner2.jpg")
    elif len(covers) >= 1:
        make_banner(covers[0], 1920, 780, "banner2.jpg")

    make_news_bg()
    make_about_bg()

    banners = [
        ("about", "关于我们", "About us"),
        ("news", "新闻中心", "News center"),
        ("industry", "行业新闻", "Industry news"),
        ("dynamics", "公司动态", "Company dynamic"),
        ("standards", "规范标准", "Standards library"),
        ("products", "规范与标准", "Standards"),
        ("case", "工程案例", "Project case"),
        ("feedback", "客户反馈", "Feedback"),
        ("contact", "联系我们", "Contact us"),
    ]
    for key, cn, en in banners:
        make_inner_banner(key, cn, en)

    make_qr()
    print("完成 -> %s" % OUT)


if __name__ == "__main__":
    main()
