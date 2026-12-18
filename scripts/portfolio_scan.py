"""Read github.com snapshots by immutable ID. Never execute code from a target."""
import hashlib
import json
import re
import subprocess
from datetime import datetime
from fnmatch import fnmatch
from pathlib import PurePosixPath
from urllib.parse import urlsplit, unquote
from zoneinfo import ZoneInfo

import audit_repo_readme as audit
import portfolio_patch as patch

META = '''id nameWithOwner isArchived isFork isPrivate isDisabled description homepageUrl
 repositoryTopics(first:50){nodes{topic{name}}}
 defaultBranchRef{name target{oid}}
 latestRelease{tagName tagCommit{oid} publishedAt isDraft isPrerelease}
 refs(refPrefix:"refs/tags/",first:1,orderBy:{field:TAG_COMMIT_DATE,direction:DESC}){nodes{name}}
'''


def api(path, payload=None):
    args = ['gh', 'api', '--hostname', 'github.com', path]
    if payload is not None:
        args += ['--input', '-']
    p = subprocess.run(args, input=json.dumps(payload) if payload else '', text=True,
                       capture_output=True, timeout=60)
    if p.returncode:
        raise RuntimeError('GitHub read failed for ' + path.split('?')[0])
    data = json.loads(p.stdout)
    if isinstance(data, dict) and data.get('errors'):
        raise RuntimeError('Incomplete GitHub response')
    return data


def gql(query, **kwargs):
    return api('graphql', dict(query=query, variables=kwargs))['data']


def inventory(config):
    query = '''query($owner:String!, $cursor:String){viewer{login}
      repositoryOwner(login:$owner){id login repositories(first:50, after:$cursor,
        ownerAffiliations:[OWNER], privacy:PUBLIC){pageInfo{hasNextPage endCursor}
        nodes{''' + META + '}}}}'
    nodes = {}
    for owner, identity in config['owners'].items():
        cursor = None
        while True:
            page = gql(query, owner=owner, cursor=cursor)
            obj = page['repositoryOwner']
            if (not obj or obj['id'] != identity or obj['login'] != owner or
                    page['viewer']['login'] != config['account']):
                raise RuntimeError('Account or owner changed. Verify configuration.')
            batch = obj['repositories']
            for item in batch['nodes']:
                if (item['isPrivate'] or item['nameWithOwner'].split('/')[0] != owner
                        or item['id'] in nodes):
                    raise RuntimeError('Unstable inventory. Retry later.')
                nodes[item['id']] = item
            if not batch['pageInfo']['hasNextPage']:
                break
            cursor = batch['pageInfo']['endCursor']
    for slug in config.get('private', []):
        owner, name = slug.split('/')
        if owner not in config['owners']:
            raise ValueError('Private owner is outside the configured set')
        data = gql('query($o:String!,$n:String!){repository(owner:$o,name:$n){'+META+'}}', o=owner, n=name)['repository']
        if not data or not data['isPrivate'] or data['nameWithOwner'] != slug:
            raise RuntimeError('Private selection changed visibility or owner')
        nodes[data['id']] = data
    return nodes


def classify(item, config):
    slug = item['nameWithOwner']
    owner, name = slug.split('/')
    if item['isPrivate']:
        return 'private'
    if item['isArchived'] or item['isDisabled'] or slug in config.get('history', []):
        return 'history'
    if item['isFork']:
        return 'fork'
    if name.lower() == owner.lower():
        return 'profile'
    if name == '.github':
        return 'directory'
    return 'planned' if slug in config.get('planned', []) else 'project'


def documents(item, row):
    sha, kind = row['head'], row['kind']
    directory = 'profile/' if kind == 'directory' else ''
    tree = gql('''query($id:ID!,$expr:String!){node(id:$id){...on Repository{
            object(expression:$expr){...on Tree{entries{name mode oid type}}}}}}''',
            id=item['id'], expr=sha+':'+directory)['node']['object']
    if tree is None:
        raise ValueError('Missing default documentation folder')
    entries = tree['entries']
    if len(entries) >= 1000:
        raise ValueError('Large root tree needs review')
    names = {}
    for entry in entries:
        name = entry['name']
        if name == 'CITATION.cff' or (name.startswith('README') and name.endswith('.md')):
            if (entry['mode'] != 33188 or (name!='CITATION.cff' and not patch._README.fullmatch(name))
                    or name.casefold() in {s.casefold() for s in names}):
                raise ValueError('Review unusual README variant or file type')
            names[name] = entry['oid']
    if len(names)>16:
        raise ValueError('Many documentation variants. Review manually.')
    if not names:
        return {}, entries
    query = 'query($id:ID!){node(id:$id){...on Repository{'+ ' '.join(
        'f%d:object(oid:"%s"){...on Blob{oid text byteSize isTruncated}}' % (i, oid)
        for i, oid in enumerate(names.values()))+'}}}'
    data = gql(query, id=item['id'])['node']
    files = {}
    for i, (name, oid) in enumerate(names.items()):
        blob = data['f'+str(i)]
        if not blob or blob['isTruncated'] or blob['text'] is None or blob['byteSize']>524288:
            raise ValueError('Large or unreadable documentation blob')
        raw = blob['text'].encode()
        if hashlib.sha1(b'blob '+str(len(raw)).encode()+bytes([0])+raw).hexdigest() != oid:
            raise ValueError('Document digest differs from the requested object')
        files[name] = blob['text']
    return files, entries


