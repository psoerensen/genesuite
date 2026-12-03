"""Validate the exact reviewed static snapshot and local links (stdlib only)."""
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import posixpath
import re
import sys
from urllib.parse import unquote, urlsplit

PRIVATE = re.compile(r'(?i)(?:[A-Z]:[/\\]+Users[/\\]|/home/[^/\s]+/|-----BEGIN (?:RSA |OPENSSH )?PRIVATE KEY|gh[pousr]_[A-Za-z0-9]{30,})')


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__(convert_charrefs=True)
        self.ids, self.links = set(), []
        self.feed(path.read_text(encoding='utf-8'))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get('id'):
            self.ids.add(attrs['id'])
        for key in ['href', 'src', 'data-search-index']:
            if attrs.get(key):
                self.links.append(attrs[key])


def check(site):
    site = Path(site).resolve()
    inventory = json.loads((site.parent / 'site-inventory.json').read_text(encoding='utf-8'))
    actual = {}
    pages = {}
    for file in site.rglob('*'):
        if file.is_symlink():
            raise ValueError(f'Unexpected symlink: {file.name}')
        if not file.is_file():
            continue
        name = file.relative_to(site).as_posix()
        actual[name] = hashlib.sha256(file.read_bytes()).hexdigest()
        if file.suffix in {'.html', '.css', '.js', '.json', '.txt', '.xml', '.svg', '.R', '.csv', '.yml'}:
            if PRIVATE.search(file.read_text(encoding='utf-8')):
                raise ValueError(f'Private path or credential marker: {name}')
        if file.suffix == '.html':
            pages[name] = Page(file)
    if actual != inventory['files']:
        raise ValueError('Snapshot differs from the reviewed export; regenerate and review site-inventory.json')
    count = 0
    errors = []
    for name, page in pages.items():
        for link in page.links:
            url = urlsplit(link)
            if url.scheme or url.netloc:
                continue
            path = unquote(url.path)
            if path.startswith('/genesuite/'):
                path = path.removeprefix('/genesuite/')
            elif path.startswith('/'):
                path = path.lstrip('/')
            else:
                path = posixpath.join(posixpath.dirname(name), path) if path else name
            path = posixpath.normpath(path)
            if path in ('', '.'):
                path = 'index.html'
            if path not in actual and path.rstrip('/') + '/index.html' in actual:
                path = path.rstrip('/') + '/index.html'
            count += 1
            if path not in actual:
                errors.append(f'{name}: missing target {link}')
            elif url.fragment and path in pages and unquote(url.fragment) not in pages[path].ids:
                errors.append(f'{name}: missing anchor {link}')
    if errors:
        raise ValueError('\n'.join(sorted(set(errors))))
    print(f'Validated {len(actual)} reviewed files and {count} internal references in {len(pages)} HTML pages.')


if __name__ == '__main__':
    check(Path(sys.argv[1] if len(sys.argv) > 1 else 'site'))
