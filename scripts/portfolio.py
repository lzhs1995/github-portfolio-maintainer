#!/usr/bin/env python3
"""Local portfolio controller. Only explicit sync or an opted-in daily tick may open PRs."""
import argparse
import difflib
import fcntl
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import tomllib
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import portfolio_scan as scan
import portfolio_report
import portfolio_pr
import templates

ROOT = Path(__file__).resolve().parents[1]
NAME = 'github-portfolio-maintainer'
CONF = Path.home()/'.config'/NAME
HOME = Path.home()/'.local/state'/NAME
VERSION = (ROOT/'VERSION').read_text().strip()


def load(path):
    return json.loads(path.read_bytes()) if path.exists() else {}


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.NamedTemporaryFile('w', dir=path.parent, delete=False, encoding='utf8') as f:
        f.write(value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2))
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)


def config():
    cfg = {}
    for key in ('automation','repositories','exceptions'):
        file = CONF/(key+'.toml')
        if file.exists():
            if file.is_symlink() or file.stat().st_uid != os.getuid() or file.stat().st_mode & 0o022:
                raise ValueError('Check ownership and permissions of '+str(file))
            part = tomllib.loads(file.read_text())
            if part.keys() & cfg.keys():
                raise ValueError('Duplicate configuration fields')
            cfg.update(part)
    if not cfg.get('account') or not cfg.get('owners'):
        raise ValueError('Configure account and owner IDs first. See docs/automation.md.')
    if cfg.get('open_pr') is True:
        for field in ('private','manual','history','planned'):
            value=cfg.get(field)
            if type(value) is not list or any(not valid_slug(slug) for slug in value):
                raise ValueError('Missing or invalid explicit scope list: '+field)
    return cfg


def valid_slug(value):
    return isinstance(value,str) and bool(scan.patch._SLUG.fullmatch(value)) and value.split('/')[1] not in ('.','..')


def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True).encode()).hexdigest()


def clock():
    return datetime.now(timezone.utc).replace(microsecond=0)


def due(now, cfg, state):
    last = state.get('complete_scan')
    batch = now.date().isoformat() if now.hour >= cfg.get('hour',9) else None
    if batch and batch != state.get('last_batch') and cfg.get('open_pr') is True:
        return 'sync'
    if not last or now.replace(minute=0, second=0, microsecond=0)-datetime.fromisoformat(last).replace(minute=0, second=0, microsecond=0) >= timedelta(hours=cfg.get('period_hours',4)):
        return 'scan'
    return 'skip'


def pr_status(slug, receipt):
    number = receipt['number']
    if type(number)!=int or receipt['url'] != f'https://github.com/{slug}/pull/{number}':
        raise ValueError('PR identity needs review')
    pr = scan.gql('''query($owner:String!,$name:String!,$n:Int!){repository(owner:$owner,name:$name){
       pullRequest(number:$n){state headRefOid commits(last:1){nodes{commit{statusCheckRollup{state}}}}}}}''',
       owner=slug.split('/')[0],name=slug.split('/')[1],n=number)['repository']['pullRequest']
    if pr['headRefOid'] != receipt['head']:
        raise ValueError('The maintenance branch changed outside this tool')
    roll = pr['commits']['nodes'][0]['commit']['statusCheckRollup']
    return dict(receipt, state=pr['state'], ci=roll['state'] if roll else 'NO_CHECKS')


def make_row(item,cfg):
    ref = item['defaultBranchRef'] or {}
    rel = item.get('latestRelease') or {}
    return dict(slug=item['nameWithOwner'], kind=scan.classify(item,cfg), checked=clock().isoformat(),
                head=(ref.get('target') or {}).get('oid',''),branch=ref.get('name',''),
                release=rel.get('tagName',''),notes=[],impact=[],media=[],changes=[],status='INDEX')


