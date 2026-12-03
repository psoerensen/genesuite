"""Export the reviewed gtools GeneSuite subsite at /genesuite/ without editing it.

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


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def mapped(path):
    return path.removeprefix('gsuite/')


class Rebase:
    def __init__(self, mapping, redirects=None):
        self.mapping = mapping
        self.redirects = redirects or {}

    def url(self, value, old_file, new_file):
        value = html.unescape(value)
        parts = urlsplit(value)
        same_site = value.startswith(OLD_BASE)
        if parts.scheme or parts.netloc:
            if not same_site:
                return value
            logical = unquote(parts.path).removeprefix('/gtools/')
            # The separate ecosystem portal remains at its existing address.
            if logical in ('', 'index.html'):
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
        # Printed installation examples and canonical metadata use the new
        # address; imported assistant instruction bundles remain unmodified.
        source = source.replace(OLD_BASE + 'gsuite/', NEW_BASE)
        source = re.sub(r'(<title>.*?) – gtools(</title>)', r'\1 – GeneSuite\2', source, flags=re.S)
        source = source.replace('<span class="navbar-title">gtools</span>', '<span class="navbar-title">GeneSuite</span>')
        if new_file == 'index.html':
            source = re.sub(r'<title>.*?</title>', '<title>GeneSuite</title>', source, count=1, flags=re.S)
        return source


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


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
    manifest = json.loads(publication.MANIFEST.read_text(encoding='utf-8'))
    packages = publication.package_repository_targets()
    original_inventory = publication.audit(source, manifest, packages)
    mapping = {}
    for path in original_inventory:
        if path.startswith('gsuite/') or path.startswith('site_libs/'):
            mapping[path] = mapped(path)
    for entry in manifest['documents']:
        target = Path(entry['target']).with_suffix('.html').as_posix()
        if target != 'index.html':
            mapping[target] = mapped(target)
    for entry in manifest['assets'] + manifest.get('text_bundles', []):
        mapping[entry['target']] = mapped(entry['target'])
    mapping[manifest['provenance']['target']] = mapped(manifest['provenance']['target'])
    for name in ['search.json', 'sitemap.xml', 'robots.txt', '.nojekyll']:
        mapping[name] = name
    if len(set(mapping.values())) != len(mapping):
        raise ValueError('Rebased source paths collide')
    rebase = Rebase(mapping, manifest.get('legacy_pages'))
    output.mkdir(parents=True, exist_ok=True)
    for old, new in sorted(mapping.items()):
        if old in {'search.json', 'sitemap.xml', 'robots.txt', '.nojekyll'}:
            continue
        target = output / new
        target.parent.mkdir(parents=True, exist_ok=True)
        data = (source / old).read_bytes()
        if target.suffix == '.html':
            data = rebase.html(data.decode('utf-8'), old, new).encode('utf-8')
        elif old == 'gsuite/website/documentation.js':
            code = data.decode('utf-8')
            restriction = "!row.href.startsWith('gsuite/') || "
            if code.count(restriction) != 1:
                raise ValueError('Review the changed documentation search adapter')
            data = code.replace(restriction, '').encode('utf-8')
        elif old == 'gsuite/website/documentation-navigation.json':
            data = data.replace(b'"/gsuite/', b'"/genesuite/')
        target.write_bytes(data)
    index = []
    for original in json.loads((source / 'search.json').read_text(encoding='utf-8')):
        old = urlsplit(original['href']).path
        if old not in mapping:
            continue
        row = copy.deepcopy(original)
        row['href'] = rebase.url(row['href'], 'search.json', 'search.json')
        if row.get('objectID'):
            row['objectID'] = rebase.url(row['objectID'], 'search.json', 'search.json')
        row['text'] = row.get('text', '').replace(OLD_BASE + 'gsuite/', NEW_BASE)
        index.append(row)
    (output / 'search.json').write_text(json.dumps(index, indent=2) + '\n', encoding='utf-8', newline='\n')
    namespace = 'http://www.sitemaps.org/schemas/sitemap/0.9'
    ET.register_namespace('', namespace)
    sitemap = ET.Element('{' + namespace + '}urlset')
    for entry in manifest['documents']:
        old = Path(entry['target']).with_suffix('.html').as_posix()
        if old not in mapping:
            continue
        element = ET.SubElement(sitemap, '{' + namespace + '}url')
        ET.SubElement(element, '{' + namespace + '}loc').text = NEW_BASE + mapping[old]
    ET.indent(sitemap)
    (output / 'sitemap.xml').write_bytes(ET.tostring(sitemap, encoding='utf-8', xml_declaration=True))
    (output / 'robots.txt').write_text('User-agent: *\nAllow: /\nSitemap: ' + NEW_BASE + 'sitemap.xml\n', encoding='utf-8')
    (output / '.nojekyll').touch()
    transformed = copy.deepcopy(manifest)
    transformed['documents'] = [dict(entry, target=mapped(entry['target'])) for entry in manifest['documents'] if entry['target'] != 'index.qmd']
    transformed['legacy_pages'] = {}
    for kind in ['assets', 'text_bundles']:
        for entry in transformed.get(kind, []):
            entry['target'] = mapped(entry['target'])
            entry['sha256'] = publication.asset_digest(output / entry['target'])
    transformed['provenance']['target'] = mapped(manifest['provenance']['target'])
    # The canonical audit includes archive checks and privacy boundaries. The
    # rebase permits only files from the independently audited input inventory.
    new_inventory = publication.audit(output, transformed, {mapped(name) for name in packages})
    inventory = {'schema': 'genesuite.public_snapshot.v1', 'upstream_repository': upstream_repository,
                 'upstream_commit': upstream, 'homepage': NEW_BASE,
                 'source_publication_manifest_sha256': digest(publication.MANIFEST),
                 'upstream_snapshot_sha256': hashlib.sha256(json.dumps(original_inventory, sort_keys=True).encode()).hexdigest(),
                 'files': new_inventory}
    (output.parent / 'site-inventory.json').write_text(json.dumps(inventory, indent=2) + '\n', encoding='utf-8', newline='\n')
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
