"""Synthetic, offline release-update tests using the bundled ruby-cff adapter."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import portfolio_patch as module
from portfolio_patch import prepare

SLUG = 'sample-org/score-demo'
TAG = 'v1.3.0'
DAY = '2026-01-10'
CFF = '''cff-version: 1.2.0
message: Please cite this software.
type: software
title: Test Scores
authors:
  - family-names: Test
    given-names: Ada
repository-code: https://github.com/sample-org/score-demo
url: https://github.com/sample-org/score-demo
version: "1.2.3"  # stable
date-released: '2025-12-10'
'''
BADGE = ('[![Release v1.2.3](https://img.shields.io/badge/release-v1.2.3-255979)]'
         '(https://github.com/sample-org/score-demo/releases/tag/v1.2.3)')
HISTORY = ('| [1.2.3](https://github.com/sample-org/score-demo/releases/tag/v1.2.3) '
           '| 2025-12-10 | Previous release. |')


class PatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with module.TemporaryDirectory() as folder:
            path = Path(folder) / 'CITATION.cff'
            path.write_text(CFF, encoding='utf-8')
            cls.original = module.cite.ruby_cite(path)

    def sample(self, title='Citation'):
        return '\n'.join([
            '# Test Scores', BADGE, '', f'[{title}](#{title.lower()})', '',
            '## History', '', HISTORY, '', '## ' + title, '',
            '[CITATION.cff](CITATION.cff)', '', module.cite.FENCE + 'text',
            self.original['apa'], module.cite.FENCE, '', module.cite.FENCE + 'bibtex',
            self.original['bibtex'], module.cite.FENCE, '',
        ])

    def files(self):
        return {'CITATION.cff': CFF, 'README.md': self.sample()}

    def test_all_languages_year_and_idempotence(self):
        data = self.files() | {'README.zh-CN.md': self.sample('引用'),
                               'README.zh-TW.md': self.sample('引用').replace('\n', '\r\n'),
                               'README.zh-Hant.md': '[繁體中文](README.zh-TW.md)\n'}
        before = data.copy()
        updated = prepare(data, SLUG, TAG, DAY)
        self.assertEqual(data, before)
        self.assertEqual(set(updated), set(data) - {'README.zh-Hant.md'})
        self.assertEqual(updated['CITATION.cff'], CFF.replace('1.2.3', '1.3.0').replace('2025-12-10', DAY))
        for name in updated.keys() - {'CITATION.cff'}:
            doc = updated[name]
            self.assertIn(BADGE.replace('v1.2.3', TAG), doc)
            self.assertIn(HISTORY, doc)
            self.assertIn('(2026)', doc)
            self.assertIn('Version 1.3.0', doc)
            self.assertIn('month = jan,', doc)
            self.assertIn('year = {2026}', doc)
            self.assertIn('author = {Test, Ada}', doc)
        self.assertNotIn('\n', updated['README.zh-TW.md'].replace('\r\n', ''))
        self.assertEqual({}, prepare(data | updated, SLUG, TAG, DAY))

    def test_date_only_returns_only_changed_cff(self):
        data = self.files()
        self.assertEqual(prepare(data, SLUG, 'v1.2.3', '2025-12-11'),
                         {'CITATION.cff': CFF.replace('2025-12-10', '2025-12-11')})

    def test_no_badge_or_historical_examples_added(self):
        data = self.files()
        example = module.cite.FENCE + 'markdown\n' + BADGE + '\n' + module.cite.FENCE
        data['README.md'] = self.sample().replace(BADGE, example)
        new = prepare(data, SLUG, '1.3.0', DAY)['README.md']
        self.assertIn(example, new)
        self.assertIn(HISTORY, new)
        self.assertNotIn('/releases/tag/1.3.0', new)

    def test_invalid_release_or_path(self):
        for tag, day in [('v1.2.2', DAY), ('v1.3.0-beta.1', DAY), ('../v1.3.0', DAY),
                         ('v1.3.0', '2026-02-29'), ('v1.3.0', '2025-01-03')]:
            with self.subTest(tag=tag, date=day), self.assertRaises(ValueError):
                prepare(self.files(), SLUG, tag, day)
        for key in ('README/../../test.md', '../README.md', '/README.md', 'scripts/main.py'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                prepare(self.files() | {key: 'irrelevant'}, SLUG, TAG, DAY)

    def test_missing_or_ambiguous_fields(self):
        for text in [CFF + 'version: 1.2.3\n', CFF.replace('date-released:', 'other:'),
                     CFF.replace('sample-org/', 'different/'), CFF + 'preferred-citation: {}\n']:
            with self.subTest(cff=text), self.assertRaises(ValueError):
                prepare(self.files() | {'CITATION.cff': text}, SLUG, TAG, DAY)

    def test_badges_and_manual_edits_are_never_guessed(self):
        for wrong in (BADGE.replace('1.2.3', '1.0.0', 1), BADGE.replace(SLUG, 'another/repo'),
                      BADGE + '\n' + BADGE):
            with self.subTest(badge=wrong), self.assertRaises(ValueError):
                prepare(self.files() | {'README.md': self.sample().replace(BADGE, wrong)}, SLUG, TAG, DAY)
        with self.assertRaises(ValueError):
            prepare(self.files() | {'README.zh-CN.md': self.sample('引用').replace('Ada', 'Adele')}, SLUG, TAG, DAY)
        with self.assertRaises(ValueError):
            prepare(self.files() | {'README.zh-TW.md': '[missing](README.zh-CN.md)'}, SLUG, TAG, DAY)

    def test_broken_renderer(self):
        with patch.object(module.cite, 'ruby_cite', side_effect=module.cite.ToolFailure('unavailable')):
            with self.assertRaisesRegex(ValueError, 'unavailable'):
                prepare(self.files(), SLUG, TAG, DAY)

    def test_changed_content_is_revalidated(self):
        with patch.object(module, '_blocks', side_effect=lambda doc, *_: doc):
            with self.assertRaisesRegex(ValueError, 'differs from ruby-cff'):
                prepare(self.files(), SLUG, TAG, DAY)


if __name__ == '__main__':
    unittest.main()
