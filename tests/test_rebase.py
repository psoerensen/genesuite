import importlib.util
from pathlib import Path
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
        for link in [module.OLD_BASE, 'https://chatgpt.com/?q=use%20gsuite']:
            self.assertEqual(self.rebase.url(link, 'gsuite/index.html', 'index.html'), link)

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


if __name__ == '__main__':
    unittest.main()
