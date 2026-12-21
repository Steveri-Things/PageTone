"""Release steps for PageTone, shared by Release.bat (Windows and Linux) and the GitHub Actions build (macOS).

  python release.py prepare          print the next version number (checks CHANGELOG.md)
  python release.py package VERSION  copy this system's program files into dist/PageTone and write the version
  python release.py finish VERSION   after a build by hand: save the version and the date
  python release.py docs VERSION     the manual and changelog PDFs in installer/, for builds with changes

Uses only the Python standard library, so any Python 3 can run it.
PageTone is not frozen into an executable: the installers carry these files, and a setup step installs Python,
the packages and the voice model on the user's computer (Setup.bat on Windows, setup.sh on macOS and Linux).
Installers: installer.iss (Windows), packaging/build_mac.sh (.dmg), packaging/build_linux.sh (.tar.gz).
"""
import base64
import datetime
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = os.path.dirname(os.path.abspath(__file__))
PROGRAM_DIR = os.path.join(ROOT, 'dist', 'PageTone')
UNRELEASED = re.compile(r'(?m)^## Unreleased[ \t\r]*$')

def fail(message):
    print(message, file=sys.stderr)
    sys.exit(1)


def read_text(path):
    """Read a file, keeping its line endings (CRLF on Windows files) as they are."""
    with open(path, encoding='utf-8', newline='') as f:
        return f.read()


def write_text(path, text):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)


def line_ending(text):
    return '\r\n' if '\r\n' in text else '\n'


def read_version():
    path = os.path.join(ROOT, 'version.txt')
    if not os.path.isfile(path):
        fail('version.txt not found.')
    text = read_text(path).strip()
    m = re.fullmatch(r'(\d+)\.(\d+)\.(\d+)', text)
    if not m:
        fail(f'version.txt must look like 1.2.3, found: {text!r}')
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def changelog_path():
    return os.path.join(ROOT, 'CHANGELOG.md')


def prepare():
    major, minor, patch = read_version()
    if not UNRELEASED.search(read_text(changelog_path())):
        fail('CHANGELOG.md has no "## Unreleased" heading. Add one above this build\'s changes, then run the build again.')
    print(f'{major}.{minor}.{patch + 1}')


# What the installers carry. Folders are copied whole, minus caches and the brand kit.
PACKAGE = ['app', 'assets', 'fonts', 'pronunciations.txt', 'LICENSE', 'README.md']
PACKAGE_WINDOWS = ['Setup.bat', 'PageTone.bat', 'Convert in console.bat']
PACKAGE_UNIX = ['setup.sh', 'pagetone.sh']        # macOS and Linux


def package(version):
    if os.path.isdir(PROGRAM_DIR):
        shutil.rmtree(PROGRAM_DIR)
    os.makedirs(PROGRAM_DIR)
    ignore = shutil.ignore_patterns('__pycache__', '*.pyc', 'brand')
    for name in PACKAGE + (PACKAGE_WINDOWS if sys.platform == 'win32' else PACKAGE_UNIX):
        src = os.path.join(ROOT, name)
        if not os.path.exists(src):
            fail(f'{name} is missing.')
        dst = os.path.join(PROGRAM_DIR, name)
        if name == 'pronunciations.txt' and sys.platform != 'win32':
            # the program copies this on its first start, so unpacking an update never replaces the user's list
            dst = os.path.join(PROGRAM_DIR, 'pronunciations.template.txt')
        if os.path.isdir(src):
            shutil.copytree(src, dst, ignore=ignore)
        else:
            shutil.copy2(src, dst)
    if sys.platform != 'win32':
        for name in PACKAGE_UNIX:           # git on Windows does not keep the executable bit
            os.chmod(os.path.join(PROGRAM_DIR, name), 0o755)
    write_text(os.path.join(PROGRAM_DIR, 'version.txt'), version + '\n')
    print(f'Version {version} and the program files copied into {os.path.relpath(PROGRAM_DIR, ROOT)}.')


