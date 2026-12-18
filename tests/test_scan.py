"""Offline inventory, incremental scans and scheduling with a temporary account."""
from contextlib import redirect_stdout
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from hashlib import sha1
from io import StringIO
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import portfolio as app
import portfolio_scan as scan


SLUG = 'example/scores'
OLD, NEW, BRANCH = 'a' * 40, 'b' * 40, 'c' * 40
FILES = {'README.md': '# Example\n', 'CITATION.cff': 'version: 1.0.0\n'}
ENTRIES = [{'name': name} for name in FILES]
CHANGES = {'CITATION.cff': 'version: 1.1.0\n'}
RECEIPT = dict(url='https://github.com/example/scores/pull/7', number=7,
               head=BRANCH, tag='v1.1.0')


def node(**fields):
    item = dict(id='repo-1', nameWithOwner=SLUG, description='Synthetic score means',
                isFork=False, isArchived=False, isDisabled=False, isPrivate=False,
                defaultBranchRef={'name': 'main', 'target': {'oid': NEW}},
                repositoryTopics={'nodes': [{'topic': {'name': 'scores'}}]},
                refs={'nodes': []}, latestRelease=None)
    item.update(fields)
    return item


def page(nodes, cursor=None, login='example', owner_id='account-1'):
    return {'viewer': {'login': login}, 'repositoryOwner': {
        'id': owner_id, 'login': 'example', 'repositories': {
            'nodes': nodes, 'pageInfo': {'hasNextPage': bool(cursor), 'endCursor': cursor}}}}


def publication(**fields):
    d = dict(tagName='v1.1.0', tagCommit={'oid': BRANCH}, publishedAt='2026-01-02T17:00:00Z',
             isDraft=False, isPrerelease=False)
    d.update(fields)
    return d


class Isolated(unittest.TestCase):
    def mock(self, *args, **kwargs):
        return self.enterContext(patch.object(*args, **kwargs))

    def setUp(self):
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, HOME=str(tmp)))
        self.mock(app, 'HOME', tmp / 'state')
        self.mock(app, 'CONF', tmp / 'config')
        self.process = self.mock(subprocess, 'Popen', side_effect=AssertionError('Unexpected process'))
        self.addCleanup(self.process.assert_not_called)
        self.api = self.mock(scan, 'api', side_effect=AssertionError('Unexpected GitHub request'))
        self.publish = self.mock(app.portfolio_pr, 'publish', side_effect=AssertionError('Unexpected publish'))
        self.now = datetime(2026, 1, 3, 9, tzinfo=timezone.utc)
        self.clock = self.mock(app, 'clock', return_value=self.now)
        self.cfg = dict(account='example', owners={'example': 'account-1'}, timezone='UTC',
                        open_pr=True, period_hours=4, hour=9)
        self.stdout = self.enterContext(redirect_stdout(StringIO()))


