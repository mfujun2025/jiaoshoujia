# -*- coding: utf-8 -*-
"""
生成复刻站用到的小图标与场景卡底图（全部自制，不搬运原站位图）。

产出 static/skin/images/：
  jt_f.png / jt_f1.png / jt_r.png / jt_r1.png   轮播左右箭头（普通/高亮）
  ico-time.png / ico-more.png                   新闻卡时间与箭头
  more.png / more1.png                          列表右侧箭头
  footico.png                                   页脚联系方式图标雪碧图
  ly1.jpg / ly2.jpg / ly3.jpg                   「产品使用领域」三张卡底图
"""
import os
import math

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "static", "skin", "images")
SRC = os.path.join(ROOT, "static", "images")
os.makedirs(OUT, exist_ok=True)

BLUE = (0, 105, 208)
BLUE_D = (0, 84, 163)
WHITE = (255, 255, 255)
GREY = (150, 158, 168)


def save(img, name):
    p = os.path.join(OUT, name)
    if img.mode == "RGBA":
        img.save(p, "PNG")
    else:
        img.save(p, "JPEG", quality=90)
    print("  %-18s %s" % (name, img.size))


# ----------------------------------------------------------------------
# 轮播左右箭头：半透明方块 + 实心三角
# ----------------------------------------------------------------------
def arrow(name, direction, color):
    W = H = 38
    s = 2  # 2 倍输出
    img = Image.new("RGBA", (W * s, H * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx, cy = W * s // 2, H * s // 2
    size = 8 * s
    if direction == "left":
        pts = [(cx + size // 2, cy - size), (cx + size // 2, cy + size), (cx - size // 2, cy)]
    else:
        pts = [(cx - size // 2, cy - size), (cx - size // 2, cy + size), (cx + size // 2, cy)]
    d.polygon(pts, fill=color)
    img = img.resize((W, H), Image.LANCZOS)
    save(img, name)


def make_arrows():
    # 普通态：白色半透明；高亮态：主题蓝
    arrow("jt_f.png", "left", (255, 255, 255, 170))
    arrow("jt_f1.png", "left", (255, 255, 255, 255))
    arrow("jt_r.png", "right", (255, 255, 255, 170))
    arrow("jt_r1.png", "right", (255, 255, 255, 255))


# ----------------------------------------------------------------------
# 时间图标 16x16：圆形表盘
# ----------------------------------------------------------------------
def make_ico_time():
    s = 4
    W = 16
    img = Image.new("RGBA", (W * s, W * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pad = 1 * s
    d.ellipse([pad, pad, W * s - pad, W * s - pad], outline=BLUE, width=s)
    cx = cy = W * s // 2
    d.line([(cx, cy), (cx, cy - 4 * s)], fill=BLUE, width=s)
    d.line([(cx, cy), (cx + 3 * s, cy + 2 * s)], fill=BLUE, width=s)
    save(img.resize((W, W), Image.LANCZOS), "ico-time.png")


# ----------------------------------------------------------------------
# 圆形箭头图标 20x20（Learn More 用）
# ----------------------------------------------------------------------
def make_ico_more():
    s = 4
    W = 20
    img = Image.new("RGBA", (W * s, W * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pad = 1 * s
    box = [pad, pad, W * s - pad, W * s - pad]
    d.arc(box, start=-40, end=290, fill=BLUE, width=s)
    # 箭头头部
    hx, hy = W * s - 3 * s, 4 * s
    d.polygon([(hx + 3 * s, hy - 2 * s), (hx + 3 * s, hy + 3 * s), (hx - 2 * s, hy)], fill=BLUE)
    save(img.resize((W, W), Image.LANCZOS), "ico-more.png")


# ----------------------------------------------------------------------
# 列表右侧小箭头 20x11
# ----------------------------------------------------------------------
def more_arrow(name, color):
    s = 4
    W, H = 20, 11
    img = Image.new("RGBA", (W * s, H * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx, cy = W * s // 2, H * s // 2
    w, h = 5 * s, 3 * s
    d.polygon([(cx - w, cy - h), (cx - w, cy + h), (cx + w, cy)], fill=color)
    save(img.resize((W, H), Image.LANCZOS), name)


# ----------------------------------------------------------------------
# 页脚图标雪碧图 24x120（地址/电话/传真/邮箱各 30px 一格）
# ----------------------------------------------------------------------
def make_footico():
    s = 4
    cell = 30
    W, H = 24, cell * 4
    img = Image.new("RGBA", (W * s, H * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = (140, 148, 160, 255)

    def base(top):
        return top * s

    # 0: 地址（定位针）
    y = base(0)
    cx = 12 * s
    d.ellipse([cx - 5 * s, y + 3 * s, cx + 5 * s, y + 13 * s], outline=c, width=s)
    d.ellipse([cx - 2 * s, y + 6 * s, cx + 2 * s, y + 10 * s], fill=c)
    d.polygon([(cx - 4 * s, y + 11 * s), (cx + 4 * s, y + 11 * s), (cx, y + 21 * s)], fill=c)

    # 1: 电话（听筒）
    y = base(cell)
    d.arc([cx - 8 * s, y + 2 * s, cx + 8 * s, y + 20 * s], start=140, end=40, fill=c, width=2 * s)
    d.rectangle([cx - 9 * s, y + 8 * s, cx - 4 * s, y + 13 * s], fill=c)
    d.rectangle([cx + 4 * s, y + 8 * s, cx + 9 * s, y + 13 * s], fill=c)

    # 2: 传真/移动（手机）
    y = base(cell * 2)
    d.rounded_rectangle([cx - 6 * s, y + 2 * s, cx + 6 * s, y + 20 * s], radius=2 * s,
                        outline=c, width=s)
    d.line([(cx - 3 * s, y + 17 * s), (cx + 3 * s, y + 17 * s)], fill=c, width=s)
    d.ellipse([cx - 1 * s, y + 5 * s, cx + 1 * s, y + 7 * s], fill=c)

    # 3: 邮箱
    y = base(cell * 3)
    d.rounded_rectangle([cx - 9 * s, y + 6 * s, cx + 9 * s, y + 18 * s], radius=2 * s,
                        outline=c, width=s)
    d.line([(cx - 9 * s, y + 6 * s), (cx, y + 13 * s), (cx + 9 * s, y + 6 * s)], fill=c, width=s)

    save(img.resize((W, H), Image.LANCZOS), "footico.png")


# ----------------------------------------------------------------------
# 「产品使用领域」三张场景卡底图 740x500（2 倍）
# ----------------------------------------------------------------------
def crop_fill(im, W, H):
    sw, sh = im.size
    scale = max(W / sw, H / sh)
    nw, nh = max(W, int(sw * scale + 0.5)), max(H, int(sh * scale + 0.5))
    im = im.resize((nw, nh), Image.LANCZOS)
    return im.crop(((nw - W) // 2, (nh - H) // 2, (nw - W) // 2 + W, (nh - H) // 2 + H))


def make_scene(src, name):
    W, H = 740, 500
    im = Image.open(os.path.join(SRC, src)).convert("RGB")
    im = crop_fill(im, W, H)
    # 压一层冷蓝，和整体品牌色一致
    tint = Image.new("RGB", (W, H), (12, 58, 110))
    im = Image.blend(im, tint, 0.16)
    save(im, name)


def main():
    print("生成图标与场景卡 ...")
    make_arrows()
    make_ico_time()
    make_ico_more()
    more_arrow("more.png", (185, 190, 196, 255))
    more_arrow("more1.png", (0, 105, 208, 255))
    make_footico()

    scenes = [
        ("pankou-shi-jiaoshoujia-cover.jpg", "ly1.jpg"),
        ("xuantiao-jiaoshoujia-gaishu-cover.jpg", "ly2.jpg"),
        ("jiaoshoujia-shouban-pu-she-cover.jpg", "ly3.jpg"),
    ]
    for src, name in scenes:
        if os.path.isfile(os.path.join(SRC, src)):
            make_scene(src, name)
    print("完成")


if __name__ == "__main__":
    main()