def finish(version):
    text = read_text(changelog_path())
    if not UNRELEASED.search(text):
        fail('CHANGELOG.md has no "## Unreleased" heading to replace.')
    nl = line_ending(text)
    heading = f'## Unreleased{nl}{nl}## {version} - {datetime.date.today().isoformat()}'
    text = UNRELEASED.sub(lambda _: heading, text, count=1)
    write_text(changelog_path(), text)
    write_text(os.path.join(ROOT, 'version.txt'), version + nl)
    print(f'Saved version {version} and the date in CHANGELOG.md and version.txt.')


DOC_CSS = '''
body { font-family: "Finlandica", "Segoe UI", Arial, sans-serif; font-size: 10.5pt; line-height: 1.45; color: #111; }
h1 { font-size: 22pt; margin: 0 0 8pt; }
h2 { font-size: 15pt; margin: 18pt 0 6pt; border-bottom: 1px solid #bbb; padding-bottom: 2pt; }
h3 { font-size: 12pt; margin: 12pt 0 4pt; }
h1, h2, h3 { break-after: avoid; }
p, li { margin: 4pt 0; }
ul, ol { margin: 4pt 0 4pt 18pt; padding: 0; }
table { border-collapse: collapse; margin: 6pt 0; width: 100%; font-size: 9.5pt; }
th, td { border: 1px solid #999; padding: 3pt 5pt; vertical-align: top; text-align: left; }
th { background: #eee; }
code { font-family: Consolas, monospace; font-size: 9.5pt; background: #f2f2f2; padding: 0 2pt; }
pre { background: #f2f2f2; padding: 6pt; white-space: pre-wrap; font-size: 9pt; }
pre code { background: none; padding: 0; }
figure { margin: 8pt 0; page-break-inside: avoid; }
figure img { width: 100%; border: 1px solid #cfcfcf; }
figcaption { font-size: 9pt; color: #555; margin-top: 3pt; }
'''


def _inline(text):
    """Markdown inline text as HTML: `code`, **bold** and [text](link). Everything else is escaped."""
    out = []
    for i, part in enumerate(text.split('`')):
        if i % 2:
            out.append('<code>' + html.escape(part, quote=False) + '</code>')
            continue
        s = html.escape(part, quote=False)
        s = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', s)
        s = re.sub(r'\[([^\]]+)\]\(([^)\s]+)\)', r'<a href="\2">\1</a>', s)
        out.append(s)
    return ''.join(out)


def image_html(alt, src):
    """A picture from the repository (a PNG path relative to the project) as a figure with its caption.
    The picture is put inside the page, so the PDF does not depend on the file being next to it.
    """
    path = os.path.join(ROOT, src)
    if not os.path.isfile(path):              # docs/MANUAL.md links pictures relative to docs/, as GitHub does
        path = os.path.join(ROOT, 'docs', src)
    if not os.path.isfile(path):
        return '<p><em>[picture missing: ' + html.escape(src, quote=False) + ']</em></p>'
    with open(path, 'rb') as f:
        data = base64.b64encode(f.read()).decode('ascii')
    cap = '<figcaption>' + html.escape(alt, quote=False) + '</figcaption>' if alt else ''
    return '<figure><img alt="' + html.escape(alt, quote=True) + '" src="data:image/png;base64,' + data + '">' + cap + '</figure>'


