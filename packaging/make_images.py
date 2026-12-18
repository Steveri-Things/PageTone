"""Makes the installer pictures from the PageTone icon, on the app's flat dark background.

  python packaging/make_images.py

Writes:
  packaging/windows/wizard-image.png   the tall picture on the left of the Windows installer
  packaging/windows/wizard-small.png   the small picture at the top right of the Windows installer

The PNG files are kept in git, so building does not need this script. Run it again after changing the icon.
Needs Pillow (pip install pillow).
"""
import os

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.join(ROOT, 'packaging')
ICON = os.path.join(ROOT, 'assets', 'brand', 'pagetone_v5_icon_1024.png')

BG = (18, 20, 22)          # #121416, bg-window in the house style
VIOLET = (139, 92, 246)    # #8b5cf6, the brand accent


def icon(size):
    return Image.open(ICON).convert('RGBA').resize((size, size), Image.LANCZOS)


def wizard_image():
    # 164:314 is the shape Inno Setup keeps; 410x785 stays sharp up to 200% display scaling.
    w, h = 410, 785
    im = Image.new('RGB', (w, h), BG)
    size = 300
    pic = icon(size)
    x, y = (w - size) // 2, (h - size) // 2 - 40
    ImageDraw.Draw(im).rounded_rectangle([x + 40, y + size + 36, x + size - 40, y + size + 42], 3, fill=VIOLET)
    im.paste(pic, (x, y), pic)
    im.save(os.path.join(HERE, 'windows', 'wizard-image.png'))


def wizard_small():
    # Square; 124x124 is Inno Setup's size at 200% scaling.
    im = Image.new('RGB', (124, 124), BG)
    pic = icon(124)
    im.paste(pic, (0, 0), pic)
    im.save(os.path.join(HERE, 'windows', 'wizard-small.png'))


if __name__ == '__main__':
    wizard_image()
    wizard_small()
    print('Installer pictures written to packaging/windows.')
