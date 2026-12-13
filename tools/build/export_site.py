"""Export the allowlisted GeneSuite product site from reviewed public inputs.

Reuses gsuite's canonical publication audit before exporting. Python standard
library only; no Quarto, R, numerical code, Git writes, or network requests.
"""
import argparse
import copy
import hashlib
import html
import importlib.util
import json
from pathlib import Path
import posixpath
import re
import subprocess
import xml.etree.ElementTree as ET
from urllib.parse import unquote, urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[2]
OLD_BASE = 'https://psoerensen.github.io/gtools/'
NEW_BASE = 'https://psoerensen.github.io/genesuite/'
ATTR = re.compile(r'\b(href|src|data-search-index|data-site-root)=("[^"]*"|\x27[^\x27]*\x27)', re.I)
GENERATED = {'search.json', 'sitemap.xml', 'robots.txt', '.nojekyll'}


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def mapped(path):
    return path.removeprefix('gsuite/')


class Rebase:
    def __init__(self, mapping, redirects=None, ecosystem_files=None):
        self.mapping = mapping
        self.redirects = redirects or {}
        self.ecosystem_files = ecosystem_files

    def url(self, value, old_file, new_file):
        value = html.unescape(value)
        parts = urlsplit(value)
        same_site = value.startswith(OLD_BASE)
        if parts.scheme or parts.netloc:
            if not same_site:
                return value
            logical = unquote(parts.path).removeprefix('/gtools/')
            # The separate ecosystem portal remains at its existing address.
            if logical in ('', 'index.html', 'gsuite/', 'gsuite/index.html'):
                return value
        elif not parts.path:
            return value
        elif parts.path.startswith('/gtools/'):
            logical = unquote(parts.path).removeprefix('/gtools/')
        elif parts.path.startswith('/'):
            logical = unquote(parts.path).lstrip('/')
        else:
            logical = posixpath.normpath(posixpath.join(posixpath.dirname(old_file), unquote(parts.path)))
        if logical in ('', '.'):
            logical = 'index.html'
        if logical.endswith('/'):
            logical += 'index.html'
        elif logical + '/index.html' in self.mapping:
            logical += '/index.html'
        logical = self.redirects.get(logical, logical)
        if logical == 'index.html':
            target = 'index.html'
        else:
            target = self.mapping.get(logical)
        if target is None:
            # A reference to the intentionally omitted ecosystem portal/site
            # stays functional on the original, unchanged public website.
            if self.ecosystem_files is not None and logical not in self.ecosystem_files:
                raise ValueError(f'{old_file}: no product or ecosystem target for {value}')
            return urlunsplit(('https', 'psoerensen.github.io', '/gtools/' + logical, parts.query, parts.fragment))
        relative = posixpath.relpath(target, posixpath.dirname(new_file) or '.')
        if same_site:
            return urlunsplit(('https', 'psoerensen.github.io', '/genesuite/' + target, parts.query, parts.fragment))
        return urlunsplit(('', '', relative, parts.query, parts.fragment))

    def html(self, source, old_file, new_file):
        def attribute(match):
            name, quoted = match.groups()
            if name.lower() == 'data-site-root':
                value = posixpath.relpath('.', posixpath.dirname(new_file) or '.') + '/'
            else:
                value = self.url(quoted[1:-1], old_file, new_file)
            return name + '=' + quoted[0] + html.escape(value, quote=True) + quoted[0]
        source = ATTR.sub(attribute, source)
        offset = posixpath.relpath('.', posixpath.dirname(new_file) or '.') + '/'
        source = re.sub(r'(<meta\s+name="quarto:offset"\s+content=")[^"]*("[^>]*>)',
                        lambda match: match[1] + offset + match[2], source)
        source = re.sub(r'(<title>.*?) – gtools(</title>)', r'\1 – GeneSuite\2', source, flags=re.S)
        source = source.replace('<span class="navbar-title">gtools</span>', '<span class="navbar-title">GeneSuite</span>')
        if new_file == 'index.html':
            source = re.sub(r'<title>.*?</title>', '<title>GeneSuite</title>', source, count=1, flags=re.S)
        return source


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def product_article(source, layout):
    head = layout.Element(source, 'head').outer()
    head = re.sub(r'<link rel="stylesheet" href="[^\"]*?/documentation\.css">', '', head)
    article = layout.Element(source, 'main')
    main = article.outer().replace('class="content dp-main dp-hub"', 'class="content"').replace(
        'class="content dp-main"', 'class="content"')
    main = re.sub(r'<div class="dp-(?:crumbs|page-footer)">.*?</div>', '', main, flags=re.S)
    scripts = re.sub(r'<script src="[^\"]*?/documentation\.js"[^>]*></script>', '', source[article.end:])
    return head + main + scripts