def md_to_html(md):
    """Markdown as HTML: headings, paragraphs, bullet and numbered lists, tables and code blocks. It covers the
    Markdown that docs/MANUAL.md and CHANGELOG.md use, and nothing more.
    """
    lines = md.replace('\r\n', '\n').split('\n')
    out, para, items, kind = [], [], [], None      # kind is 'ul' or 'ol' while a list is open

    def close_para():
        if para:
            out.append('<p>' + _inline(' '.join(para)) + '</p>')
            para.clear()

    def close_list():
        nonlocal kind
        if kind:
            out.append('<' + kind + '>' + ''.join('<li>' + _inline(x) + '</li>' for x in items) + '</' + kind + '>')
            items.clear()
            kind = None

    def cells(row):
        return [c.strip() for c in row.strip().strip('|').split('|')]

    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if stripped.startswith('```'):
            close_para()
            close_list()
            code = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith('```'):
                code.append(lines[i])
                i += 1
            out.append('<pre><code>' + html.escape('\n'.join(code), quote=False) + '</code></pre>')
            i += 1
            continue
        if stripped.startswith('|') and i + 1 < len(lines) and \
                re.fullmatch(r'\|?\s*:?-{2,}:?(\s*\|\s*:?-{2,}:?)*\s*\|?', lines[i + 1].strip()):
            close_para()
            close_list()
            rows = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                rows.append(lines[i])
                i += 1
            t = ['<table><thead><tr>' + ''.join('<th>' + _inline(c) + '</th>' for c in cells(rows[0])) +
                 '</tr></thead><tbody>']
            for row in rows[2:]:
                t.append('<tr>' + ''.join('<td>' + _inline(c) + '</td>' for c in cells(row)) + '</tr>')
            t.append('</tbody></table>')
            out.append(''.join(t))
            continue
        m = re.fullmatch(r'!\[([^\]]*)\]\(([^)\s]+)\)', stripped)
        if m:
            close_para()
            close_list()
            out.append(image_html(m.group(1), m.group(2)))
            i += 1
            continue
        if line.startswith('#'):
            close_para()
            close_list()
            m = re.match(r'(#{1,6})\s+(.*)', line)
            if m:
                level = len(m.group(1))
                out.append('<h%d>%s</h%d>' % (level, _inline(m.group(2)), level))
                i += 1
                continue
        m = re.match(r'([-*]|\d+\.)\s+(.*)', line)
        if m:
            close_para()
            new_kind = 'ol' if m.group(1)[0].isdigit() else 'ul'
            if kind != new_kind:
                close_list()
                kind = new_kind
            items.append(m.group(2))
        elif kind and stripped and line[:1] == ' ':
            items[-1] += ' ' + stripped                 # a wrapped line of the list item above
        elif not stripped:
            close_para()
            close_list()
        else:
            close_list()
            para.append(stripped)
        i += 1
    close_para()
    close_list()
    return ''.join(out)


HEADER_CSS = '''
header { display: flex; align-items: center; gap: 10pt; border-bottom: 2px solid #222; padding-bottom: 8pt; margin-bottom: 14pt; }
header img { height: 34pt; width: auto; }
header .mark { font-size: 20pt; font-weight: 600; color: #121416; letter-spacing: -0.5pt; }
header .mark .tone { color: #8b5cf6; }
header .doc { font-size: 15pt; font-weight: 600; color: #5c636e; margin-left: 6pt; }
'''


def _b64(path):
    with open(path, 'rb') as f:
        return base64.b64encode(f.read()).decode('ascii')


def logo_html():
    """The PageTone icon and wordmark ('Page' dark, 'Tone' violet), or nothing if the icon is missing."""
    path = os.path.join(ROOT, 'assets', 'icon_256.png')
    if not os.path.isfile(path):
        return ''
    return ('<img src="data:image/png;base64,' + _b64(path) + '">'
            '<span class="mark">Page<span class="tone">Tone</span></span>')


def font_css():
    """Finlandica from fonts/, embedded so the PDF looks the same on any build machine."""
    css = ''
    for weight in (400, 600):
        path = os.path.join(ROOT, 'fonts', f'Finlandica-{weight}.ttf')
        if os.path.isfile(path):
            css += ('@font-face { font-family: "Finlandica"; font-weight: %d; '
                    'src: url(data:font/ttf;base64,%s) format("truetype"); }\n' % (weight, _b64(path)))
    return css


def html_page(title, body):
    name = html.escape(title, quote=False)
    return ('<!DOCTYPE html><html><head><meta charset="utf-8"><title>' + name + '</title><style>' + font_css() + DOC_CSS +
            HEADER_CSS + '</style></head><body><header>' + logo_html() + '<span class="doc">' + name +
            '</span></header>' + body + '</body></html>')


def _sections(lines):
    """Split changelog lines into (lines before the first version, [[heading, body lines], ...])."""
    before, sections = [], []
    for x in lines:
        if x.startswith('## '):
            sections.append([x, []])
        elif sections:
            sections[-1][1].append(x)
        else:
            before.append(x)
    return before, sections


