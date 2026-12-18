"""Open or refresh an authorized release documentation PR on github.com.

Call publish with UTF-8 text from portfolio_patch.prepare, computed on base_sha.
Keep its return value privately for the next run. A matching closed PR suppresses
another submission for its tag. A partially completed write needs manual review.
There is no CLI entry point, merge operation, force update or automatic retry.
"""
import base64
from hashlib import sha1
import json
import re
import subprocess
import warnings
from urllib.parse import quote, urlencode

if __package__:
    from .portfolio_patch import _README, _SLUG, _TAG
else:
    from portfolio_patch import _README, _SLUG, _TAG

_PREFIX = 'portfolio-maintainer/release-'
_TITLE = 'Refresh release information in the project documentation'
_LEGACY_BODY = ('Compare the release information and citations with the latest stable release. '
         'Review the diff and run the project checks before deciding whether to merge.\n\n'
         '<!-- github-portfolio-maintainer base={base} branch={branch} -->')
_BODY = _LEGACY_BODY.replace('\n\n<!--', '\n\nCheck any hand-written Changelog table in each README. '
                             'This proposal leaves those entries unchanged.\n\n<!--')
_CREATE_REF = '''mutation($input: CreateRefInput!) {
  createRef(input: $input) { ref { id } }
}'''
_COMMIT = '''mutation($input: CreateCommitOnBranchInput!) {
  createCommitOnBranch(input: $input) { commit { oid } }
}'''
_PULL = '''mutation($input: CreatePullRequestInput!) {
  createPullRequest(input: $input) { pullRequest { number } }
}'''


def _api(endpoint, payload=None):
    args = ['gh', 'api', '--hostname', 'github.com', endpoint]
    if payload is not None:
        args += ['--method', 'POST', '--input', '-']
    try:
        response = subprocess.run(args, input=json.dumps(payload) if payload is not None else '',
                                  capture_output=True, encoding='utf-8', timeout=45, check=True)
        data = json.loads(response.stdout)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise RuntimeError(f'GitHub request failed for {endpoint}. Inspect remote state before retrying.') from exc
    if not isinstance(data, (list, dict)) or isinstance(data, dict) and data.get('errors'):
        raise RuntimeError(f'GitHub rejected {endpoint}. Inspect remote state before retrying.')
    return data


def _mutate(query, **fields):
    return _api('graphql', {'query': query, 'variables': {'input': fields}})['data']


def _pages(endpoint, **params):
    page = 1
    while True:
        batch = _api(endpoint + '?' + urlencode(dict(params, per_page=100, page=page)))
        _require(isinstance(batch, list), 'Expected a list from GitHub')
        yield from batch
        if len(batch) < 100:
            return
        page += 1


def _require(ok, message):
    if not ok:
        raise RuntimeError(message)


def _oid(value):
    return isinstance(value, str) and bool(re.fullmatch('[a-f0-9]{40}', value))


def _blob(content):
    return sha1(f'blob {len(content)}\0'.encode() + content).hexdigest()


def _validate(slug, repo_id, base, sha, tag, changes, previous):
    if (not all(isinstance(x, str) and x for x in (slug, repo_id, base, tag)) or
            not _SLUG.fullmatch(slug) or slug.split('/')[1] in ('.', '..') or not _oid(sha) or
            not _TAG.fullmatch(tag) or base.startswith(_PREFIX) or
            not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_./-]*', base) or '..' in base or
            any(not part or part.startswith('.') or part.endswith(('.lock', '.')) for part in base.split('/'))):
        raise ValueError('Invalid repository, base branch, commit or stable tag')
    if (not isinstance(changes, dict) or not changes or
            any(not isinstance(k, str) or (k != 'CITATION.cff' and not _README.fullmatch(k))
                or not isinstance(v, str) or not v.strip() or '\0' in v for k, v in changes.items()) or
            len({k.casefold() for k in changes}) != len(changes)):
        raise ValueError('Expected nonempty changes to root README variants or CITATION.cff')
    if previous is not None:
        if (not isinstance(previous, dict) or type(previous.get('number')) is not int or previous['number'] < 1
                or previous.get('url') != f"https://github.com/{slug}/pull/{previous['number']}"
                or not _oid(previous.get('head')) or not isinstance(previous.get('tag'), str)
                or not _TAG.fullmatch(previous['tag'])):
            raise ValueError('Invalid previous PR receipt')


def _tree(root, sha):
    commit = _api(f'{root}/git/commits/{sha}')
    _require(commit['sha'] == sha and _oid(commit['tree']['sha']), 'Wrong commit')
    tree_id = commit['tree']['sha']
    tree = _api(f'{root}/git/trees/{tree_id}')
    _require(tree['sha'] == tree_id and tree['truncated'] is False, 'Incomplete root tree')
    entries = {e['path']: (e['mode'], e['type'], e['sha']) for e in tree['tree']}
    _require(len(entries) == len(tree['tree']), 'Ambiguous tree entries')
    return entries


