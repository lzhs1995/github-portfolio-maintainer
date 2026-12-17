"""In-memory rendering and client-side checks with no repository or network access."""
from base64 import b64encode
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from portfolio_report import render


class Tags(HTMLParser):
    def __init__(self, doc):
        super().__init__()
        self.items = []
        self.feed(doc)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.items.append((tag, dict(attrs)))

    def attrs(self, key):
        return [attrs for tag, attrs in self.items if tag == key]


URL = 'https://github.com/example/project/pull/7'


def dashboard(**overrides):
    row = dict(slug='example/project', kind='project', status='PR', checked='2026-01-03',
               head='a' * 40, release='v1.2.3', media=['Missing alt text'], notes=['Requires review'],
               impact=['Citation'], changes=['CITATION.cff'],
               pr=dict(url=URL, number=7, state='OPEN', head='b' * 40, ci='FAILURE', tag='v1.2.3'))
    row.update(overrides)
    return {'checked': '2026-01-04', 'errors': ['Incomplete inventory'], 'repos': {
        'node-1': {'slug': 'example/profile', 'kind': 'profile', 'status': 'OK'},
        'node-2': {'slug': 'example/directory', 'kind': 'directory', 'status': 'REVIEW'},
        'node-3': row,
    }}


class ReportTests(unittest.TestCase):
    def test_empty_snapshot(self):
        for state in [{}, {'repos': None, 'errors': None}]:
            doc = render(state)
            self.assertIn('No repository records yet', doc)
            self.assertIn('暂无仓库记录', doc)
            self.assertEqual(Tags(doc).attrs('a'), [])
        self.assertIn('Unclassified', render({'repos': {'a': {}}}))

    def test_priority_and_counts(self):
        doc = render(dashboard())
        tags = Tags(doc)
        self.assertLess(doc.index('example/project'), doc.index('example/directory'))
        self.assertLess(doc.index('example/directory'), doc.index('example/profile'))
        self.assertEqual(tags.attrs('article')[0]['data-tags'].split(), ['all', 'failed', 'pr', 'media'])
        for k, v in [('all', 3), ('failed', 1), ('pr', 1), ('profile', 2), ('hold', 1), ('media', 1)]:
            self.assertRegex(doc, f'data-filter="{k}"[^>]*>.*?<b>{v}</b>')
        self.assertEqual([a['href'] for a in tags.attrs('a')], [URL])
        for t in ('Incomplete inventory', 'Requires review', 'CITATION.cff', 'Citation',
                  'Missing alt text', 'CI FAILURE', 'v1.2.3', '2026-01-04', '2026-01-03'):
            self.assertIn(t, doc)
        self.assertNotIn('node-3', doc)
        self.assertIn('aria-live="polite"', doc)
        self.assertIn('name="viewport"', doc)
        self.assertIn('for="search"', doc)

    def test_closed_pr_no_longer_pending(self):
        doc = render(dashboard(pr=dict(url=URL, number=7, state='MERGED')))
        self.assertNotIn('pr', Tags(doc).attrs('article')[1]['data-tags'].split())
        self.assertRegex(doc, 'data-filter="pr"[^>]*>.*?<b>0</b>')

    def test_portfolio_links_are_exact(self):
        for slug, url, num in [
            ('example/project', URL + '?a=1', 7), ('example/project', URL, 8),
            ('example/project', 'http://github.com/example/project/pull/7', 7),
            ('example/project', 'https://github.com/other/project/pull/7', 7),
            ('example/project', 'javascript:alert(1)', 7),
            ('example/..', 'https://github.com/example/../pull/7', 7),
            ('example/project', URL + '/files', '7/files'),
            ('example/project', 'https://github.com/example/project/pull/0', 0),
        ]:
            with self.subTest(slug=slug, url=url, number=num):
                doc = render(dashboard(slug=slug, pr=dict(url=url, number=num)))
                self.assertEqual(Tags(doc).attrs('a'), [])
                self.assertIn('Unverified PR link', doc)

    def test_untrusted_text_stays_text(self):
        value = '</span><img src="x" onerror="alert(1)"><script>test()</script>&'
        data = dashboard(slug=value, status=value, kind=value, head=value, release=value, checked=value,
                         media=[value], notes=[value], changes=[value], impact=[value],
                         pr=dict(url=value, state=value, head=value, tag=value, ci=value))
        data.update(errors=[value], checked=value)
        doc = render(data)
        tags = Tags(doc)
        self.assertNotIn(value, doc)
        self.assertIn('&lt;img src=&quot;x&quot;', doc)
        self.assertEqual(tags.attrs('img'), [])
        self.assertEqual(tags.attrs('a'), [])
        self.assertEqual(len(tags.attrs('script')), 1)
        self.assertFalse(any('src' in attrs for _, attrs in tags.items))
        for t in ['style', 'script']:
            content = re.search(f'<{t}>(.*?)</{t}>', doc, re.S)[1]
            h = b64encode(sha256(content.encode()).digest()).decode()
            self.assertIn(f"{t}-src 'sha256-{h}'", doc)

    @unittest.skipUnless(shutil.which('node'), 'Optional in-memory JS test needs Node')
    def test_local_controls(self):
        script = re.search(r'<script>(.*?)</script>', render(dashboard()), re.S)[1]
        mock = '''
const assert = require('node:assert/strict');
function node(textContent, dataset={}) {
  return {textContent,dataset,value:'',addEventListener(k,f){this[k]=f},
          setAttribute(k,v){this[k]=v},focus(){this.focused=true}};
}
const controls = Object.fromEntries(['search','number','empty','reset','language'].map(k=>[k,node('')]));
const buttons=['all','media','failed'].map(filter=>node('',{filter}));
const rows=[node('Release 版本',{tags:'all media'}),node('Example',{tags:'all failed'})];
const document={documentElement:{lang:'zh-Hans'},getElementById:k=>controls[k],
  querySelectorAll:s=>s==='article'?rows:buttons};
'''
        checks = '''
assert.equal(controls.number.textContent,2);
buttons[1].click(); assert.equal(controls.number.textContent,1);assert.equal(rows[1].hidden,true);
controls.search.value='eXaMpLe';controls.search.input();assert.equal(controls.empty.hidden,false);
buttons[2].click();assert.equal(controls.number.textContent,1);assert.equal(rows[0].hidden,true);
controls.reset.click();assert.equal(controls.number.textContent,2);assert(controls.search.focused);
controls.language.click();assert.equal(document.documentElement.lang,'en');
controls.language.click();assert.equal(document.documentElement.lang,'zh-Hans');
'''
        subprocess.run(['node', '-'], input=mock + script + checks, check=True,
                       capture_output=True, text=True, timeout=10)


if __name__ == '__main__':
    unittest.main()
