import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import audit_repo_readme as audit
import templates


class ExampleTests(unittest.TestCase):
    def test_local_comparison(self):
        for links, valid in [('[a](mean.py) [b](check.py)', True),
                             ('[a](mean.py) [b](./mean.py)', False),
                             ('[a](mean.py) [b](missing.py)', False),
                             ('[a](mean.py) [b](../check.py)', False)]:
            findings, pending = [], []
            audit.related('**Local comparison**\n2026-12-18\n'+links,
                          findings, pending, [], None, {}, ROOT/'assets/example')
            self.assertEqual(not (findings or pending), valid)

    def test_explicit_profile(self):
        self.assertEqual(templates.choose(ROOT, 'profile')['modules'], ['profile'])

    def test_links_and_redirects(self):
        self.assertTrue(audit.is_redirect('README.fr.md', '[English](README.md)', ['README.md']))
        self.assertFalse(audit.is_redirect('README.md', '[FR](README.fr.md)', ['README.fr.md']))
