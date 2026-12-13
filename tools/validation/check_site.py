"""Validate the exact reviewed static snapshot and local links (stdlib only)."""
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import posixpath
import re
import sys
from urllib.parse import unquote, urlsplit

PRIVATE = re.compile(r'(?i)(?:[A-Z]:[/\\]+Users[/\\]|/home/[^/\s]+/|qualification-m\d+-|private-git-history|-----BEGIN (?:RSA |OPENSSH )?PRIVATE KEY|gh[pousr]_[A-Za-z0-9]{30,})')
PACKAGE_OR_BINARY = re.compile(r'(?i)(?:^|/)(?:r-repository|src/contrib)(?:/|$)|\.(?:zip|tar|tar\.gz|tgz|tar\.xz|exe|dll|dylib|bin|so(?:\.\d+)*)$')
SOURCE_DOWNLOAD = re.compile(r'''quarto-(?:code-tools-source|embed-source-code)|id=["']quarto-embedded-source-code-modal|download[^>]*\.qmd''')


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
    product = inventory['schema'] == 'genesuite.public_snapshot.v2'
    actual = {}
    pages = {}
    for file in site.rglob('*'):
        if file.is_symlink():
            raise ValueError(f'Unexpected symlink: {file.name}')
        if not file.is_file():
            continue
        name = file.relative_to(site).as_posix()
        if product and PACKAGE_OR_BINARY.search(name):
            raise ValueError(f'Package distribution or native binary in product site: {name}')
        actual[name] = hashlib.sha256(file.read_bytes()).hexdigest()
        if file.suffix in {'.html', '.css', '.js', '.json', '.txt', '.xml', '.svg', '.R', '.csv', '.yml', '.yaml'}:
            contents = file.read_text(encoding='utf-8')
            if PRIVATE.search(contents):
                raise ValueError(f'Private path or credential marker: {name}')
            if product and file.suffix == '.html' and SOURCE_DOWNLOAD.search(contents):
                raise ValueError(f'Embedded source download in product page: {name}')
        if file.suffix == '.html':
            pages[name] = Page(file)
    if actual != inventory['files']:
        raise ValueError('Snapshot differs from the reviewed export; regenerate and review site-inventory.json')
    if product:
        redirects = inventory['redirects']
        product_pages = set(inventory['product_pages'])
        report_pages = set(inventory.get('report_pages', []))
        if (set(pages) != product_pages | report_pages | redirects.keys()
                or product_pages & report_pages or (product_pages | report_pages) & redirects.keys()):
            raise ValueError('Product pages, report pages and redirects differ from the site')
        for name, target in redirects.items():
            if not target.startswith('https://psoerensen.github.io/gtools/') or pages[name].links != [target, target]:
                raise ValueError(f'Unexpected ecosystem redirect: {name}')
        for row in json.loads((site / 'search.json').read_text(encoding='utf-8')):
            if urlsplit(row['href']).path not in product_pages:
                raise ValueError(f'Product search includes an excluded page: {row["href"]}')
    count = 0
    errors = []
    for name, page in pages.items():
        for link in page.links:
            url = urlsplit(link)
            if url.scheme or url.netloc:
                if url.netloc != 'psoerensen.github.io' or not url.path.startswith('/genesuite/'):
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
