# -*- coding: utf-8 -*-
"""
补齐复刻工程缺失的图片素材：

  ly4.jpg / ly5.jpg / ly6.jpg   「内容板块」第 4~6 张业务卡底图
  about-scene.jpg                首页「关于脚手架.cn」右侧配图（437x258）

与 gen_icons.py 保持同一套视觉语言：取仓库自有封面图 → 等比裁剪填满 →
压一层冷蓝，使其与品牌色 #0054a3 / #0069d0 统一。
不搬运原站（江苏联强钢构）的任何图片。
"""
import os

from PIL import Image

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "static", "skin", "images")
SRC = os.path.join(ROOT, "static", "images")
os.makedirs(OUT, exist_ok=True)

TINT = (12, 58, 110)


def crop_fill(im, W, H):
    """等比裁剪填满目标尺寸（居中）。"""
    sw, sh = im.size
    scale = max(W / sw, H / sh)
    nw = max(W, int(sw * scale + 0.5))
    nh = max(H, int(sh * scale + 0.5))
    im = im.resize((nw, nh), Image.LANCZOS)
    left = (nw - W) // 2
    top = (nh - H) // 2
    return im.crop((left, top, left + W, top + H))


def scene(src, name, W, H, tint=0.16):
    p = os.path.join(SRC, src)
    if not os.path.isfile(p):
        print("  [skip] 缺少源图：%s" % src)
        return False
    im = Image.open(p).convert("RGB")
    im = crop_fill(im, W, H)
    layer = Image.new("RGB", (W, H), TINT)
    im = Image.blend(im, layer, tint)
    out = os.path.join(OUT, name)
    im.save(out, "JPEG", quality=90)
    print("  %-18s %s  <- %s" % (name, im.size, src))
    return True


def pick(*names):
    """从候选里挑第一个存在的封面图。"""
    for n in names:
        if os.path.isfile(os.path.join(SRC, n)):
            return n
    return None


def main():
    print("补齐场景卡与配图 ...")

    # 业务卡 4~6：安全验收 / 事故案例 / 规范标准
    picks = [
        (pick("jiaoshoujia-shiyong-qijian-jiancha-cover.jpg",
              "sep2026-inspection-cover.jpg",
              "jgj59-jiaoshoujia-pingfen-biao-cover.jpg"), "ly4.jpg"),
        (pick("jiaoshoujia-huozai-shigu-fupan-cover.jpg",
              "chaichu-shigu-fupan-cover.jpg",
              "mantang-jiaoshoujia-tanta-fupan-cover.jpg"), "ly5.jpg"),
        (pick("gb55034-2022-tongyong-guifan-cover.jpg",
              "jgj130-2011-qiangtiao-zhezheng-cover.jpg",
              "37ling-jiaoshoujia-mengkan-cover.jpg"), "ly6.jpg"),
    ]
    for src, name in picks:
        if src:
            scene(src, name, 740, 500)

    # 关于区块配图
    src = pick("jiaoshoujia-fangan-jiaodi-yanshou-cover.jpg",
               "jiaoshoujia-shouban-pu-she-cover.jpg",
               "koujian-shi-jiaoshoujia-cover.jpg")
    if src:
        scene(src, "about-scene.jpg", 437, 258, tint=0.12)

    print("完成")


if __name__ == "__main__":
    main()