def inspect(item, old, row, cfg, baseline, binding, *, preview=True):
    kind, slug = row['kind'], row['slug']
    if kind in ('fork','history'):
        return {}
    if not row['head']:
        row.update(notes=['Empty repository · prepare an example'],status='REVIEW')
        return {}
    if not scan.patch._SLUG.fullmatch(slug) or slug.split('/')[1] in ('.','..'):
        raise ValueError('Invalid repository name')
    files, entries = scan.documents(item,row)
    if kind=='planned':
        if any(e['name'] not in ('README.md','LICENSE','.gitignore') for e in entries):
            row.update(notes=['New content · reconsider planned status'],status='REVIEW')
        return {}
    scan.inspect_docs(files,entries,row)
    previous = old.get('checked_head') or baseline.get('heads',{}).get(slug)
    row['diff_from'] = previous
    # Only comparison-based reminders may be cleared by a human review. Keep
    # document, metadata, citation and scope findings independent of that choice.
    reminders = []
    try:
        changed = scan.differences(slug,previous,row['head'])
    except scan.ComparisonLimit as exc:
        row['comparison_limit'] = True
        reminders.append(str(exc))
        changed = []
    row['impact'],row['media'] = scan.impact(changed,binding)
    if row['media']:
        reminders.append('Check the affected visuals. Timestamps are review suggestions.')
    if not previous and kind=='project':
        reminders.append('New project · confirm the first command, example and profile entry')
    if old.get('slug',slug)!=slug:
        row['notes'].append('Renamed · review inbound links from '+old['slug'])
    if kind in ('project','directory') and binding.get('videos'):
        removed=set(binding['videos'])-set(row['videos'])
        if removed:
            row['notes'].append('Review missing video links · '+', '.join(sorted(removed)))
    if kind=='profile':
        absent=set(baseline.get('videos',()))-set(row['videos'])
        if absent:
            row['notes'].append('Check missing profile video links · '+', '.join(sorted(absent)))
    if kind=='project':
        if not item['description'] or not item['repositoryTopics']['nodes']:
            row['notes'].append('Review the project description and topics')
        if 'commands' in row['impact']:
            reminders.append('Compare command examples with the changed interface')
        if 'interface' in row['impact']:
            reminders.append('Review UI labels against the current capture')
        if not set(row['videos']) <= set(baseline.get('videos',row['videos'])):
            row['notes'].append('Check the profile index for new video links')
        if not row['release'] and (item.get('refs') or {}).get('nodes') and not old.get('checked_head'):
            reminders.append('Tags present · verify distribution channel separately')
    changes = {}
    if kind=='project' and 'README.md' in files:
        try:
            changes = scan.changes_for(item,row,files,cfg)
        except ValueError as err:
            row['notes'].append('Manual citation review · '+str(err)[:175])
    if kind == 'project' and reminders and not row['notes'] and (not changes or row.get('comparison_limit')) and not row.get('scope_hold'):
        row['reviewable'] = True
    row['notes'].extend(reminders)
    if changes:
        row['changes']=sorted(changes)
        row['patch']=digest(changes)
    if changes and preview:
        save(HOME/'patches'/(digest(item['id'])+'.diff'),''.join(''.join(difflib.unified_diff(
            files[k].splitlines(True), changes[k].splitlines(True), fromfile='a/'+k, tofile='b/'+k))
            for k in sorted(changes)))
    row['status']='READY' if changes else 'REVIEW' if row['notes'] else 'OK'
    if row.get('comparison_limit'):
        row['status'] = 'REVIEW'
    return changes


def record(state):
    save(HOME/'state.json',state)
    save(HOME/'dashboard/index.html',portfolio_report.render(state))


def guard_scope(key, old, row, cfg, previous_id):
    """Require a fresh acknowledgement for this ID, name and eligibility transition."""
    slug = row['slug']
    restricted = row['kind'] != 'project' or slug in cfg.get('manual', [])
    row['restricted'] = restricted
    if restricted:
        return
    changed = (previous_id is not None and previous_id != key) or (old and (
        old.get('missing') or old.get('slug') != slug or old.get('kind') != row['kind']
        or old.get('restricted', old.get('kind') != 'project') != restricted))
    hold = old.get('scope_hold')
    if changed or (hold and not re.fullmatch(re.escape(slug) + '@[0-9a-f]{32}', hold)):
        row['scope_hold'] = slug + '@' + secrets.token_hex(16)
    elif hold and cfg.get('confirmed', {}).get(key) != hold:
        row['scope_hold'] = hold


def signature(item, cfg, binding, baseline, now):
    original = baseline.get('heads', {}).get(item['nameWithOwner'])
    return digest([VERSION, item, cfg, binding, original, baseline.get('videos'), now.strftime('%Y-%m')])