def redirect_page(url):
    target = html.escape(url, quote=True)
    script = f'<script>location.replace({json.dumps(url)} + location.search + location.hash);</script>'
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<title>Moved to gsuite ecosystem documentation</title>'
            '<meta name="robots" content="noindex">'
            f'<link rel="canonical" href="{target}"><meta http-equiv="refresh" content="0; url={target}">'
            + script + '</head><body><main><h1>This page has moved</h1>'
            f'<p><a href="{target}">Continue to the gsuite ecosystem documentation</a>.</p></main></body></html>\n')


def export(source, gsuite, output):
    source, gsuite, output = source.resolve(), gsuite.resolve(), output.resolve()
    if source == output or output.is_relative_to(source) or source.is_relative_to(output):
        raise ValueError('Source and destination must be separate trees')
    if output.exists() and any(output.iterdir()):
        raise ValueError('Output must be empty; retain the preceding snapshot before exporting again')
    checkout = Path(subprocess.check_output(['git', '-C', str(source.parent), 'rev-parse', '--show-toplevel'], text=True).strip()).resolve()
    if source == checkout / 'site':
        upstream_repository = 'https://github.com/psoerensen/gtools'
    elif checkout == gsuite and source.is_relative_to(gsuite / 'build/gtools-public'):
        upstream_repository = 'https://github.com/psoerensen/gsuite'
    else:
        raise ValueError('Unrecognised snapshot provenance; use a reviewed gtools checkout or canonical gsuite candidate')
    upstream = subprocess.check_output(['git', '-C', str(checkout), 'rev-parse', 'HEAD'], text=True).strip()
    publication = load('publication', gsuite / 'tools/build/prepare_public_site.py')
    layout_module = load('document_layout', gsuite / 'tools/build/documentation_layout.py')
    check_site = load('check_product_site', ROOT / 'tools/validation/check_site.py')
    manifest = json.loads(publication.MANIFEST.read_text(encoding='utf-8'))
    packages = publication.package_repository_targets()
    original_inventory = publication.audit(source, manifest, packages)
    product_root = gsuite / 'website/product'
    product_manifest = product_root / 'publication.json'
    product = json.loads(product_manifest.read_text(encoding='utf-8'))
    configured_pages = {'gsuite/' + path: entry for path, entry in product['pages'].items()}
    public_assets = {}
    for name, checksum in product.get('assets', {}).items():
        if not name.startswith('assets/') or posixpath.normpath(name) != name or '\\' in name:
            raise ValueError(f'Invalid curated product asset: {name}')
        asset = publication.safe(product_root, name)
        data = asset.read_bytes()
        if hashlib.sha256(data).hexdigest() != checksum:
            raise ValueError(f'Curated product asset changed: {name}')
        public_assets['gsuite/' + name] = data
    if public_assets.keys() & configured_pages.keys():
        raise ValueError('Curated assets must be separate from rendered product pages')
    upstream_pages = set(product['upstream_pages'])
    upstream_assets = set(product['upstream_assets'])
    upstream_assets.update(path for path in original_inventory if any(
        path.startswith(prefix) for prefix in product['renderer_assets']))
    if not (upstream_pages | upstream_assets) <= original_inventory.keys():
        raise ValueError('Product allowlist requires missing upstream files')
    redirects = set(product['redirects'])
    redirects.update(path for path in original_inventory if path.startswith(product['redirect_directory'])
                     and path.endswith('.html'))
    if not redirects <= original_inventory.keys():
        raise ValueError('Product redirect has no approved ecosystem target')
    pages = upstream_pages | configured_pages.keys()
    mapping = {path: mapped(path) for path in pages | upstream_assets | public_assets.keys() | GENERATED}
    if len(set(mapping.values())) != len(mapping):
        raise ValueError('Rebased source paths collide')
    if {mapped(path) for path in redirects} & set(mapping.values()):
        raise ValueError('A legacy redirect collides with a product file')
    rebase = Rebase(mapping, manifest.get('legacy_pages'), original_inventory.keys())
    layout = layout_module.DocumentationLayout(dict(
        product['navigation'], hubs={mapped(path): (entry['title'], entry['section'])
                                    for path, entry in configured_pages.items()}))
    output.mkdir(parents=True, exist_ok=True)
    new_search = []
    for old, new in sorted(mapping.items()):
        if old in GENERATED:
            continue
        target = output / new
        target.parent.mkdir(parents=True, exist_ok=True)
        if old in configured_pages:
            entry = configured_pages[old]
            fragment = (product_root / entry['source']).read_text(encoding='utf-8')
            title = entry['title']
            head = ('<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
                    f'<title>{html.escape(title)}</title>')
            if old == 'gsuite/index.html':
                head += '<link rel="stylesheet" href="website/homepage.css">'
            for stylesheet in entry.get('stylesheets', []):
                if 'gsuite/' + stylesheet not in public_assets or not stylesheet.endswith('.css'):
                    raise ValueError(f'Product page stylesheet is not allowlisted: {stylesheet}')
                head += f'<link rel="stylesheet" href="/gsuite/{html.escape(stylesheet, quote=True)}">'
            head += '</head>'
            if old == 'gsuite/index.html':
                page = ('<!doctype html><html lang="en">' + head + f'<body>{fragment}</body></html>')
            else:
                page = layout.render(head + f'<main class="content">{fragment}</main>', old)
            data = rebase.html(page, old, new).encode('utf-8')
            new_search.append(dict(objectID=new, href=new, title=title, section='',
                                   text=' '.join(layout_module.text(fragment).split())))
        elif old in public_assets:
            data = public_assets[old]
        elif old in upstream_pages:
            page = product_article((source / old).read_text(encoding='utf-8'), layout_module)
            data = rebase.html(layout.render(page, old), old, new).encode('utf-8')
        elif old == 'gsuite/website/documentation.js':
            code = (source / old).read_text(encoding='utf-8')
            restriction = "!row.href.startsWith('gsuite/') || "
            if code.count(restriction) != 1:
                raise ValueError('Review the changed documentation search adapter')
            data = code.replace(restriction, '').encode('utf-8')
        else:
            data = (source / old).read_bytes()
        target.write_bytes(data)
    for old in sorted(redirects):
        target = output / mapped(old)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(redirect_page(OLD_BASE + old), encoding='utf-8', newline='\n')
    index = new_search
    for original in json.loads((source / 'search.json').read_text(encoding='utf-8')):
        old = urlsplit(original['href']).path
        if old not in upstream_pages:
            continue
        row = copy.deepcopy(original)
        row['href'] = rebase.url(row['href'], 'search.json', 'search.json')
        if row.get('objectID'):
            row['objectID'] = rebase.url(row['objectID'], 'search.json', 'search.json')
        index.append(row)
    (output / 'search.json').write_text(json.dumps(index, indent=2) + '\n', encoding='utf-8', newline='\n')
    namespace = 'http://www.sitemaps.org/schemas/sitemap/0.9'
    ET.register_namespace('', namespace)
    sitemap = ET.Element('{' + namespace + '}urlset')
    for old in sorted(pages):
        element = ET.SubElement(sitemap, '{' + namespace + '}url')
        ET.SubElement(element, '{' + namespace + '}loc').text = NEW_BASE + mapping[old]
    ET.indent(sitemap)
    (output / 'sitemap.xml').write_bytes(ET.tostring(sitemap, encoding='utf-8', xml_declaration=True))
    (output / 'robots.txt').write_text('User-agent: *\nAllow: /\nSitemap: ' + NEW_BASE + 'sitemap.xml\n', encoding='utf-8')
    (output / '.nojekyll').touch()
    product_destinations = set(mapping.values()) | {mapped(path) for path in redirects}
    new_inventory = {name: digest(output / name) for name in sorted(product_destinations)}
    inventory = {'schema': 'genesuite.public_snapshot.v2', 'upstream_repository': upstream_repository,
                 'upstream_commit': upstream, 'homepage': NEW_BASE,
                 'source_publication_manifest_sha256': digest(publication.MANIFEST),
                 'product_publication_manifest_sha256': digest(product_manifest),
                 'upstream_snapshot_sha256': hashlib.sha256(json.dumps(original_inventory, sort_keys=True).encode()).hexdigest(),
                 'product_pages': sorted(mapping[path] for path in pages),
                 'report_pages': sorted(mapped(path) for path in public_assets if path.endswith('.html')),
                 'redirects': {mapped(path): OLD_BASE + path for path in sorted(redirects)},
                 'files': new_inventory}
    (output.parent / 'site-inventory.json').write_text(json.dumps(inventory, indent=2) + '\n', encoding='utf-8', newline='\n')
    check_site.check(output)
    print(f'Prepared GeneSuite website: {len(new_inventory)} files; producer base commit {upstream}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path, help='Reviewed gtools/site directory; never a private _site tree')
    parser.add_argument('--gsuite', required=True, type=Path, help='Authoritative gsuite checkout for the canonical publication audit')
    parser.add_argument('--output', type=Path, default=ROOT / 'site', help='New, empty destination')
    args = parser.parse_args()
    export(args.source, args.gsuite, args.output)


if __name__ == '__main__':
    main()
