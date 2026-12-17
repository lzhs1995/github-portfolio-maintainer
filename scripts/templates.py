#!/usr/bin/env python3
"""Select portfolio materials locally. Copy editable sources only with --out."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / 'assets/templates'
EXAMPLE = ROOT / 'assets/example'
MODULES = {d.name[3:]:d for d in sorted(T.iterdir()) if d.is_dir()}


def choose(repo, scope='auto', stage='auto', interface='auto'):
    if not repo.is_dir():
        raise ValueError('Use an existing local project directory')
    leaves = {p.name for p in repo.iterdir() if p.is_file() and not p.is_symlink()}
    pages = sorted(s for s in leaves if s.lower().startswith('readme') and s.endswith('.md'))
    primary = (repo/'README.md').read_text() if 'README.md' in pages else ''
    has_release_files = bool(leaves & {'CITATION.cff','CHANGELOG.md'})
    if stage=='auto':
        complete = {'CITATION.cff','CHANGELOG.md'} <= leaves and all(
            re.search('(?im)^## +(?:'+name+') *$',primary) for name in
            ('Features|功能|特性','Architecture|架构|架構','Related projects|相关项目|相關專案|相關項目'))
        stage = 'full' if complete else 'first'
    if scope!='auto' and scope!='project':
        modules = [scope]
    else:
        modules = ['project']
        if interface=='auto' and stage=='full':
            if re.search('(?i)desktop app|graphical interface|桌面應用|桌面应用',primary):
                interface='gui'
            elif re.search(r'(?im)^(?:```|~~~)(bash|sh|shell|console|zsh|powershell) *$', primary):
                interface='cli'
        if interface in ('gui','cli'):
            modules.append(interface)
        if stage=='full':
            modules += ['architecture','comparison']
        if re.search(r'(?i)youtube[.]com/watch|youtu[.]be/|[.](mp4|webm)\b',primary):
            modules.append('video')
        if stage=='full' or has_release_files:
            modules.append('release')
    selected=[]
    for item in modules:
        for f in sorted(MODULES[item].iterdir()):
            if item=='project' and (stage=='first')!=f.name.startswith('first.'):
                continue
            selected.append(str(f.relative_to(T)))
    return dict(scope=scope,stage=stage if 'project' in modules else None,modules=modules,
                existing_pages=pages,files=selected,
                note='Local draft selection. Confirm content, project status, visibility and authorization.')


def stage_files(repo, plan, out):
    out=out.absolute()
    if out.exists() or out.is_symlink() or out.resolve().is_relative_to(repo.resolve()) or out.resolve().is_relative_to(ROOT):
        raise ValueError('Choose a new, separate staging directory outside both project and skill')
    out.mkdir(parents=True,exist_ok=False)
    for name in plan['files']:
        src=T/name
        if not src.resolve().is_relative_to(T) or src.is_symlink() or not src.is_file():
            raise ValueError('Unexpected source '+name)
        dst=out/name
        dst.parent.mkdir(exist_ok=True)
        with src.open('rb') as source, dst.open('xb') as target:
            shutil.copyfileobj(source,target)
    plan['output']=str(out)


def test():
    if not __debug__:
        raise ValueError('Checks require Python assertions enabled')
    def run(script,*args):
        cmd=[sys.executable,'-B',script,*args]
        p=subprocess.run(cmd,cwd=EXAMPLE,capture_output=True,text=True,timeout=90,
            env=dict(os.environ,GIT_CEILING_DIRECTORIES=str(EXAMPLE.parent),GIT_OPTIONAL_LOCKS='0'))
        if p.returncode:
            raise ValueError(p.stdout+p.stderr)
        return p.stdout.strip()
    value=run('mean.py')
    assert value=='N=4 mean=5' and run('check.py')=='PASS '+value
    full=json.loads(run(ROOT/'scripts/audit_repo_readme.py','--full','.'))
    cite=json.loads(run(ROOT/'scripts/check_cite.py','--json','--no-release','.'))
    assert full['status']=='PASS' and full['full'] and cite['passed']
    pages=full['results'][0]['pages']
    assert set(pages)=={'README.md','README.zh-TW.md'}
    assert all(p['images']==4 and len(p['sections'])==6 for p in pages.values())
    assert all(row['citation_anchor'] for row in cite['results'][0]['readmes'])
    assert cite['results'][0]['release']['status']=='NO_RELEASE'
    assert set(MODULES)==set('profile project gui cli architecture comparison video release'.split())
    assert choose(EXAMPLE)['modules']==['project','cli','architecture','comparison','release']
    for module in set(MODULES)-{'project'}:
        assert choose(EXAMPLE,module)['modules']==[module]
    images=sorted((EXAMPLE/'assets').glob('*.svg'))
    assert len(images)==4
    for image in images+list(T.rglob('*.svg')):
        doc=ET.parse(image).getroot()
        assert int(doc.get('width'))>0 and int(doc.get('height'))>0
    for page in [ROOT/'SKILL.md',ROOT/'references/templates.md']:
        for link in re.findall(r'[(]((?:[.][.]/|assets/|references/|[a-z-]+[.]md)[^)]*)[)]',page.read_text()):
            f=(page.parent/link).resolve()
            assert f.is_relative_to(ROOT) and f.is_file(),link
    return dict(status='PASS',output=value,full=full['status'],languages=sorted(pages),
        images=len(images),modules=list(MODULES),citations=cite['results'][0]['status'],
        scope='Local synthetic example. No live metadata, rendering or publication checks.')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',nargs='?',type=Path,default=Path.cwd())
    p.add_argument('--scope',choices=['auto',*MODULES],default='auto')
    p.add_argument('--stage',choices=['auto','first','full'],default='auto')
    p.add_argument('--interface',choices=['auto','gui','cli','none'],default='auto')
    p.add_argument('--out',type=Path,help='fresh draft directory outside the project and skill')
    p.add_argument('--test',action='store_true',help='exercise the included bilingual project and selector')
    a=p.parse_args()
    if a.test and a.out:
        p.error('--test has no output directory')
    try:
        result=test() if a.test else choose(a.repo,a.scope,a.stage,a.interface)
        if a.out:
            stage_files(a.repo,result,a.out)
    except (ValueError,OSError,subprocess.SubprocessError,ET.ParseError) as exc:
        p.error(str(exc))
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