def acknowledge(cfg, state, slug, head, reviewed_from):
    """Advance only the exact local review the operator just confirmed."""
    if not valid_slug(slug) or not re.fullmatch('[0-9a-f]{40}', head):
        raise ValueError('Specify one owner/repository and its full reviewed commit SHA')
    key = state.get('name_owners', {}).get(slug.casefold())
    old = state.get('repos', {}).get(key, {})
    pr = old.get('pr')
    limited = bool(old.get('comparison_limit'))
    open_pr = bool(pr and pr.get('state') == 'OPEN')
    if (old.get('slug') != slug or old.get('head') != head
            or old.get('status') != ('PR' if limited and open_pr else 'REVIEW')
            or not old.get('reviewable') or old.get('kind') != 'project'
            or old.get('missing') or old.get('scope_hold')
            or (not limited and (old.get('changes') or old.get('patch') or open_pr))
            or (pr and pr.get('state') not in ('OPEN', 'CLOSED', 'MERGED'))):
        raise ValueError('No matching reviewable project at this commit. Check the plan and scan again.')
    if old.get('comparison_limit'):
        if not reviewed_from or not re.fullmatch('[0-9a-f]{40}', reviewed_from) or reviewed_from != old['diff_from']:
            raise ValueError('Inspect the complete diff and supply --reviewed-diff-from with its base SHA')
    elif reviewed_from is not None:
        raise ValueError('Unexpected full-diff confirmation')
    now = clock().astimezone(ZoneInfo(cfg.get('timezone','UTC')))
    item = scan.inventory(cfg).get(key)
    if not item or item['id'] != key or item['nameWithOwner'] != slug:
        raise ValueError('The reviewed repository is missing or changed identity')
    row = make_row(item, cfg)
    guard_scope(key, old, row, cfg, key)
    baseline = load(HOME/'baseline.json')
    binding = {} if 'replaced_baseline' in old else load(HOME/'media-bindings.json').get(slug, {})
    if (not row['branch'] or row.get('scope_hold') or row['kind'] != 'project'
            or row['head'] != head or row['branch'] != old.get('branch')
            or signature(item, cfg, binding, baseline, now) != old.get('signature')):
        raise ValueError('Repository or review inputs changed. Scan and review again.')
    if pr and pr_status(slug, pr)['state'] != pr['state']:
        raise ValueError('Maintenance PR changed. Scan and review again.')
    changes = inspect(item, old, row, cfg, {} if 'replaced_baseline' in old else baseline,
                      binding, preview=False)
    if open_pr and pr['tag'] != row['release']:
        row['notes'].append('A newer release is available')
    fields = ('notes', 'impact', 'media', 'diff_from', 'comparison_limit', 'changes', 'patch')
    if ((changes and not limited) or not row.get('reviewable') or any(row.get(k) != old.get(k) for k in fields)
            or config() != cfg or scan.inventory(cfg).get(key) != item):
        raise ValueError('Findings changed. Scan and review again.')
    state.setdefault('reviews', []).append(dict(id=key, slug=slug, account=cfg['account'],
        branch=row['branch'], head=head, reviewed_at=now.isoformat(),
        **{k: row[k] for k in fields if k in row}))
    # A full comparison acknowledges only the diff. Keep outstanding work visible.
    keep = ['A newer release is available'] if open_pr and pr['tag'] != row['release'] else []
    old.update(status='PR' if open_pr else 'READY' if changes else 'OK',
               checked_head=head, checked=now.isoformat(), diff_from=head,
               notes=keep, media=[], impact=[])
    old.pop('signature', None)
    old.pop('reviewable', None)
    old.pop('comparison_limit', None)
    record(state)
    print('Reviewed', slug, head)
    return 0