def public_changelog(text, version):
    """The changelog as it is printed: no instructions for writers, no empty Unreleased heading, and this build's
    pending changes under the version number. Returns (text, changed); changed is True when this build has changes.
    """
    _, sections = _sections(text.replace('\r\n', '\n').split('\n'))
    changed, lines = False, ['# Changelog', '']
    for heading, body in sections:
        has = any(x.lstrip().startswith('- ') for x in body)
        if heading == '## Unreleased' or heading.startswith('## %s ' % version):
            changed = changed or has
        if heading == '## Unreleased':
            if not has:
                continue
            heading = '## %s - %s' % (version, datetime.date.today().isoformat())
        lines.append(heading)
        lines.extend(body)
    out = re.sub(r'\n{3,}', '\n\n', '\n'.join(lines).rstrip() + '\n')
    return out, changed


def find_browser():
    """Microsoft Edge or Google Chrome, which can print a page to PDF without a window. None if neither is installed."""
    roots = [os.environ.get('ProgramFiles(x86)'), os.environ.get('ProgramFiles'), os.environ.get('LocalAppData')]
    for root in roots:
        if not root:
            continue
        for rel in (r'Microsoft\Edge\Application\msedge.exe', r'Google\Chrome\Application\chrome.exe'):
            path = os.path.join(root, rel)
            if os.path.isfile(path):
                return path
    return None


def print_pdf(browser, html_path, pdf_path, profile_dir):
    """Print an HTML file to PDF. Returns True when the PDF was written."""
    cmd = [browser, '--headless=new', '--disable-gpu', '--no-pdf-header-footer',
           '--user-data-dir=' + profile_dir, '--print-to-pdf=' + pdf_path, Path(html_path).as_uri()]
    try:
        subprocess.run(cmd, capture_output=True, timeout=180, check=False)
    except (OSError, subprocess.TimeoutExpired) as ex:
        print(f'The browser did not finish: {ex}', file=sys.stderr)
    return os.path.isfile(pdf_path) and os.path.getsize(pdf_path) > 0


def docs(version):
    """The manual (docs/MANUAL.md) and the changelog as PDFs in installer/, for a build that has changes. The installer
    copies them in and adds Start menu entries. A build without changes makes no PDFs. A missing browser or a failed
    print is reported and does not stop the build.
    """
    changelog, changed = public_changelog(read_text(changelog_path()), version)
    if not changed:
        print(f'No changes in {version}: no manual or changelog PDF made.')
        return
    browser = find_browser()
    if browser is None:
        print('Microsoft Edge or Google Chrome was not found: no manual or changelog PDF made.')
        return
    out_dir = os.path.join(ROOT, 'installer')
    os.makedirs(out_dir, exist_ok=True)
    # The logo already says PageTone, so the page titles are the document names only. The changelog's own
    # first line (# Changelog) is left out, because the title says the same.
    jobs = [(read_text(os.path.join(ROOT, 'docs', 'MANUAL.md')), f'PageTone-Manual-{version}.pdf', 'Manual'),
            (re.sub(r'\A# Changelog\s*\n', '', changelog, count=1), f'PageTone-Changelog-{version}.pdf', 'Changelog')]
    with tempfile.TemporaryDirectory() as tmp:
        for md, name, title in jobs:
            html_path = os.path.join(tmp, name + '.html')
            write_text(html_path, html_page(title, md_to_html(md)))
            pdf = os.path.join(out_dir, name)
            if os.path.isfile(pdf):
                os.remove(pdf)
            ok = print_pdf(browser, html_path, pdf, os.path.join(tmp, 'profile'))
            print(('Made ' if ok else 'Could not make ') + os.path.relpath(pdf, ROOT))


def main(argv):
    commands = {'prepare': (prepare, 0), 'package': (package, 1), 'finish': (finish, 1), 'docs': (docs, 1)}
    if not argv or argv[0] not in commands:
        fail(__doc__)
    func, args = commands[argv[0]]
    if len(argv) != args + 1:
        fail(__doc__)
    func(*argv[1:])


if __name__ == '__main__':
    main(sys.argv[1:])
