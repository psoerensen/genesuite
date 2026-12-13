import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('export_site', Path(__file__).resolve().parents[1] / 'tools/build/export_site.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class Rebase(unittest.TestCase):
    def setUp(self):
        self.rebase = module.Rebase({'gsuite/index.html':'index.html', 'gsuite/docs/model.html':'docs/model.html',
                                    'site_libs/style.css':'site_libs/style.css', 'search.json':'search.json',
                                    'help.html':'help.html'}, {'docs/model.html':'gsuite/docs/model.html'})

    def test_nested_runtime_resource(self):
        self.assertEqual(self.rebase.url('../../site_libs/style.css', 'gsuite/docs/model.html', 'docs/model.html'), '../site_libs/style.css')

    def test_home_and_help(self):
        self.assertEqual(self.rebase.url('../gsuite/index.html', 'gsuite/index.html', 'index.html'), 'index.html')
        self.assertEqual(self.rebase.url('../help.html#requests', 'gsuite/index.html', 'index.html'), 'help.html#requests')

    def test_absolute_genesuite_address(self):
        self.assertEqual(self.rebase.url(module.OLD_BASE+'gsuite/docs/model.html?q=1#model', 'gsuite/index.html', 'index.html'),
                         module.NEW_BASE+'docs/model.html?q=1#model')

    def test_original_ecosystem_link_and_external_assistant_stay_unchanged(self):
        for link in [module.OLD_BASE, module.OLD_BASE+'gsuite/', 'https://chatgpt.com/?q=use%20gsuite']:
            self.assertEqual(self.rebase.url(link, 'gsuite/index.html', 'index.html'), link)

    def test_removed_package_catalogue_stays_on_ecosystem_site(self):
        target = module.OLD_BASE+'gsuite/r-packages.html#release-status'
        rendered = self.rebase.html('<a href="r-packages.html#release-status">Package access</a>',
                                    'gsuite/index.html', 'index.html')
        self.assertIn(f'href="{target}"', rendered)

    def test_missing_product_link_cannot_be_forwarded_to_an_unknown_page(self):
        rebase = module.Rebase({}, ecosystem_files={'gsuite/r-packages.html'})
        with self.assertRaisesRegex(ValueError, 'no product or ecosystem target'):
            rebase.url('missing.html', 'gsuite/index.html', 'index.html')

    def test_legacy_link_and_fragment(self):
        self.assertEqual(self.rebase.url('../docs/model.html#model', 'gsuite/index.html', 'index.html'), 'docs/model.html#model')
        self.assertEqual(self.rebase.url('#model', 'gsuite/docs/model.html', 'docs/model.html'), '#model')

    def test_search_root_and_html_entities(self):
        source = '<input data-site-root="../../" data-search-index="../../search.json"><a href="../help.html?a=1&amp;b=2">Help</a>'
        result = self.rebase.html(source, 'gsuite/docs/model.html', 'docs/model.html')
        self.assertIn('data-site-root="../"', result)
        self.assertIn('data-search-index="../search.json"', result)
        self.assertIn('a=1&amp;b=2', result)

    def test_quarto_runtime_offset_uses_new_root(self):
        result = self.rebase.html('<meta name="quarto:offset" content="../../">', 'gsuite/docs/model.html', 'docs/model.html')
        self.assertIn('content="../"', result)


class ProductSnapshot(unittest.TestCase):
    def test_catalogue_redirect_stays_out_of_product_search(self):
        checker = module.load('site_check', module.ROOT / 'tools/validation/check_site.py')
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            site = root / 'site'
            site.mkdir()
            (site / 'index.html').write_text('<html><body>GeneSuite</body></html>', encoding='utf-8')
            target = module.OLD_BASE+'gsuite/r-packages.html'
            redirect = module.redirect_page(target)
            self.assertIn('location.search + location.hash', redirect)
            (site / 'r-packages.html').write_text(redirect, encoding='utf-8')
            search = site / 'search.json'
            inventory = dict(schema='genesuite.public_snapshot.v2', product_pages=['index.html'],
                             redirects={'r-packages.html': target})
            for path in ('index.html', 'r-packages.html'):
                search.write_text(json.dumps([{'href': path}]), encoding='utf-8')
                inventory['files'] = {file.name: module.digest(file) for file in site.iterdir()}
                (root / 'site-inventory.json').write_text(json.dumps(inventory), encoding='utf-8')
                if path == 'index.html':
                    checker.check(site)
                else:
                    with self.assertRaisesRegex(ValueError, 'search includes an excluded page'):
                        checker.check(site)


if __name__ == '__main__':
    unittest.main()