def run(cfg, state, sync=False, only=None, full=False, credit=False):
    if only is not None and not valid_slug(only):
        raise ValueError('Specify a nonempty owner/repository')
    now = clock().astimezone(ZoneInfo(cfg.get('timezone','UTC')))
    baseline, media = load(HOME/'baseline.json'),load(HOME/'media-bindings.json')
    repos=state.setdefault('repos',{})
    state.update(checked=now.isoformat(),errors=[],version=VERSION)
    try:
        nodes = scan.inventory(cfg)
    except Exception as exc:
        state['errors'] = ['Inventory unavailable. Prior results retained. '+str(exc)[:160]]
        record(state)
        raise
    # Remember names across renames. Capture the old index before processing any
    # row so that a rename and a same-name replacement are order independent.
    names = state.setdefault('name_owners', {})
    for key, prior in repos.items():
        names.setdefault(prior['slug'].casefold(), key)
    previous_names = names.copy()
    for key in repos.keys() - nodes.keys():
        repos[key]['missing'] = True
        state['errors'].append('No longer in scope · '+repos[key]['slug'])
    seen=0
    for key,item in nodes.items():
        slug=item['nameWithOwner']
        if only is not None and only!=slug:
            if repos.get(key,{}).get('status')=='ERROR':
                state['errors'].append(slug+' · earlier error, outside this check')
            continue
        seen+=1
        old = repos.get(key,{})
        row=make_row(item,cfg)
        previous_id = previous_names.get(slug.casefold())
        names[slug.casefold()] = key
        guard_scope(key, old, row, cfg, previous_id)
        # A replacement must not inherit another repository's comparison commit
        # or media. Resume the binding only after the local baseline is updated.
        original = baseline.get('heads', {}).get(slug)
        if previous_id not in (None, key) or ('replaced_baseline' in old and old['replaced_baseline'] == original):
            row['replaced_baseline'] = original
        review_base = {} if 'replaced_baseline' in row else baseline
        binding = {} if 'replaced_baseline' in row else media.get(slug, {})
        current_signature = signature(item, cfg, binding, baseline, now)
        pr=old.get('pr')
        same = old.get('signature')==current_signature and old.get('status')!='ERROR'
        if (same and not full and not pr and not old.get('missing')
                and old.get('scope_hold') == row.get('scope_hold') and not (sync and old.get('changes'))):
            continue
        restricted = row['restricted']
        if pr:
            row['pr']=pr
            row['submitted']=old.get('submitted')
        try:
            if pr and row['kind']=='project':
                pr=row['pr']=pr_status(slug,pr)
            changes = inspect(item,old,row,cfg,review_base,binding)
            row['signature']=current_signature
            if row.get('scope_hold'):
                row['status']='REVIEW'
                row['notes'].append('Verify repository ID and scope before adding to [confirmed] · '
                                    + json.dumps(key) + ' = ' + json.dumps(row['scope_hold']))
            if changes and sync and not row.get('comparison_limit'):
                if cfg.get('open_pr') is not True or row['kind']!='project':
                    raise RuntimeError('PR writes disabled')
                if row.get('scope_hold') or restricted:
                    raise RuntimeError('Ownership, name or scope changed. Review first.')
                if pr and pr['tag']==row['release'] and pr['state']!='OPEN':
                    row.update(status='REVIEW',notes=row['notes']+['Closed PR · no resubmission'])
                elif not (pr and pr['state']=='OPEN' and pr['tag']==row['release'] and old.get('submitted')==row['patch']):
                    out=portfolio_pr.publish(slug,key,row['branch'],row['head'],row['release'],changes,pr,expected_actor=cfg['account'],
                                             published=item['latestRelease']['publishedAt'], credit=credit)
                    row.update(pr=out,submitted=row['patch'],status='PR')
                    repos[key]=row
                    save(HOME/'state.json',state)
                    pr=row['pr']=pr_status(slug,out)
            if pr and pr.get('state')=='OPEN':
                row['status']='PR'
                row.setdefault('submitted',old.get('submitted'))
                if pr['tag']!=row['release']:
                    row['notes'].append('A newer release is available')
            if row['status']=='OK':
                row['checked_head']=row['head']
            else:
                row['checked_head']=old.get('checked_head') or review_base.get('heads',{}).get(slug)
        except Exception as exc:
            row.update(status='ERROR',checked_head=old.get('checked_head') or review_base.get('heads',{}).get(slug),notes=row['notes']+[str(exc)[:240]])
            state['errors'].append(slug+' · '+str(exc)[:200])
        repos[key]=row
        print(row['status'],slug,row['release'],row['notes'][:2],flush=True)
    if only is not None and not seen:
        raise ValueError('No matching repository in the current inventory')
    if only is None:
        state['complete_scan']=now.isoformat()
        if sync:
            state['last_batch']=now.date().isoformat()
    record(state)
    return int(bool(state['errors']))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version',action='version',version=VERSION)
    options=parser.add_subparsers(dest='cmd',required=True)
    for cmd in ('status','plan','report','doctor','tick','rollback'):
        options.add_parser(cmd)
    for cmd in ('init','check'):
        sub=options.add_parser(cmd)
        sub.add_argument('path',nargs='?',type=Path,default=Path.cwd())
        if cmd=='init':
            sub.add_argument('--out',type=Path)
            sub.add_argument('--scope',choices=['auto',*templates.MODULES],default='auto')
        else:
            sub.add_argument('--full',action='store_true')
    ack = options.add_parser('ack', help='Record local human review of one exact project commit', allow_abbrev=False)
    ack.add_argument('--repo', required=True)
    ack.add_argument('--head', required=True)
    ack.add_argument('--reviewed-diff-from', help='Confirm full local diff review from this base after a comparison limit')
    for cmd in ('scan','sync'):
        sub=options.add_parser(cmd)
        sub.add_argument('--repo')
        sub.add_argument('--full',action='store_true')
        if cmd=='sync':
            sub.add_argument('--open-pr',action='store_true',required=True)
    a=parser.parse_args()
    os.umask(0o077)
    if a.cmd=='init':
        selection=templates.choose(a.path.resolve(),a.scope)
        out=a.out or HOME/'drafts'/clock().strftime('%Y%m%dT%H%M%SZ')
        templates.stage_files(a.path.resolve(),selection,out)
        print(out,selection['modules'])
        return 0
    if a.cmd=='check':
        flags=['--full'] if a.full else []
        rc=subprocess.call([sys.executable,'-B',ROOT/'scripts/audit_repo_readme.py',*flags,a.path])
        if (a.path/'CITATION.cff').exists():
            rc=max(rc,subprocess.call([sys.executable,'-B',ROOT/'scripts/check_cite.py','--json',a.path]))
        return rc
    HOME.mkdir(mode=0o700,parents=True,exist_ok=True)
    if a.cmd=='rollback':
        import portfolio_install
        portfolio_install.rollback(ROOT,HOME/'install')
        return 0
    statefile=HOME/'state.json'
    page=HOME/'dashboard/index.html'
    if a.cmd=='report':
        if not page.exists():
            raise ValueError('Run scan first')
        print(page)
        if sys.platform=='darwin':
            subprocess.run(['open',str(page)],check=True)
        return 0
    if a.cmd in ('status','plan'):
        state=load(statefile)
        print('Last observation',state.get('checked','never'),page)
        for k,r in state.get('repos',{}).items():
            if a.cmd=='status' or r.get('notes') or r.get('changes'):
                print(r['status'],r['slug'],r.get('release',''),(r.get('pr') or {}).get('url',''))
                if a.cmd=='plan':
                    if r.get('reviewable') and (r['status']=='REVIEW' or (r['status']=='PR' and r.get('comparison_limit'))):
                        print('Review HEAD', r['head'], 'from', r['diff_from'] or 'first submission')
                    if r.get('changes'):
                        print(HOME/'patches'/(digest(k)+'.diff'))
                    print(*r.get('notes',[]),sep='\n')
        return int(bool(state.get('errors')))
    cfg=config()
    if a.cmd=='doctor':
        if scan.api('user')['login']!=cfg['account']:
            raise ValueError('Unexpected GitHub account')
        print('Version',VERSION, 'Python',sys.version.split()[0],'Owners',list(cfg['owners']),
              'PR',cfg.get('open_pr'), 'Last tick',load(statefile).get('tick','never'))
        return subprocess.call([sys.executable,'-B',ROOT/'scripts/templates.py','--test'])
    with (HOME/'scan.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        state=load(statefile)
        cmd=a.cmd
        if cmd=='ack':
            return acknowledge(config(), state, a.repo, a.head, a.reviewed_diff_from)
        if cmd=='tick':
            now=clock().astimezone(ZoneInfo(cfg.get('timezone','UTC')))
            cmd=due(now,cfg,state)
            state['tick']=now.isoformat()
            save(statefile,state)
            if cmd=='skip':
                return 0
        return run(cfg,state,cmd=='sync',getattr(a,'repo',None),getattr(a,'full',False))


if __name__=='__main__':
    try:
        sys.exit(main())
    except (ValueError,RuntimeError,OSError,KeyError,subprocess.SubprocessError) as e:
        sys.exit(f'Portfolio check stopped · {e}')
