# -*- coding: utf-8 -*-
"""品牌页「页首引子」底图：由 about-overture.webp 派生出两个版式用的尺寸

1) about-overture.webp     桌面：把 2:1 的实拍图放到更宽的画布正中，左右羽化进近黑，
                           宽高比 ~3.2:1 —— 图上不满铺也不出现硬边信箱条。
2) about-overture-sq.webp  移动：从同一张母图居中等比裁一条更方的（1.4:1），
                           竖屏下 cover 不会把青铜器放大到只剩一只羊头。

母图（2200×1114）保持不动，产物写到 content/图片/，由 build_content.py 同步进 oss/assets。
"""
import os
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(HERE, 'src', 'about-overture-master.webp')
OUT = os.path.join(ROOT, 'content', '图片')

# 画布补边的底色：比站点 #101114 再暗一点，羽化后不会露出接缝
PAD = (9, 10, 12)


def smoothstep(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def wide(im, target_ratio=2.6, feather=280):
    """把 im 放到 target_ratio 的画布正中，左右羽化进 PAD 色"""
    w, h = im.size
    cw = int(round(h * target_ratio))
    x0 = (cw - w) // 2
    canvas = np.zeros((h, cw, 3), np.float32)
    canvas[:, :, 0], canvas[:, :, 1], canvas[:, :, 2] = PAD

    a = np.array(im.convert('RGB')).astype(np.float32)
    # 横向 alpha：两侧 feather 像素内 0 → 1
    x = np.arange(w, dtype=np.float32)
    left = smoothstep(x / feather)
    right = smoothstep((w - 1 - x) / feather)
    alpha = np.minimum(left, right)[None, :, None]

    seg = canvas[:, x0:x0 + w, :]
    canvas[:, x0:x0 + w, :] = a * alpha + seg * (1.0 - alpha)
    return Image.fromarray(np.clip(canvas, 0, 255).astype(np.uint8), 'RGB')


def square(im, ratio=1.4, bias=-0.05):
    """大致居中等比裁到 ratio:1（宽:高），保留全部高度。
    bias 是向左偏移的比例 —— 母图右缘有观众的手/袖子，别让它落在竖屏取景边上。"""
    w, h = im.size
    cw = int(round(h * ratio))
    if cw >= w:
        return im
    x0 = int(round((w - cw) / 2 + w * bias))
    x0 = max(0, min(w - cw, x0))
    return im.crop((x0, 0, x0 + cw, h))


def pop(im, cutoff=0.6, gamma=0.88, radius=2.0, percent=65):
    """小屏版单独提一口气：手机上图只剩 350px 宽、还压在文字底下，
    原图的博物馆玻璃反光会糊成一片灰雾，这里做轻度拉伸 + 提暗部 + 锐化，
    让方尊和羊角还能认出来（CSS 里只再提亮度，不再靠它拉对比）。"""
    from PIL import ImageOps, ImageFilter
    im = ImageOps.autocontrast(im, cutoff=cutoff)
    lut = [min(255, int(round(255.0 * ((i / 255.0) ** gamma)))) for i in range(256)]
    im = im.point(lut * 3)
    return im.filter(ImageFilter.UnsharpMask(radius=radius, percent=percent, threshold=3))


# 母图左缘 13% 是博物馆展柜的灯光和白墙（比器物本身亮得多），
# 摆在页面左边缘会抢眼，出图前先裁掉
LEFT_TRIM = 0.13


def main():
    im = Image.open(SRC).convert('RGB')
    print('母图', im.size)
    if LEFT_TRIM > 0:
        cut = int(round(im.size[0] * LEFT_TRIM))
        im = im.crop((cut, 0, im.size[0], im.size[1]))
        print('  裁掉左缘 %dpx →' % cut, im.size)

    w = wide(im, 2.6, 280)
    p1 = os.path.join(OUT, 'about-overture.webp')
    w.save(p1, 'WEBP', quality=84, method=6)
    print('桌面', w.size, '%.0f KB' % (os.path.getsize(p1) / 1024))

    s = square(im, 1.4, bias=-0.05)
    # 手机上这张最多按 716 设备像素渲染（358 CSS px × 2x），1240 宽够用还省流量
    if s.size[0] > 1240:
        s = s.resize((1240, round(s.size[1] * 1240 / s.size[0])), Image.LANCZOS)
    s = pop(s)
    p2 = os.path.join(OUT, 'about-overture-sq.webp')
    s.save(p2, 'WEBP', quality=74, method=6)
    print('移动', s.size, '%.0f KB' % (os.path.getsize(p2) / 1024))


if __name__ == '__main__':
    main()