def _guard_pulls(root, paths, own):
    found = False
    for pr in _pages(root + '/pulls', state='open'):
        number = pr['number']
        _require(type(number) is int and number > 0, 'Invalid PR number')
        if number == own:
            found = True
            continue
        _require(not pr['head']['ref'].startswith(_PREFIX), 'Another maintenance PR is open')
        endpoint = f'{root}/pulls/{number}'
        files = list(_pages(endpoint + '/files'))
        detail = _api(endpoint)
        _require(detail['changed_files'] == len(files) and detail['head']['sha'] == pr['head']['sha'],
                 f'Incomplete or changing diff for PR #{number}')
        for f in files:
            if f['filename'] in paths or f.get('previous_filename') in paths:
                raise RuntimeError(f'PR #{number} already touches the proposed files')
    _require(own is None or found, 'Managed PR no longer open')


def _publish(slug, repo_id, base, sha, tag, changes, previous, expected_actor, published, credit):
    root = 'repos/' + slug
    owner = slug.split('/')[0]
    actor = _api('user')['login']
    _require(not expected_actor or actor == expected_actor, 'Unexpected GitHub account')
    url = 'https://github.com/' + slug

    def write(operation, **fields):
        _require(_api('user')['login']==actor, 'GitHub account changed')
        return _mutate(operation, **fields)

    def verify():
        meta = _api(root)
        permissions = meta.get('permissions', {})
        _require(meta['full_name'] == slug and meta['node_id'] == repo_id and meta['owner']['login'] == owner
                 and meta['private'] is False and meta['visibility'] == 'public' and meta['fork'] is False
                 and meta['archived'] is False and not meta.get('disabled') and meta['default_branch'] == base,
                 'Repository identity, public status or default branch changed')
        _require(actor and (owner == actor or permissions.get('admin') is True or permissions.get('push') is True),
                 'Write access required')
        release = _api(root + '/releases/latest')
        _require(release['tag_name'] == tag and release['html_url'] == url + '/releases/tag/' + tag
                 and release['draft'] is False and release['prerelease'] is False and release['published_at']
                 and (not published or published==release['published_at']),
                 'Latest published stable release differs')
        target = _api(root + '/git/ref/tags/' + tag)
        _require(target['ref'] == 'refs/tags/' + tag and target['object']['type'] in ('commit', 'tag')
                 and _oid(target['object']['sha']), 'Tag does not exist on target')
        ref = _api(root + '/git/ref/heads/' + quote(base, safe='/'))
        _require(ref['ref'] == 'refs/heads/' + base and ref['object']['sha'] == sha
                 and ref['object']['type'] == 'commit',
                 'Default branch moved')
        return release['id'], target['object']['sha']

    def read_pr(number, head, original=None):
        pr = _api(f'{root}/pulls/{number}')
        branch = pr['head']['ref']
        _require(pr['number'] == number and pr['html_url'] == f'{url}/pull/{number}'
                 and pr['user']['login'] == actor and pr['base']['ref'] == base and branch.startswith(_PREFIX)
                 and _TAG.fullmatch(branch[len(_PREFIX):]) and pr['head']['sha'] == head
                 and all(pr[side]['repo']['node_id'] == repo_id for side in ('base','head')),
                 'PR ownership, repository, branch or known head changed')
        _require(pr['state'] in ('open', 'closed'), 'Unexpected PR state')
        if pr['state'] == 'open':
            if original is None:
                comparison = _api(f'{root}/compare/{sha}...{head}?per_page=1')
                original = comparison['merge_base_commit']['sha']
                _require(_oid(original) and comparison['base_commit']['sha'] == sha
                         and comparison['status'] == ('ahead' if original == sha else 'diverged'),
                         'Invalid PR merge base or comparison')
            pr['original_base'] = original
            # GitHub may return the original merge base for a PR behind main.
            # Only an independently verified common ancestor is acceptable.
            templates = (_BODY, _LEGACY_BODY) if previous and number == previous['number'] else (_BODY,)
            _require(pr['base']['sha'] in (sha, original) and pr['title'] == _TITLE
                     and pr['body'].replace('\r\n', '\n') in {
                         text.format(base=original, branch=branch) for text in templates}
                     and pr['draft'] is False and not pr.get('auto_merge') and pr.get('mergeable') is not False
                     and pr.get('mergeable_state') != 'dirty',
                     'PR has edits, conflicts, a different base, draft status or auto-merge')
        return pr

    def head_ref(branch, expected):
        ref = _api(root + '/git/ref/heads/' + branch)
        _require(ref['ref'] == 'refs/heads/' + branch and ref['object']['sha'] == expected
                 and ref['object']['type'] == 'commit' and ref['node_id'], 'Unexpected maintenance branch head')
        return ref['node_id']

    def receipt(pr, head):
        if pr.get('mergeable_state') == 'behind':
            warnings.warn('Maintenance PR is behind the default branch. Review branch update requirements.',
                          RuntimeWarning, stacklevel=3)
        return dict(url=pr['html_url'], number=pr['number'], head=head, tag=tag)

    stable = verify()
    original = sha
    branch, number, head = _PREFIX + tag, None, sha
    if previous:
        pr = read_pr(previous['number'], previous['head'])
        if pr['state'] == 'closed':
            if previous['tag'] == tag:
                return previous.copy()
        else:
            branch, number, head = pr['head']['ref'], pr['number'], previous['head']
            original = pr['original_base']
    # Add to the saved head only. Changes elsewhere on main stay off this branch.
    before = _tree(root, original)
    if original != sha:
        latest = _tree(root, sha)
        _require(all(latest.get(k) == before.get(k) for k in changes),
                 'Default branch changed the target files since this PR began')
    desired = before.copy()
    for path, content in changes.items():
        _require(before.get(path, ())[:2] == ('100644', 'blob'), f'Expected existing regular file {path}')
        desired[path] = ('100644', 'blob', _blob(content))
    if desired == before:
        raise ValueError('No changes from the default branch')
    current = before if not number else _tree(root, head)
    _require((current.keys() == before.keys() and all(current[k][:2] == before[k][:2] and
              (k in changes or current[k] == before[k]) for k in current)), 'Unexpected files on maintenance branch')
    if number:
        ref_id = head_ref(branch, head)
        if current == desired:
            _require(previous['tag'] == tag, 'Unchanged files do not establish a new tag')
            return receipt(pr, head)
    else:
        _require(not list(_pages(root + '/pulls', state='closed', head=owner + ':' + branch)),
                 'A PR for this branch was closed. Inspect before retrying.')
        refs = _api(root + '/git/matching-refs/heads/' + branch)
        _require(refs == [], 'Refusing to adopt an existing branch')

    def guard():
        _guard_pulls(root, changes, number)
        _require(verify() == stable and _api('user')['login'] == actor, 'Release or account changed')

    guard()
    if number:
        _require(read_pr(number, head, original)['state'] == 'open' and head_ref(branch, head) == ref_id,
                 'PR closed or branch changed')
    else:
        result = write(_CREATE_REF, repositoryId=repo_id, name='refs/heads/' + branch, oid=sha)
        ref_id = result['createRef']['ref']['id']
        guard()
        _require(head_ref(branch, sha) == ref_id, 'Branch creation could not be confirmed')

    additions = [{'path': k, 'contents': base64.b64encode(v).decode('ascii')}
                 for k, v in sorted(changes.items()) if current[k] != desired[k]]
    result = write(_COMMIT, branch={'id': ref_id}, expectedHeadOid=head,
                     message={'headline': f'docs: align release information with {tag}',
                              **({'body': 'Co-authored-by: Codex <noreply@openai.com>'} if credit else {})},
                     fileChanges={'additions': additions})
    updated = result['createCommitOnBranch']['commit']['oid']
    _require(_oid(updated) and head_ref(branch, updated) == ref_id and _tree(root, updated) == desired,
             'Published commit differs from the approved files')
    if not number:
        guard()
        _require(head_ref(branch, updated) == ref_id, 'Maintenance branch changed')
        result = write(_PULL, repositoryId=repo_id, headRefName=branch, baseRefName=base,
                         title=_TITLE, body=_BODY.format(base=sha, branch=branch))
        number = result['createPullRequest']['pullRequest']['number']
    _require(type(number) is int and number > 0, 'Invalid PR number')
    result = read_pr(number, updated, original)
    _require(result['state'] == 'open' and verify() == stable, 'PR readback failed. Review remote state.')
    return receipt(result, updated)


def publish(slug, repo_id, base_branch, base_sha, tag, changes, previous=None, *, expected_actor=None, published=None, credit=False):
    """Write a PR only when explicitly called. Skip empty prepare() results in the caller."""
    _validate(slug, repo_id, base_branch, base_sha, tag, changes, previous)
    encoded = {k: v.encode('utf-8') for k, v in changes.items()}
    try:
        return _publish(slug, repo_id, base_branch, base_sha, tag, encoded, previous, expected_actor, published, credit)
    except (KeyError, TypeError, IndexError, AttributeError) as exc:
        raise RuntimeError('Incomplete GitHub data. Review remote state before retrying.') from exc