class ComparisonLimit(ValueError):
    """The history is linear, but the list of changed files may be incomplete."""


def differences(slug, old, new):
    if not old or old == new:
        return []
    if not all(re.fullmatch('[0-9a-f]{40}', sha) for sha in (old, new)):
        raise ValueError('Missing comparison identity')
    d = api(f'repos/{slug}/compare/{old}...{new}')
    if d.get('status') != 'ahead' or not isinstance(d.get('files'), list):
        raise ValueError('Incomplete comparison or changed commit ancestry')
    if len(d['files']) >= 300:
        if (d.get('merge_base_commit') or {}).get('sha') != old:
            raise ValueError('Missing comparison ancestry evidence')
        raise ComparisonLimit('Review the full diff locally. GitHub returned 300 or more files.')
    return sorted({f[k] for f in d['files'] for k in ('filename','previous_filename') if k in f})


def impact(paths, binding):
    groups, media = set(), []
    affected = []
    for path in paths:
        name = path.lower()
        if re.search(r'(^|/)(tests?|fixtures|__tests__)/|(^|/)test_|[._]test[.]', name):
            continue
        if re.search(r'(^|/)(readme[^/]*[.]md|citation.cff|changelog.md|version|license)$', name):
            groups.add('documentation')
        elif name.endswith(('.png','.svg','.jpg','.webp','.mp4','.srt','.vtt','.gif')):
            media.append(path)
        elif re.search(r'(^|/)(screens?|webviews?|views?|ui|gui|renderer)/|[.](tsx|css|vue|html)$', name):
            groups.add('interface')
            affected.append(path)
        elif re.search(r'(^|/)(bin|commands?|cli)/|cli[.]|package[.]json|^scripts/',name):
            groups.add('commands')
            affected.append(path)
        elif name.startswith(('.github/', 'docs/')) or name.endswith(('.md','.txt','.lock')):
            continue
        else:
            groups.add('implementation')
            affected.append(path)
    if media:
        groups.add('assets')
    for shot in binding.get('shots', []):
        if any(fnmatch(p, g) for g in shot.get('paths', []) for p in affected):
            media.append(f"{shot['start']}–{shot['end']}s · {shot['title']}")
    if 'interface' in groups:
        media.extend(binding.get('images', []) or ['Review the interface capture'])
    return sorted(groups), list(dict.fromkeys(media))


def inspect_docs(files, entries, row):
    notes, videos, pages = row['notes'], set(), {}
    roots = {e['name'] for e in entries}
    if 'README.md' not in files:
        notes.append('Prepare a first command and expected output in README.md')
    for name, body in files.items():
        if name == 'CITATION.cff':
            continue
        clean = audit.visible(body)
        refs = list(audit.links(clean, audit.reference_links(clean)))
        vids = {v for link, image, _ in refs if not image for v in audit.VIDEO.findall(link)}
        videos.update(vids)
        anchors, _ = audit.headings(clean)
        nav = set()
        for link, img, _ in refs:
            url = urlsplit(link)
            if url.scheme or url.netloc:
                continue
            path = PurePosixPath(unquote(url.path).lstrip('/'))
            if path.parts and path.parts[0] not in roots and row['kind']!='directory':
                notes.append(f'{name} · check local target {path.parts[0]}')
            if not img and str(path) in files:
                nav.add(str(path))
            if not url.path and url.fragment and unquote(url.fragment) not in anchors:
                notes.append(f'{name} · check #{url.fragment}')
        if not audit.is_redirect(name, body, nav):
            pages[name] = (nav, vids)
    if 'README.md' in pages:
        for name, (nav, vids) in pages.items():
            expected = set(pages)-{name} if name=='README.md' else {'README.md'}
            if expected-nav or vids != pages['README.md'][1]:
                notes.append(f'{name} · check translations and movie links')
    row['videos'] = sorted(videos)
    row['pages'] = sorted(pages)
    row['notes'] = list(dict.fromkeys(notes))


def changes_for(item, row, files, config):
    release = item.get('latestRelease')
    if not release or release['isDraft'] or release['isPrerelease']:
        return {}
    tag, slug = row['release'], row['slug']
    if not release.get('publishedAt') or not (release.get('tagCommit') or {}).get('oid'):
        raise ValueError('Missing stable release evidence')
    zone = config.get('dates',{}).get(slug, config.get('timezone','UTC'))
    date = datetime.fromisoformat(release['publishedAt']).astimezone(ZoneInfo(zone)).date().isoformat()
    row['release_date'] = date
    if 'CITATION.cff' not in files:
        row['notes'].append('No existing citation file. Consider adding one.')
        return {}
    text = files['CITATION.cff']
    version = re.search(r'''(?m)^version:\s*['"]?([^\s'"]+)''', text)
    if not patch._TAG.fullmatch(tag) or not version:
        if not version or version[1] != re.sub(r'^v(?=\d)','',tag):
            row['notes'].append('Confirm the release line and citation version')
        return {}
    if slug in config.get('manual', []):
        if version[1] != tag.lstrip('vV'):
            row['notes'].append('Manual release policy · review version')
        return {}
    if not re.search(r'(?m)^repository-code:',text):
        row['notes'].append('Check citation repository identity')
        return {}
    return patch.prepare(files, slug, tag, date)
