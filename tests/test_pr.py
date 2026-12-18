"""Offline tests with all GitHub traffic intercepted at the gh subprocess boundary."""
import base64
from hashlib import sha1
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import portfolio_pr as mod

SLUG = 'sample-org/test-project'
BASE, NEW = 'a' * 40, 'd' * 40
REPO = 'R_example'
TAG, FUTURE = 'v2.1.0', 'v2.2.0'
URL = 'https://github.com/' + SLUG
CHANGES = {'CITATION.cff': 'version: 2.1.0\n', 'README.md': '# Scores\n', 'README.zh-TW.md': '# 分數\n'}
NEXT = CHANGES | {'CITATION.cff': 'version: 2.2.0\n'}


def oid(data):
    return sha1(b'blob %d\x00' % len(data) + data).hexdigest()


class GitHub:
    def __init__(self):
        self.actor = 'maintainer'
        self.meta = dict(full_name=SLUG, node_id=REPO, owner={'login': 'sample-org'}, private=False,
                         visibility='public', fork=False, archived=False, default_branch='main',
                         permissions={'push': True})
        self.tags = {TAG: '1' * 40, FUTURE: '2' * 40}
        self.release = dict(tag_name=TAG, draft=False, prerelease=False, published_at='2026-01-05T00:00:00Z',
                            html_url=URL + '/releases/tag/' + TAG, id=17)
        self.refs = {'main': BASE}
        self.trees = {BASE: {key: ('100644', oid(b'previous')) for key in [*CHANGES, 'src']}}
        self.pulls, self.files = {}, {}
        self.writes = []
        self.before = lambda _: None
        self.merge_base = BASE

    def advance(self):
        self.release.update(tag_name=FUTURE, html_url=URL + '/releases/tag/' + FUTURE, id=18)
        self.refs['main'] = NEW
        self.trees[NEW] = self.trees[BASE] | {'src': ('100644', oid(b'unrelated'))}
        self.pulls[1]['base']['sha'] = NEW

    def run(self, args, **kwargs):
        assert args[:4] == ['gh', 'api', '--hostname', 'github.com'], args
        endpoint = args[4]
        if endpoint == 'graphql':
            assert args[5:] == ['--method', 'POST', '--input', '-']
            payload = json.loads(kwargs['input'])
            fields = payload['variables']['input']
            operation = next(op for op in ('createRef', 'createCommitOnBranch', 'createPullRequest')
                             if op + '(input: $input)' in payload['query'])
            self.before(operation)
            self.writes.append((operation, fields))
            result = self.write(operation, fields)
        else:
            assert len(args) == 5 and not kwargs['input']
            self.before(endpoint)
            if endpoint == 'user':
                result = {'login': self.actor}
            else:
                u = urlsplit(endpoint)
                assert u.path.startswith('repos/' + SLUG)
                result = self.get(u.path[len('repos/' + SLUG):], parse_qs(u.query))
        return SimpleNamespace(stdout=json.dumps(result))

    def get(self, path, params):
        if not path:
            return self.meta
        if path == '/releases/latest':
            return self.release
        if path.startswith('/compare/'):
            return {'merge_base_commit': {'sha': self.merge_base},
                    'base_commit': {'sha': self.refs['main']},
                    'status': 'ahead' if self.merge_base == self.refs['main'] else 'diverged'}
        if path.startswith('/git/ref/'):
            ref = path.removeprefix('/git/ref/')
            kind, name = ref.split('/', 1)
            sha = (self.tags if kind == 'tags' else self.refs)[name]
            return {'ref': 'refs/' + ref, 'object': {'sha': sha, 'type': 'commit'}, 'node_id': 'node:' + name}
        if path.startswith('/git/matching-refs/heads/'):
            fragment = path.removeprefix('/git/matching-refs/heads/')
            return [{'ref': 'refs/heads/' + name} for name in self.refs if name.startswith(fragment)]
        if path.startswith('/git/commits/'):
            sha = path.split('/')[-1]
            return {'sha': sha, 'tree': {'sha': sha}}
        if path.startswith('/git/trees/'):
            sha = path.split('/')[-1]
            entries = [dict(path=name, mode=mode, type='blob', sha=digest)
                       for name, (mode, digest) in self.trees[sha].items()]
            return dict(tree=entries, truncated=False, sha=sha)
        if path == '/pulls' or path.endswith('/files'):
            if path == '/pulls':
                values = [p for p in self.pulls.values() if p['state'] == params['state'][0]
                          and ('head' not in params or params['head'] == ['sample-org:' + p['head']['ref']])]
            else:
                values = self.files[int(path.split('/')[2])]
            start = 100 * (int(params['page'][0]) - 1)
            return values[start:start+100]
        if path.startswith('/pulls/'):
            return self.pulls[int(path.split('/')[-1])]
        raise AssertionError(path)

    def write(self, op, f):
        if op == 'createRef':
            name = f['name'].removeprefix('refs/heads/')
            assert f['repositoryId'] == REPO and f['oid'] in self.trees and name not in self.refs
            self.refs[name] = f['oid']
            output = {'ref': {'id': 'node:' + name}}
        elif op == 'createCommitOnBranch':
            name = f['branch']['id'].removeprefix('node:')
            assert name.startswith(mod._PREFIX) and name != 'main'
            assert set(f) == {'branch', 'expectedHeadOid', 'message', 'fileChanges'}
            assert set(f['fileChanges']) == {'additions'}
            if self.refs[name] != f['expectedHeadOid']:
                return {'errors': [{'message': 'Changed branch'}]}
            assert 'Co-authored-by' not in str(f['message'])
            tree = self.trees[self.refs[name]].copy()
            for row in f['fileChanges']['additions']:
                assert row['path'] in CHANGES
                tree[row['path']] = ('100644', oid(base64.b64decode(row['contents'], validate=True)))
            sha = sha1(repr(tree).encode()).hexdigest()
            self.refs[name] = sha
            self.trees[sha] = tree
            for pr in self.pulls.values():
                if pr['head']['ref'] == name:
                    pr['head']['sha'] = sha
            output = {'commit': {'oid': sha}}
        elif op == 'createPullRequest':
            assert f['repositoryId'] == REPO and f['baseRefName'] == 'main'
            n = len(self.pulls) + 1
            branch = f['headRefName']
            self.pulls[n] = dict(number=n, html_url=f'{URL}/pull/{n}', title=f['title'], body=f['body'],
                                 user=dict(login=self.actor), state='open', draft=False, mergeable=True,
                                 base=dict(repo=self.meta.copy(), ref='main', sha=self.refs['main']),
                                 head=dict(repo=self.meta.copy(), ref=branch, sha=self.refs[branch]))
            output = {'pullRequest': {'number': n}}
        else:
            raise AssertionError(op)
        return {'data': {op: output}}