class ScopeAndImpact(Isolated):
    def test_pages_and_private_opt_in(self):
        other = node(id='repo-2', nameWithOwner='example/second')
        private = node(id='repo-3', nameWithOwner='example/selected', isPrivate=True)
        gql = self.mock(scan, 'gql', side_effect=[page([node()], 'next'), page([other]),
                                                 {'repository': private}])
        rows = scan.inventory(dict(self.cfg, private=['example/selected']))
        self.assertEqual(set(rows), {'repo-1', 'repo-2', 'repo-3'})
        self.assertIn('privacy:PUBLIC', gql.call_args_list[0].args[0])
        self.assertEqual(gql.call_args_list[1].kwargs['cursor'], 'next')
        self.assertEqual(scan.classify(rows['repo-3'], self.cfg), 'private')

    def test_inventory_fails_closed(self):
        for batch in [page([], login='other'), page([], owner_id='other'),
                      page([node(), node()]), page([node(isPrivate=True)]),
                      page([node(nameWithOwner='other/scores')])]:
            with self.subTest(batch=batch), patch.object(scan, 'gql', return_value=batch):
                with self.assertRaises(RuntimeError):
                    scan.inventory(self.cfg)
        with patch.object(scan, 'gql', return_value=page([])) as request:
            with self.assertRaises(ValueError):
                scan.inventory(dict(self.cfg, private=['other/selected']))
            self.assertEqual(request.call_count, 1)
        with patch.object(scan, 'gql', side_effect=[page([]), {'repository': node()}]):
            with self.assertRaises(RuntimeError):
                scan.inventory(dict(self.cfg, private=[SLUG]))

    def test_roles(self):
        for kind, fields in [('project', {}), ('history', {'isDisabled': True}),
                             ('history', {'isArchived': True}), ('fork', {'isFork': True}),
                             ('directory', {'nameWithOwner': 'example/.github'}),
                             ('profile', {'nameWithOwner': 'example/Example'}),
                             ('private', {'isPrivate': True, 'isFork': True})]:
            self.assertEqual(scan.classify(node(**fields), self.cfg), kind)
        for kind in ('history', 'planned'):
            self.assertEqual(scan.classify(node(), {kind: [SLUG]}), kind)

    def test_documents_pin_directory_and_validate_blob(self):
        raw = '# Test 文档'.encode()
        oid = sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
        tree = {'node': {'object': {'entries': [{'name': 'README.md', 'oid': oid,
                                                  'type': 'blob', 'mode': 33188}]}}}
        blob = dict(oid=oid, byteSize=len(raw), text=raw.decode(), isTruncated=False)
        gql = self.mock(scan, 'gql')
        row = dict(head=NEW, kind='directory')
        gql.side_effect = [tree, {'node': {'f0': blob}}]
        files, _ = scan.documents(node(), row)
        self.assertEqual(files, {'README.md': raw.decode()})
        self.assertEqual(gql.call_args_list[0].kwargs['expr'], NEW + ':profile/')
        self.assertIn(oid, gql.call_args_list[1].args[0])
        for fields in [dict(text='different'), dict(isTruncated=True), dict(byteSize=524289)]:
            gql.side_effect = [tree, {'node': {'f0': dict(blob, **fields)}}]
            with self.assertRaises(ValueError):
                scan.documents(node(), row)
        tree['node']['object']['entries'][0]['mode'] = 40960
        gql.side_effect = [tree]
        with self.assertRaises(ValueError):
            scan.documents(node(), row)

    def test_comparison_rejects_truncation_and_keeps_both_rename_paths(self):
        self.assertEqual(scan.differences(SLUG, NEW, NEW), [])
        self.assertEqual(scan.differences(SLUG, None, NEW), [])
        with self.assertRaises(ValueError):
            scan.differences(SLUG, 'bad', NEW)
        self.api.assert_not_called()
        self.api.side_effect = None
        for value in [{'status': 'diverged', 'files': []}, {'status': 'ahead'},
                      {'status': 'ahead', 'files': [{}] * 300}]:
            self.api.return_value = value
            with self.assertRaises(ValueError):
                scan.differences(SLUG, OLD, NEW)
        self.api.return_value = {'status': 'ahead', 'files': [
            {'filename': 'new.py', 'previous_filename': 'old.py'}, {'filename': 'new.py'}]}
        self.assertEqual(scan.differences(SLUG, OLD, NEW), ['new.py', 'old.py'])
        self.api.assert_called_with(f'repos/{SLUG}/compare/{OLD}...{NEW}')

    def test_limit_requires_confirmed_ancestry(self):
        self.api.side_effect = None
        payload = {'status': 'ahead', 'files': [{}] * 300, 'merge_base_commit': {'sha': OLD}}
        self.api.return_value = payload
        with self.assertRaises(scan.ComparisonLimit):
            scan.differences(SLUG, OLD, NEW)
        for field in ({'status': 'diverged'}, {'merge_base_commit': {'sha': NEW}}, {'files': None}):
            self.api.return_value = {**payload, **field}
            with self.assertRaises(ValueError) as err:
                scan.differences(SLUG, OLD, NEW)
            self.assertNotIsInstance(err.exception, scan.ComparisonLimit)

    def test_media_hints_follow_changed_paths(self):
        binding = {'images': ['assets/demo.png'], 'shots': [
            dict(paths=['scripts/*.py', 'ui/*'], start=4, end=8, title='Example'),
            dict(paths=['src/other.py'], start=8, end=12, title='Unchanged')]}
        paths = ['ui/result.tsx', 'scripts/run.py', 'src/model.py', 'assets/demo.png',
                 'README.zh-TW.md', 'tests/test_run.py', 'fixtures/demo.mp4']
        groups, media = scan.impact(paths, binding)
        self.assertEqual(set(groups), {'assets', 'documentation', 'interface', 'commands', 'implementation'})
        self.assertEqual(media, ['assets/demo.png', '4–8s · Example'])
        self.assertEqual(scan.impact(['test/test.py', 'docs/guide.md'], binding), ([], []))
        self.assertEqual(scan.impact(['README.md', 'CITATION.cff'], binding), (['documentation'], []))

    def test_language_navigation_and_video_parity(self):
        row = dict(kind='project', notes=[])
        files = {'README.md': '[翻译](README.zh-TW.md) [demo](https://youtu.be/Abcdefg1234)',
                 'README.zh-TW.md': '[English](README.md) [broken](#missing) [absent](gone/a.md)'}
        scan.inspect_docs(files, [{'name': k} for k in files], row)
        self.assertEqual(row['videos'], ['Abcdefg1234'])
        self.assertTrue(any('missing' in s for s in row['notes']))
        self.assertTrue(any('gone' in s for s in row['notes']))

    def test_release_date_and_policy(self):
        row = dict(slug=SLUG, notes=[], release='v1.1.0')
        cfg = dict(self.cfg, dates={SLUG: 'Asia/Taipei'})
        files = dict(FILES, **{'CITATION.cff': 'version: 1.0.0\nrepository-code: https://github.com/' + SLUG})
        prepare = self.mock(scan.patch, 'prepare', return_value=CHANGES)
        for rel in [None, publication(isDraft=True), publication(isPrerelease=True)]:
            self.assertEqual(scan.changes_for(node(latestRelease=rel), row, files, cfg), {})
        with self.assertRaises(ValueError):
            scan.changes_for(node(latestRelease=publication(tagCommit=None)), row, files, cfg)
        item = node(latestRelease=publication())
        self.assertEqual(scan.changes_for(item, row, files, dict(cfg, manual=[SLUG])), {})
        prepare.assert_not_called()
        self.assertEqual(scan.changes_for(item, row, files, cfg), CHANGES)
        prepare.assert_called_once_with(files, SLUG, 'v1.1.0', '2026-01-03')


