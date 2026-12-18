"""source images -> WebP (quality 83, method 6), keeping originals backed up elsewhere."""
from PIL import Image
import os

SRC = 'content/图片'
tot_old = tot_new = 0
count = 0
for root, _dirs, files in os.walk(SRC):
    for fn in sorted(files):
        ext = fn.rsplit('.', 1)[-1].lower()
        if ext not in ('jpg', 'jpeg', 'png'):
            continue
        src = os.path.join(root, fn)
        dst = os.path.join(root, fn.rsplit('.', 1)[0] + '.webp')
        try:
            im = Image.open(src)
            if im.mode == 'P' and 'transparency' in im.info:
                im = im.convert('RGBA')
            elif im.mode not in ('RGB', 'RGBA'):
                im = im.convert('RGB' if 'A' not in im.getbands() else 'RGBA')
            im.save(dst, 'WEBP', quality=83, method=6)
        except Exception as e:
            print('FAIL', src, e)
            continue
        old, new = os.path.getsize(src), os.path.getsize(dst)
        tot_old += old
        tot_new += new
        count += 1
        print('%-58s %7.0fKB -> %7.0fKB  (%+.0f%%)' % (
            src.replace('\\', '/'), old / 1024, new / 1024, (new - old) * 100.0 / old))
        os.remove(src)

print('\n转换 %d 张: %.1fMB -> %.1fMB (减少 %.1f%%)' % (
    count, tot_old / 1048576, tot_new / 1048576, (1 - tot_new / tot_old) * 100))