class PRTests(unittest.TestCase):
    def setUp(self):
        self.api = GitHub()
        self.call = self.enterContext(patch.object(mod.subprocess, 'run', side_effect=self.api.run))

    def publish(self, **options):
        values = dict(slug=SLUG, repo_id=REPO, base_branch='main', base_sha=BASE, tag=TAG, changes=CHANGES)
        return mod.publish(**(values | options))

    def test_wrong_actor_or_publication(self):
        for opts in ({'expected_actor':'different'}, {'published':'2026-01-04T00:00:00Z'}):
            with self.assertRaises(RuntimeError):
                self.publish(**opts)
            self.assertFalse(self.api.writes)

    def test_create_and_repeat(self):
        resume = self.publish()
        ref = mod._PREFIX + TAG
        self.assertEqual(resume, dict(number=1, url=URL + '/pull/1', tag=TAG, head=self.api.refs[ref]))
        self.assertEqual([op for op, _ in self.api.writes], ['createRef','createCommitOnBranch','createPullRequest'])
        tree = self.api.trees[resume['head']]
        for name, value in CHANGES.items():
            self.assertEqual(tree[name], ('100644', oid(value.encode())))
        self.assertEqual(self.publish(previous=resume), resume)
        with self.assertRaises(RuntimeError):
            self.publish()
        self.assertEqual(len(self.api.writes), 3)
        self.assertEqual(self.api.refs['main'], BASE)

    def test_known_head_new_release_updates_one_file(self):
        resume = self.publish()
        self.api.advance()
        self.api.pulls[1]['mergeable_state'] = 'behind'
        with self.assertWarnsRegex(RuntimeWarning, 'behind'):
            updated = self.publish(previous=resume, tag=FUTURE, changes=NEXT, base_sha=NEW)
        self.assertEqual(len(self.api.writes), 4)
        _, write = self.api.writes[-1]
        self.assertEqual(write['expectedHeadOid'], resume['head'])
        self.assertEqual([c['path'] for c in write['fileChanges']['additions']], ['CITATION.cff'])
        self.assertNotEqual(updated['head'], resume['head'])
        self.assertEqual(updated['number'], resume['number'])
        self.assertEqual(updated['tag'], FUTURE)
        self.assertEqual(self.api.trees[updated['head']]['src'], self.api.trees[BASE]['src'])
        self.assertNotEqual(self.api.trees[updated['head']]['src'], self.api.trees[NEW]['src'])
        with self.assertRaises(RuntimeError):
            self.publish(previous=resume, tag=FUTURE, changes=NEXT, base_sha=NEW)
        self.assertEqual(len(self.api.writes), 4)

    def test_stale_rest_base_with_verified_ancestry_and_legacy_body(self):
        prior = self.publish()
        self.api.advance()
        pr = self.api.pulls[1]
        self.assertIn('Changelog', pr['body'])
        pr['base']['sha'] = BASE
        pr['mergeable_state'] = 'behind'
        original_body = mod._LEGACY_BODY.format(base=BASE, branch=pr['head']['ref'])
        pr['body'] = original_body.replace('\n', '\r\n')
        with self.assertWarnsRegex(RuntimeWarning, 'behind'):
            result = self.publish(previous=prior, tag=FUTURE, changes=NEXT, base_sha=NEW)
        self.assertEqual([op for op, _ in self.api.writes[3:]], ['createCommitOnBranch'])
        self.assertEqual(result['number'], prior['number'])
        self.assertEqual(self.api.refs['main'], NEW)
        self.assertEqual(pr['body'], original_body.replace('\n', '\r\n'))
        with self.assertWarnsRegex(RuntimeWarning, 'behind'):
            again = self.publish(previous=result, tag=FUTURE, changes=NEXT, base_sha=NEW)
        self.assertEqual(again, result)
        self.assertEqual(len(self.api.writes), 4)

    def test_stale_rest_base_cannot_hide_changes(self):
        prior = self.publish()
        self.api.advance()
        pr = self.api.pulls[1]
        pr['base']['sha'] = BASE
        cases = [(pr['base'], {'sha': 'e' * 40}), (pr, {'body': pr['body'] + ' revised'}),
                 (pr, {'draft': True}), (pr['base'], {'ref': 'dev'}),
                 (self.api.trees[NEW], {'README.md': ('100644', oid(b'edit'))})]
        for obj, change in cases:
            with self.subTest(change=change), patch.dict(obj, change), self.assertRaises(RuntimeError):
                self.publish(previous=prior, tag=FUTURE, changes=NEXT, base_sha=NEW)
        getter = self.api.get
        for wrong in [{'base_commit': {'sha': BASE}}, {'status': 'behind'}, {'status': 'ahead'}]:
            def changed_comparison(path, params):
                result = getter(path, params)
                return result | wrong if path.startswith('/compare/') else result
            with patch.object(self.api, 'get', side_effect=changed_comparison), self.assertRaises(RuntimeError):
                self.publish(previous=prior, tag=FUTURE, changes=NEXT, base_sha=NEW)
        self.assertEqual(len(self.api.writes), 3)

    def test_drifted_base_docs_or_history_block_updates(self):
        resume = self.publish()
        self.api.advance()
        with patch.dict(self.api.trees[NEW],{'README.md': ('100644',oid(b'human'))}), self.assertRaises(RuntimeError):
            self.publish(previous=resume, tag=FUTURE, changes=NEXT, base_sha=NEW)
        self.api.merge_base = 'f'*40
        with self.assertRaises(RuntimeError):
            self.publish(previous=resume, tag=FUTURE, changes=NEXT, base_sha=NEW)
        self.assertEqual(len(self.api.writes), 3)

    def test_closed_suppresses_same_tag_and_allows_new_tag(self):
        resume = self.publish()
        self.api.pulls[1]['state'] = 'closed'
        del self.api.refs[mod._PREFIX + TAG]
        self.assertEqual(self.publish(previous=resume), resume)
        with self.assertRaises(RuntimeError):
            self.publish()
        self.assertEqual(len(self.api.writes), 3)
        self.api.advance()
        self.assertEqual(self.publish(tag=FUTURE, previous=resume, changes=NEXT, base_sha=NEW)['number'], 2)

    def test_invalid_inputs_never_contact_github(self):
        for options in [dict(slug='../other'), dict(repo_id=''), dict(base_sha='abc'), dict(base_branch='../main'),
                        dict(base_branch=mod._PREFIX + TAG), dict(tag='v1.2.1-beta'), dict(changes={}),
                        dict(previous={'number':1}), dict(changes={'README.md':b'bytes'}),
                        dict(changes={'README.md':'\0'}), dict(changes={'README.md':''}),
                        dict(changes={'README.EN.md':'a', 'README.en.md':'b'})]:
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.publish(**options)
        for path in ['../README.md','doc/README.md','README.md/../x','README.md\n','scripts/check.py',
                     '.github/workflows/cloud.yml','/CITATION.cff','README.py','NOTICE.md','CHANGELOG.md']:
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.publish(changes={path:'not allowed'})
        self.call.assert_not_called()

    def test_remote_identity_status_and_release(self):
        for target, wrong in [(self.api.meta, dict(permissions={}, fork=True, archived=True, private=True,
                               default_branch='new-main', disabled=True, node_id='another', full_name='org/new',
                               visibility='internal', owner={'login':'other'})),
                              (self.api.release, dict(tag_name=FUTURE, html_url=URL+'/releases', draft=True,
                               prerelease=True, published_at=None)), (self.api.refs, dict(main='0'*40))]:
            for key, value in wrong.items():
                with self.subTest(key=key), patch.dict(target,{key:value}), self.assertRaises(RuntimeError):
                    self.publish()
        self.assertFalse(self.api.writes)

    def test_reject_unknown_branch_and_symlink(self):
        with patch.dict(self.api.refs,{mod._PREFIX + TAG:BASE}), self.assertRaises(RuntimeError):
            self.publish()
        for mode in ['120000','160000','100755']:
            with patch.dict(self.api.trees[BASE],{'README.md': (mode,oid(b'other'))}), self.assertRaises(RuntimeError):
                self.publish()
        with self.assertRaises(RuntimeError):
            self.publish(changes={'README.de.md':'new'})
        with self.assertRaises(ValueError):
            self.publish(changes={'README.md':'previous'})
        self.assertFalse(self.api.writes)

    def test_foreign_edits_block_updates(self):
        resume = self.publish()
        pr = self.api.pulls[1]
        for target, wrong in [(pr, dict(user={'login':'another'}, draft=True, auto_merge={'method':'SQUASH'},
                                body='edited', title='edited', mergeable=False, mergeable_state='dirty')),
                              (pr['head'], dict(sha='0'*40, repo={'node_id':'fork'}, ref='work')),
                              (pr['base'], dict(sha='0'*40, repo={'node_id':'other'}, ref='other')),
                              (self.api.refs, {pr['head']['ref']:'0'*40}),
                              (self.api.trees[resume['head']], {'other.py': ('100644', oid(b'new'))})]:
            for key, value in wrong.items():
                with self.subTest(key=key), patch.dict(target,{key:value}), self.assertRaises(RuntimeError):
                    self.publish(previous=resume, changes=CHANGES | {'README.md':'update'})
        self.assertEqual(len(self.api.writes), 3)

    def test_open_pr_rename_on_second_page_blocks(self):
        self.api.pulls[1] = dict(number=1, state='open', head={'ref':'human', 'sha':BASE}, changed_files=101)
        self.api.files[1] = [{'filename':str(i)} for i in range(100)] + [dict(filename='new.md',previous_filename='README.md')]
        with self.assertRaisesRegex(RuntimeError, 'already touches'):
            self.publish()
        self.assertFalse(self.api.writes)

    def test_race_while_updating_does_not_overwrite_head(self):
        resume = self.publish()
        def race(operation):
            if operation == 'createCommitOnBranch':
                self.api.refs[mod._PREFIX + TAG] = '0'*40
        self.api.before = race
        with self.assertRaisesRegex(RuntimeError, 'rejected'):
            self.publish(previous=resume, changes=CHANGES | {'CITATION.cff':'version: 2.1.0 # checked'})
        self.assertEqual(self.api.refs[mod._PREFIX + TAG], '0'*40)
        self.assertEqual(len(self.api.writes), 4)

    def test_recheck_default_branch_after_ref_creation(self):
        def race(operation):
            if operation == 'createRef':
                self.api.refs['main'] = '0'*40
        self.api.before = race
        with self.assertRaisesRegex(RuntimeError, 'moved'):
            self.publish()
        self.assertEqual([op for op,_ in self.api.writes], ['createRef'])

    def test_gh_failure_is_not_an_absent_ref(self):
        for error in (subprocess.TimeoutExpired('gh', 45), FileNotFoundError(),
                      subprocess.CalledProcessError(403, 'gh')):
            self.call.side_effect = error
            with self.assertRaises(RuntimeError):
                self.publish()
        self.assertFalse(self.api.writes)


if __name__ == '__main__':
    unittest.main()
