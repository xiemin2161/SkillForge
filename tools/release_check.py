"""Read-only public content checks, in addition to human review."""
import json
import re
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
VERSION = r'(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)'
PRIVATE = re.compile(r'/(?:Users|home)/[^/\s]+/|[A-Za-z]:\\Users\\|gh[pousr]_[\w]{20,}|sk-[\w-]{24,}|BEGIN [A-Z ]*PRIVATE KEY')


def check(root):
    root = root.resolve()
    manifest = json.loads((root / 'manifest-v2.json').read_text())['skills']
    home = (root / 'README.md').read_text()
    for family in ('skills', 'automations', 'prompts'):
        for entry in sorted((root / family).iterdir()):
            if not entry.is_dir():
                continue
            if family=='skills' and entry.name not in manifest:
                if entry.is_symlink() or any(p.is_symlink() for p in entry.rglob('*')):
                    raise ValueError(f'{entry.name}: unexpected legacy link')
                if not (entry/'README.md').is_file() or not (entry/'SKILL.md').is_file():
                    raise ValueError(f'{entry.name}: unexpected legacy skill')
                continue
            if entry.is_symlink() or any(p.is_symlink() for p in entry.rglob('*')):
                raise ValueError(f'{entry.name}: unexpected link')
            readme = (entry / 'README.md').read_text()
            match = re.search(r' (' + VERSION + r')$', readme.splitlines()[0])
            if not match:
                raise ValueError(f'{entry.name}: README version')
            source = re.search(r'(?ms)^## 开发与参考来源[ \t]*\n(.*?)(?=^## |\Z)', readme)
            if not source or not source[1].strip():
                raise ValueError(f'{entry.name}: missing development and reference sources')
            version = match[1]
            if family == 'skills':
                expected = manifest[entry.name]['version']
            else:
                expected = (entry / 'PROMPT.md').read_text().splitlines()[0].split()[-1]
            if expected != version:
                raise ValueError(f'{entry.name}: version mismatch')
            indexes = [(home, entry.relative_to(root))]
            if family != 'skills':
                indexes.append(((entry.parent / 'README.md').read_text(), entry.name))
            for index, path in indexes:
                if not any(f'({path}/README.md)' in line and f'| {version} |' in line
                           for line in index.splitlines()):
                    raise ValueError(f'{entry.name}: index or version')
            if not re.search(r'!\[[^\]]*\]\(tutorial\.svg\)', readme) or not re.search('[一-龥]', readme):
                raise ValueError(f'{entry.name}: missing tutorial or Chinese text')
            svg = ElementTree.parse(entry / 'tutorial.svg').getroot()
            if not svg.tag.endswith('svg') or '模拟' not in ''.join(svg.itertext()):
                raise ValueError(f'{entry.name}: expected labeled simulation')
    for file in [root/'README.md', root/'AGENTS.md', *[f for name in ('skills','automations','prompts','tools','tests')
                                                      for f in (root/name).rglob('*')]]:
        if file.suffix not in {'.md','.json','.svg','.py'} or not file.is_file():
            continue
        text = file.read_text(encoding='utf-8')
        if PRIVATE.search(text):
            raise ValueError(f'{file.relative_to(root)}: possible private data')
        if file.suffix == '.md':
            for link in re.findall(r'\]\(([^)]+)\)', text):
                if link.startswith(('https://','http://','#')):
                    continue
                path = (file.parent / link.split('#')[0]).resolve()
                if not path.is_relative_to(root) or not path.exists():
                    raise ValueError(f'{file.name}: broken or external path {link}')


if __name__ == '__main__':
    subprocess.run([sys.executable, '-B', str(ROOT/'tools/build_manifest.py'), '--check'], check=True)
    check(ROOT)
    print('三类内容校验通过，发布权、文案质量与隐私仍须人工核实')