class Controller(Isolated):
    def setUp(self):
        super().setUp()
        self.state = {}
        self.item = node(latestRelease=publication())
        self.inventory = self.mock(scan, 'inventory', return_value={'repo-1': self.item})
        self.docs = self.mock(scan, 'documents', return_value=(FILES, ENTRIES))
        self.diff = self.mock(scan, 'differences', return_value=[])
        self.changes = self.mock(scan, 'changes_for', return_value={})
        self.baseline = {'heads': {SLUG: OLD}}
        app.save(app.HOME / 'baseline.json', self.baseline)

    def run_scan(self, **options):
        rc = app.run(self.cfg, self.state, **options)
        self.assertEqual(app.load(app.HOME / 'state.json'), self.state)
        self.assertTrue((app.HOME / 'dashboard/index.html').is_file())
        return rc

    def cli(self, *args):
        mask = os.umask(0o077)
        try:
            with patch.object(sys, 'argv', ['portfolio.py', *args]), patch.object(app, 'config', return_value=self.cfg):
                return app.main()
        finally:
            os.umask(mask)

    @property
    def current(self):
        return self.state['repos']['repo-1']

    def test_opt_in_tick_and_period_boundary(self):
        early = self.now - timedelta(minutes=1)
        self.assertEqual(app.due(early, self.cfg, {}), 'scan')
        self.assertEqual(app.due(self.now, dict(self.cfg, open_pr=False), {}), 'scan')
        self.assertEqual(app.due(self.now, self.cfg, {'complete_scan': early.isoformat()}), 'sync')
        self.assertEqual(self.cli('tick'), 0)
        state = app.load(app.HOME / 'state.json')
        self.assertEqual(state['last_batch'], '2026-01-03')
        self.assertEqual(self.cli('tick'), 0)
        self.assertEqual(self.inventory.call_count, 1)
        self.assertEqual(app.due(self.now + timedelta(hours=4), self.cfg, state), 'scan')
        self.assertEqual(app.due(self.now + timedelta(days=1), self.cfg, state), 'sync')
        self.publish.assert_not_called()

    def test_scope_and_status_are_read_only(self):
        self.assertEqual(self.run_scan(only=SLUG), 0)
        self.assertNotIn('complete_scan', self.state)
        self.assertNotIn('last_batch', self.state)
        with self.assertRaises(ValueError):
            self.run_scan(only='example/missing')
        saved = {f: f.read_bytes() for f in app.HOME.rglob('*') if f.is_file()}
        for cmd in ['status', 'plan', 'status']:
            self.assertEqual(self.cli(cmd), 0)
        self.assertEqual(saved, {f: f.read_bytes() for f in app.HOME.rglob('*') if f.is_file()})
        self.assertEqual(self.inventory.call_count, 2)
        self.publish.assert_not_called()

    def test_empty_target_does_not_expand(self):
        for bad in ('', '  ', 'example/..', 'a/b/c'):
            with self.assertRaises(ValueError):
                app.run(self.cfg, self.state, sync=True, only=bad)
        self.inventory.assert_not_called()
        self.publish.assert_not_called()

    def test_hold_survives_scan(self):
        self.run_scan()
        self.item['nameWithOwner']='example/renamed'
        self.changes.return_value=CHANGES
        self.run_scan()
        self.run_scan(sync=True)
        self.assertTrue(self.current['scope_hold'])
        self.publish.assert_not_called()

    def assert_persistent_hold(self, key, slug):
        self.run_scan(sync=True)
        self.publish.assert_not_called()
        token = self.state['repos'][key]['scope_hold']
        self.assertTrue(token.startswith(slug + '@') and token[len(slug) + 1:])
        for options in ({}, {'sync': True}, {'sync': True, 'full': True}):
            self.state = app.load(app.HOME / 'state.json')
            self.run_scan(**options)
            self.assertEqual(self.state['repos'][key]['scope_hold'], token)
            self.publish.assert_not_called()
        return token

    def check_name_reuse(self, slug, renamed=False):
        self.run_scan()
        nodes = {}
        if renamed:
            # Process the renamed original first to catch in-place history updates.
            nodes['repo-1'] = dict(self.item, nameWithOwner='example/renamed')
        nodes['repo-2'] = node(id='repo-2', nameWithOwner=slug, latestRelease=publication())
        self.inventory.return_value = nodes
        self.changes.side_effect = lambda item, *_: CHANGES if item['id'] == 'repo-2' else {}
        self.assert_persistent_hold('repo-2', slug)

    def test_same_name_different_id_needs_confirmation(self):
        self.check_name_reuse(SLUG)

    def test_case_variant_different_id_needs_confirmation(self):
        self.check_name_reuse('example/Scores')

    def test_new_id_reuses_renamed_repository_name(self):
        self.check_name_reuse(SLUG, renamed=True)

    def test_confirmation_is_specific_to_one_return_from_manual(self):
        self.changes.side_effect = lambda item, row, files, cfg: {} if SLUG in cfg['manual'] else CHANGES
        self.cfg['manual'] = [SLUG]
        self.run_scan()
        self.cfg['manual'] = []
        self.run_scan()
        first = self.current['scope_hold']
        self.cfg['confirmed'] = {'repo-1': first}
        self.run_scan()
        self.assertFalse(self.current.get('scope_hold'))
        self.assertEqual(self.current['changes'], sorted(CHANGES))

        self.cfg['manual'] = [SLUG]
        self.run_scan()
        self.cfg['manual'] = []
        second = self.assert_persistent_hold('repo-1', SLUG)
        self.assertNotEqual(second, first)
        self.cfg['confirmed'] = {'repo-1': SLUG}
        self.run_scan(sync=True)
        self.assertEqual(self.current['scope_hold'], second)
        self.publish.assert_not_called()

    def test_same_id_returns_after_absence_needs_confirmation(self):
        # Keep the release and commit unchanged to exercise the signature cache.
        self.changes.return_value = CHANGES
        self.run_scan()
        self.inventory.return_value = {}
        self.run_scan()
        self.state = app.load(app.HOME / 'state.json')
        self.inventory.return_value = {'repo-1': self.item}
        self.assert_persistent_hold('repo-1', SLUG)

    def test_missing_policy_disables_writes(self):
        app.CONF.mkdir(exist_ok=True)
        (app.CONF/'automation.toml').write_text('account="example"' + chr(10) + 'open_pr=true')
        (app.CONF/'repositories.toml').write_text('private=[]'+chr(10)+'[owners]'+chr(10)+'example="test"')
        with self.assertRaises(ValueError):
            app.config()

    def test_non_project_roles_do_not_publish(self):
        self.cfg['planned'] = ['example/planned']
        self.inventory.return_value = {str(i): node(id=str(i), **fields) for i, fields in enumerate([
            {'nameWithOwner': 'example/archive', 'isArchived': True},
            {'nameWithOwner': 'example/fork', 'isFork': True},
            {'nameWithOwner': 'example/planned'}, {'nameWithOwner': 'example/.github'},
            {'nameWithOwner': 'example/example'}, {'nameWithOwner': 'example/selected', 'isPrivate': True},
            {'nameWithOwner': 'example/empty', 'defaultBranchRef': None}])}
        self.run_scan(sync=True)
        self.assertEqual(self.state['repos']['0']['status'], 'INDEX')
        self.assertEqual(self.state['repos']['1']['status'], 'INDEX')
        self.assertEqual(self.state['repos']['2']['status'], 'REVIEW')
        self.assertEqual(self.state['repos']['6']['status'], 'REVIEW')
        self.changes.assert_not_called()
        self.publish.assert_not_called()

    def test_skip_month_boundary_and_full_scan(self):
        self.assertEqual(self.run_scan(), 0)
        self.assertEqual(self.current['checked_head'], NEW)
        self.diff.assert_called_once_with(SLUG, OLD, NEW)
        self.run_scan()
        self.assertEqual(self.docs.call_count, 1)
        self.run_scan(full=True)
        self.assertEqual(self.docs.call_count, 2)
        self.clock.return_value = self.now.replace(month=2)
        self.run_scan()
        self.assertEqual(self.docs.call_count, 3)
        self.publish.assert_not_called()

    def test_open_pr_sync_is_idempotent_and_refreshes_ci(self):
        self.changes.return_value = CHANGES
        self.publish.side_effect = None
        self.publish.return_value = dict(RECEIPT)
        pr = self.mock(app, 'pr_status', return_value=dict(RECEIPT, state='OPEN', ci='PENDING'))
        self.assertEqual(self.run_scan(), 0)
        self.assertEqual(self.current['status'], 'READY')
        self.assertEqual(self.current['checked_head'], OLD)
        self.assertIn('+++ b/CITATION.cff', next((app.HOME / 'patches').glob('*.diff')).read_text())
        self.publish.assert_not_called()
        self.assertEqual(self.run_scan(sync=True), 0)
        self.assertEqual(self.current['status'], 'PR')
        pr.return_value = dict(RECEIPT, state='OPEN', ci='SUCCESS')
        self.assertEqual(self.run_scan(sync=True), 0)
        self.assertEqual(self.current['pr']['ci'], 'SUCCESS')
        pr.return_value = dict(RECEIPT, state='CLOSED', ci='SUCCESS')
        self.assertEqual(self.run_scan(sync=True), 0)
        self.assertEqual(self.current['status'], 'REVIEW')
        self.publish.assert_called_once()

    def test_inventory_outage_preserves_previous_records_and_schedule(self):
        self.run_scan()
        before = deepcopy(self.state)
        self.inventory.side_effect = RuntimeError('offline fixture')
        with self.assertRaises(RuntimeError):
            self.run_scan(sync=True)
        saved = app.load(app.HOME / 'state.json')
        self.assertEqual(saved['repos'], before['repos'])
        self.assertEqual(saved['complete_scan'], before['complete_scan'])
        self.assertNotIn('last_batch', saved)
        self.assertTrue(saved['errors'])
        self.assertNotEqual(self.cli('status'), 0)

    def test_error_keeps_review_baseline_and_next_scan_retries(self):
        self.docs.side_effect = ValueError('simulated bad blob')
        self.assertNotEqual(self.run_scan(), 0)
        self.assertEqual(self.current['status'], 'ERROR')
        self.assertEqual(self.current['checked_head'], OLD)
        self.assertEqual(app.load(app.HOME / 'baseline.json'), self.baseline)
        self.docs.side_effect = None
        self.assertEqual(self.run_scan(), 0)
        self.diff.assert_called_once_with(SLUG, OLD, NEW)
        self.assertEqual(self.current['status'], 'OK')
        self.assertEqual(self.current['checked_head'], NEW)

    def test_scoped_scan_does_not_erase_other_errors(self):
        other = node(id='repo-2', nameWithOwner='example/other')
        self.inventory.return_value['repo-2'] = other
        self.state.update(errors=['example/other · read failed'], repos={'repo-2': dict(
            kind='project', slug='example/other', status='ERROR', notes=['read failed'], checked_head=OLD)})
        self.run_scan(only=SLUG)
        self.assertEqual(self.state['repos']['repo-2']['status'], 'ERROR')
        self.assertTrue(any('example/other' in s for s in self.state['errors']))
        self.assertNotEqual(self.cli('status'), 0)

    def test_changed_baseline_invalidates_unchanged_inventory(self):
        app.save(app.HOME / 'baseline.json', {})
        self.run_scan()
        self.assertEqual(self.current['status'], 'REVIEW')
        app.save(app.HOME / 'baseline.json', self.baseline)
        self.run_scan()
        self.assertEqual(self.current['status'], 'OK')
        self.diff.assert_called_with(SLUG, OLD, NEW)

    def test_sync_requires_opt_in_and_stable_identity(self):
        self.changes.return_value = CHANGES
        self.cfg['open_pr'] = False
        self.assertNotEqual(self.run_scan(sync=True), 0)
        self.publish.assert_not_called()
        self.cfg['open_pr'] = True
        self.current.update(slug='example/previous-name')
        self.assertNotEqual(self.run_scan(sync=True), 0)
        self.publish.assert_not_called()

    def test_pr_status_no_checks_and_identity_guard(self):
        response = dict(state='OPEN', headRefOid=BRANCH, commits={'nodes': [
            {'commit': {'statusCheckRollup': None}}]})
        gql = self.mock(scan, 'gql', return_value={'repository': {'pullRequest': response}})
        with self.assertRaises(ValueError):
            app.pr_status(SLUG, dict(RECEIPT, url='https://github.com/other/scores/pull/7'))
        gql.assert_not_called()
        self.assertEqual(app.pr_status(SLUG, RECEIPT)['ci'], 'NO_CHECKS')
        self.assertEqual(gql.call_args.kwargs['n'], 7)

    def test_pending_pr_preserved_when_readback_fails(self):
        self.changes.return_value = CHANGES
        self.publish.side_effect = None
        self.publish.return_value = dict(RECEIPT)
        pr = self.mock(app, 'pr_status', side_effect=RuntimeError('offline readback'))
        self.assertNotEqual(self.run_scan(sync=True), 0)
        self.assertEqual(self.current['pr']['url'], RECEIPT['url'])
        self.assertEqual(self.current['submitted'], app.digest(CHANGES))
        pr.side_effect = None
        pr.return_value = dict(RECEIPT, state='OPEN', ci='SUCCESS')
        self.assertEqual(self.run_scan(sync=True), 0)
        self.publish.assert_called_once()

    def test_binding_changed_at_same_commit_recalculates_notices(self):
        self.diff.return_value = ['scripts/scores.py']
        self.run_scan()
        self.assertEqual(self.current['media'], [])
        app.save(app.HOME / 'media-bindings.json', {SLUG: {'shots': [
            dict(start=0, end=3, title='Calculate scores', paths=['scripts/*.py'])]}})
        self.run_scan()
        self.assertEqual(self.current['media'], ['0–3s · Calculate scores'])
        self.assertEqual(self.current['checked_head'], OLD)

    def test_profile_missing_video_remains_visible(self):
        profile = node(nameWithOwner='example/example')
        self.inventory.return_value = {profile['id']: profile}
        app.save(app.HOME / 'baseline.json', {'videos': ['Abcdefg1234']})
        self.run_scan()
        self.assertTrue(any('Abcdefg1234' in n for n in self.current['notes']))
        self.assertEqual(self.current['status'], 'REVIEW')
        self.changes.assert_not_called()

    def test_changed_pr_head_blocks_writes(self):
        self.state['repos'] = {'repo-1': dict(slug=SLUG, kind='project', checked_head=OLD,
                                             status='PR', pr=dict(RECEIPT))}
        self.mock(scan, 'gql', return_value={'repository': {'pullRequest': {'headRefOid': NEW}}})
        self.assertNotEqual(self.run_scan(sync=True), 0)
        self.assertEqual(self.current['pr']['head'], BRANCH)
        self.assertEqual(self.current['checked_head'], OLD)
        self.assertEqual(self.current['status'], 'ERROR')
        self.publish.assert_not_called()

    def ack(self, *extra, head=NEW, slug=SLUG):
        return self.cli('ack', '--repo', slug, '--head', head, *extra)

    def test_ack_advances_only_reviewed_commit_and_preserves_evidence(self):
        self.cfg['manual'] = [SLUG]
        self.diff.return_value = ['ui/results.tsx', 'scripts/run.py']
        self.run_scan()
        self.cli('plan')
        self.assertIn(NEW, self.stdout.getvalue())
        before = deepcopy(self.current)
        self.assertEqual(self.ack(), 0)
        self.state = app.load(app.HOME / 'state.json')
        self.assertEqual(self.current['checked_head'], NEW)
        self.assertEqual(self.current['status'], 'OK')
        self.assertTrue(self.current['restricted'])
        for field in ('impact', 'media', 'notes'):
            self.assertEqual(self.state['reviews'][0][field], before[field])
            self.assertFalse(self.current[field])
        self.assertEqual(app.load(app.HOME / 'baseline.json'), self.baseline)
        self.assertNotIn('last_batch', self.state)
        with self.assertRaises(ValueError):
            self.ack()
        self.diff.return_value = []
        self.run_scan(full=True)
        self.diff.assert_called_with(SLUG, NEW, NEW)
        self.assertEqual(self.current['status'], 'OK')
        self.item['defaultBranchRef']['target']['oid'] = BRANCH
        self.diff.return_value = ['scripts/later.py']
        self.run_scan()
        self.diff.assert_called_with(SLUG, NEW, BRANCH)
        self.assertEqual(self.current['status'], 'REVIEW')
        self.assertEqual(len(self.state['reviews']), 1)
        self.publish.assert_not_called()

    def test_reviewed_full_comparison_preserves_correction(self):
        self.diff.side_effect = scan.ComparisonLimit('Inspect complete comparison')
        self.changes.return_value = CHANGES
        self.run_scan(sync=True)
        self.publish.assert_not_called()
        self.assertEqual(self.ack('--reviewed-diff-from', OLD), 0)
        self.state = app.load(app.HOME / 'state.json')
        self.assertEqual(self.current['status'], 'READY')
        self.assertEqual(self.current['patch'], app.digest(CHANGES))
        self.assertEqual(self.current['checked_head'], NEW)
        self.publish.assert_not_called()
        self.diff.side_effect = None
        self.publish.side_effect = None
        self.publish.return_value = dict(RECEIPT)
        self.mock(app, 'pr_status', return_value=dict(RECEIPT, state='OPEN'))
        self.assertEqual(self.run_scan(sync=True), 0)
        self.publish.assert_called_once()

    def test_reviewed_full_comparison_keeps_existing_pr(self):
        self.run_scan()
        prior = dict(RECEIPT, tag='v1.0.0', state='OPEN')
        self.current.update(pr=prior, checked_head=OLD, submitted='old')
        self.mock(app, 'pr_status', return_value=prior)
        self.diff.side_effect = scan.ComparisonLimit('Inspect complete comparison')
        self.changes.return_value = CHANGES
        self.run_scan(sync=True)
        self.cli('plan')
        self.assertIn(OLD, self.stdout.getvalue())
        self.assertEqual(self.ack('--reviewed-diff-from', OLD), 0)
        self.state = app.load(app.HOME / 'state.json')
        self.assertEqual(self.current['status'], 'PR')
        self.assertEqual(self.current['pr'], prior)
        self.assertEqual(self.current['submitted'], 'old')
        self.assertEqual(self.current['notes'], ['A newer release is available'])
        self.publish.assert_not_called()
        self.diff.side_effect = None
        self.publish.side_effect = None
        self.publish.return_value = dict(RECEIPT)
        self.assertEqual(self.run_scan(sync=True), 0)
        self.assertEqual(self.publish.call_args.args[6]['number'], prior['number'])

    def test_ack_first_project_is_stable_on_full_scan(self):
        app.save(app.HOME / 'baseline.json', {})
        self.run_scan()
        self.assertIsNone(self.current['checked_head'])
        self.assertEqual(self.ack(), 0)
        self.state = app.load(app.HOME / 'state.json')
        self.run_scan(full=True)
        self.assertEqual(self.current['status'], 'OK')
        self.assertIsNone(self.state['reviews'][0]['diff_from'])
        self.assertEqual(app.load(app.HOME / 'baseline.json'), {})

    def test_ack_rejects_stale_scope_and_changed_remote_or_config(self):
        self.diff.return_value = ['bin/run']
        self.run_scan()
        for fields in ({'head': NEW[:12]}, {'head': OLD}, {'slug': ''}, {'slug': 'other/scores'}):
            with self.assertRaises(ValueError):
                self.ack(**fields)
        for fields in ({'id': 'repo-2'}, {'nameWithOwner': 'example/new'}, {'isPrivate': True},
                       {'isArchived': True}, {'defaultBranchRef': {'name': 'new', 'target': {'oid': NEW}}},
                       {'defaultBranchRef': {'name': 'main', 'target': {'oid': BRANCH}}},
                       {'latestRelease': publication(tagName='v1.2.0')}):
            with self.subTest(fields=fields), patch.dict(self.item, fields), self.assertRaises(ValueError):
                self.ack()
        with patch.dict(self.cfg, manual=[SLUG]), self.assertRaises(ValueError):
            self.ack()
        self.inventory.side_effect = [{'repo-1': self.item}, {}]
        with self.assertRaises(ValueError):
            self.ack()
        self.assertEqual(app.load(app.HOME / 'state.json'), self.state)
        self.publish.assert_not_called()

    def test_ack_refuses_unresolved_findings_holds_and_open_pr(self):
        self.diff.return_value = ['bin/run']
        self.run_scan()
        for fields in ({'scope_hold': 'pending'}, {'missing': True}, {'status': 'ERROR'},
                       {'changes': ['README.md']}, {'pr': dict(RECEIPT, state='OPEN')}):
            with patch.dict(self.current, fields):
                app.save(app.HOME / 'state.json', self.state)
                with self.assertRaises(ValueError):
                    self.ack()
        app.save(app.HOME / 'state.json', self.state)
        self.changes.return_value = CHANGES
        with self.assertRaises(ValueError):
            self.ack()
        self.assertFalse((app.HOME / 'patches').exists())
        self.changes.return_value = {}
        self.docs.return_value = ({}, [])
        self.run_scan(full=True)
        self.assertEqual(self.current['status'], 'REVIEW')
        with self.assertRaises(ValueError):
            self.ack()
        self.assertEqual(app.load(app.HOME / 'state.json'), self.state)
        self.publish.assert_not_called()

    def test_limit_needs_complete_diff_confirmation_and_never_auto_writes(self):
        self.diff.side_effect = scan.ComparisonLimit('Check all changed files')
        self.changes.return_value = CHANGES
        self.run_scan(sync=True)
        self.assertEqual(self.current['status'], 'REVIEW')
        self.changes.return_value = {'CITATION.cff': 'version: 2.0.0'}
        with self.assertRaises(ValueError):
            self.ack('--reviewed-diff-from', OLD)
        self.changes.return_value = {}
        self.run_scan(full=True)
        with self.assertRaises(ValueError):
            self.ack()
        with self.assertRaises(ValueError):
            self.ack('--reviewed-diff-from', BRANCH)
        self.assertEqual(self.ack('--reviewed-diff-from', OLD), 0)
        self.state = app.load(app.HOME / 'state.json')
        self.assertTrue(self.state['reviews'][0]['comparison_limit'])
        self.assertEqual(self.current['checked_head'], NEW)
        self.assertFalse(self.current.get('comparison_limit'))
        self.publish.assert_not_called()


if __name__ == '__main__':
    unittest.main()
