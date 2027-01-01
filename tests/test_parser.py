import importlib.util
import pathlib
import sys
import unittest

path = pathlib.Path(__file__).parents[1] / 'custom_components/kozmufigyelo/parser.py'
spec = importlib.util.spec_from_file_location('notice_parser', path)
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)

# Based on the visible DPMV listing structure, with synthetic notice content.
BOX = '''<div class="col-sm-6"><div class="box"><div class="name-date"><a href="https://dpmv.hu/hirek/test" class="title" title="Tájékoztatás">Tájékoztatás - Szigethalom vízhiány</a><small>2026-12-09 11:00</small></div><p>Tájékoztatjuk az érintetteket...</p><a href="https://dpmv.hu/hirek/test">Tovább olvasom</a></div></div>'''

class ParserTests(unittest.TestCase):
    def test_extract_and_match(self):
        n = module.parse_listing(BOX)[0]
        self.assertEqual(n.title, 'Tájékoztatás - Szigethalom vízhiány')
        self.assertEqual(n.published, '2026-12-09 11:00')
        self.assertEqual(n.excerpt, 'Tájékoztatjuk az érintetteket...')
        self.assertTrue(module.matches(n, 'SZIGETHALOM'))
        self.assertFalse(module.matches(n, 'Halom'))
    def test_accents_and_word_boundaries(self):
        n = module.Notice('Tájékoztatás – Pécel', 'https://dpmv.hu/hirek/test', '2026-12-09 11:00', '')
        self.assertTrue(module.matches(n, 'Pecel'))
        self.assertFalse(module.matches(n, 'Péc'))
    def test_reject_changed_structure(self):
        with self.assertRaises(ValueError): module.parse_listing('<html>maintenance</html>')
    def test_reject_external_links(self):
        with self.assertRaises(ValueError): module.parse_listing(BOX.replace('https://dpmv.hu/hirek/test','https://example.com/hirek/test'))
    def test_bad_date_does_not_create_success(self):
        with self.assertRaises(ValueError): module.parse_listing(BOX.replace('2026-12-09 11:00','tomorrow'))
    def test_dedicated_title_ignores_sidebar(self):
        self.assertEqual(len(module.parse_listing('<li><a href="/hirek/test">Szigethalom</a></li>' + BOX)), 1)
    def test_notice_not_household_status(self):
        n = module.parse_listing(BOX)[0]
        self.assertFalse(hasattr(n, 'is_outage'))

if __name__ == '__main__': unittest.main()
