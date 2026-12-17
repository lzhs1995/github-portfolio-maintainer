"""Offline, read-only portfolio review. All interactive controls work locally."""
import base64
import hashlib
from html import escape
import re


_STATUS = {
    'ERROR': ('检查失败', 'Check failed'), 'PR': ('拉取请求', 'Pull request'),
    'REVIEW': ('待复核', 'On hold'), 'READY': ('已准备', 'Ready'),
    'INDEX': ('仅收录', 'Listed'), 'OK': ('已检查', 'Checked'),
}
_KIND = {
    'project': ('项目', 'Project'), 'profile': ('主页', 'Profile'),
    'directory': ('目录', 'Directory'), 'history': ('历史', 'History'),
    'fork': ('派生仓库', 'Fork'), 'planned': ('计划', 'Planned'),
    'private': ('私有', 'Private'),
}
_FILTERS = {
    'all': ('全部', 'All'), 'pr': ('待处理 PR', 'Open PRs'),
    'hold': ('待复核', 'On hold'), 'failed': ('失败', 'Failures'),
    'media': ('媒体', 'Media'), 'profile': ('主页与目录', 'Profiles'),
}
_REPO = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9-]{0,38}/[a-zA-Z0-9_.-]{1,100}')


def _text(value):
    return '' if value is None else str(value)


def _e(value):
    return escape(_text(value), quote=True)


def _bi(zh, en):
    return f'<span lang="zh-Hans">{_e(zh)}</span><span lang="en">{_e(en)}</span>'


def _items(seq):
    if not isinstance(seq, (list, tuple)):
        seq = [seq]
    return [_text(v) for v in seq if _text(v).strip()]


def _section(name, seq, css=''):
    items = _items(seq)
    if not items:
        return ''
    content = ''.join('<li>' + _e(s) + '</li>' for s in items)
    return f'<div class="group {css}"><h3>{_bi(*name)}</h3><ul>{content}</ul></div>'


def _pr_link(slug, pr):
    number = _text(pr.get('number'))
    target = f'https://github.com/{slug}/pull/{number}'
    if (_REPO.fullmatch(slug) and slug.split('/')[1] not in ('.', '..')
            and re.fullmatch('[1-9][0-9]{0,15}', number) and pr.get('url') == target):
        return (f'<a href="{_e(target)}" rel="noreferrer noopener" target="_blank">'
                f'PR #{number}<span aria-hidden="true"> ↗</span></a>')
    return _bi('PR 链接未核实', 'Unverified PR link')


def _commit(value):
    s = _text(value)
    return f'<code title="{_e(s)}">{_e(s[:12])}</code>' if re.fullmatch('[a-fA-F0-9]{40}', s) else _e(s)


def _card(row):
    slug = _text(row.get('slug'))
    kind = _text(row.get('kind'))
    status = _text(row.get('status'))
    if status not in _STATUS:
        status = 'REVIEW'
    pr = row.get('pr') if isinstance(row.get('pr'), dict) else {}
    pr_state = _text(pr.get('state')).upper()
    ci = _text(pr.get('ci'))
    failed = status == 'ERROR' or ci.upper() in {
        'FAILURE', 'FAILED', 'FAIL', 'ERROR', 'CANCELLED', 'CANCELED', 'TIMED_OUT', 'ACTION_REQUIRED'}
    pending = pr_state in ('OPEN', 'DRAFT') or (status == 'PR' and pr_state not in ('MERGED', 'CLOSED'))
    flags = ['all']
    if failed:
        flags.append('failed')
    if pending:
        flags.append('pr')
    if status == 'REVIEW':
        flags.append('hold')
    if _items(row.get('media')):
        flags.append('media')
    if kind in ('directory', 'profile'):
        flags.append('profile')
    label = _bi(*_KIND.get(kind, ('未分类', 'Unclassified')))
    title = _e(slug) or _bi('未命名仓库', 'Unnamed repository')
    badge = _bi(*_STATUS[status])
    info = []
    if row.get('release'):
        info.append(_bi('发布', 'Release') + ' <strong>' + _e(row['release']) + '</strong>')
    if row.get('head'):
        info.append('HEAD ' + _commit(row['head']))
    if row.get('checked'):
        info.append(_e(row['checked']))
    metadata = ''.join('<span>' + item + '</span>' for item in info)
    pull = ''
    if pr or status == 'PR':
        parts = [_pr_link(slug, pr)]
        if pr_state:
            parts.append(_e(pr_state))
        if pr.get('tag'):
            parts.append(_e(pr['tag']))
        if pr.get('head'):
            parts.append('HEAD ' + _commit(pr['head']))
        css = 'ci bad' if failed else 'ci'
        parts.append(f'<span class="{css}">CI ' + (_e(ci) or _bi('未报告', 'Not reported')) + '</span>')
        pull = '<div class="pull">' + ''.join('<span>' + p + '</span>' for p in parts) + '</div>'
    groups = ''.join([
        _section(('说明', 'Notes'), row.get('notes')),
        _section(('影响', 'Impact'), row.get('impact')),
        _section(('媒体', 'Media'), row.get('media'), 'media'),
        _section(('涉及文件', 'Files'), row.get('changes'), 'files'),
    ])
    priority = 0 if failed else 1 if pending else 2 if status == 'REVIEW' else 3 if status == 'READY' else 4
    markup = (f'<article data-tags="{" ".join(flags)}" class="{status.lower()}">'
              f'<header><div class="kind">{label}</div><h2 dir="auto">{title}</h2>'
              f'<span class="badge">{badge}</span></header><div class="info">{metadata}</div>'
              f'{pull}{groups}</article>')
    return (priority, slug.casefold()), flags, markup


_STYLE = '''
:root{color-scheme:light;--ink:#162d36;--muted:#53656e;--green:#00664f;--line:#d7e1df;--sheet:#f3f6f5}
*{box-sizing:border-box}html{font:16px/1.55 system-ui,-apple-system,sans-serif;color:var(--ink);background:var(--sheet)}
body{margin:0}body,button,input{font-family:inherit}main{max-width:1100px;margin:auto;padding:30px clamp(16px,4vw,46px) 48px}
[hidden],html[lang=zh-Hans] span[lang=en],html[lang=en] span[lang=zh-Hans]{display:none!important}
button,input{color:inherit;font:inherit;border:1px solid #acbdb9;background:#fff;border-radius:9px;min-height:44px;padding:8px 14px}
button{cursor:pointer;font-weight:550}button:hover{background:#edf5f3}button:focus-visible,input:focus-visible,a:focus-visible{outline:3px solid #0074ba;outline-offset:3px}
a{color:#005d79;font-weight:700;text-underline-offset:3px}a:hover{text-decoration-thickness:2px}
.intro,.toolbar,nav,.pull,.info{display:flex;flex-wrap:wrap;align-items:center;gap:10px}.intro,.toolbar{justify-content:space-between}
.eyebrow,.kind{letter-spacing:.08em;font-size:.78rem;font-weight:700;color:var(--green);text-transform:uppercase}.eyebrow::before{content:"";display:inline-block;width:.7em;height:.7em;margin-right:.6em;background:var(--green);border-radius:2px}
h1,h2,h3,p{margin:0}h1{font-size:clamp(1.8rem,4vw,2.6rem);letter-spacing:-.035em;line-height:1.23;margin:8px 0}
p,.info,.toolbar{color:var(--muted);font-size:.89rem}main,article,.group{overflow-wrap:anywhere}.intro{margin-bottom:24px}nav{gap:8px;margin:0 0 16px}nav button{font-size:.92rem}nav b{font-variant-numeric:tabular-nums;font-weight:650;margin-left:.55em}button[aria-pressed=true]{color:white;background:#154c45;border-color:#154c45}
.toolbar{margin:14px 0}.toolbar label{display:flex;align-items:center;gap:10px;font-weight:600}.toolbar input{width:clamp(190px,33vw,360px);font-size:1rem;font-weight:400;color:var(--ink)}
article,aside,.empty{background:white;margin:0 0 14px;border:1px solid var(--line);border-radius:14px;padding:20px clamp(15px,3vw,26px)}aside{border-left:4px solid #ab371d;background:#fff6ef;color:#822910;margin-bottom:22px}
article header{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:center;gap:4px 12px}.kind{grid-column:1/-1}.badge,.ci{display:inline-block;border-radius:6px;background:#e7efed;color:#274b47;padding:4px 9px;font-size:.83rem;font-weight:650}
.error .badge,.bad{color:#902c1d;background:#ffe9e2}.pr .badge{color:#1a4e86;background:#e9f2ff}.review .badge{color:#7a4805;background:#fff0cd}.ready .badge{color:var(--green);background:#dcf5e9}
h2{font-size:1.13rem;line-height:1.35}h3{font-size:.88rem;font-weight:600;color:var(--muted)}.info{gap:4px 20px;margin-top:5px}.info:empty{display:none}code,.files li{font-family:ui-monospace,monospace;font-size:.91em}
.pull{padding:11px 14px;margin-top:14px;font-size:.9rem;gap:6px 18px;background:#f2f6fa;border-radius:9px}.group{margin-top:14px;padding-top:12px;border-top:1px solid #e5ecea;display:grid;grid-template-columns:7em minmax(0,1fr);gap:4px}.group li,aside li{white-space:pre-wrap;unicode-bidi:plaintext}ul{padding-left:1.2em;margin:0}li+li{margin-top:4px}aside .group{display:block;margin:0;padding:0;border:0}aside h3{color:inherit;margin-bottom:5px}footer{margin-top:20px}
@media(max-width:620px){main{padding-top:18px}.toolbar label{width:100%}.toolbar input{flex:1;min-width:0;width:100%}.group{grid-template-columns:1fr}nav{display:grid;grid-template-columns:1fr 1fr}nav button{padding:8px 5px}.intro{align-items:start}.intro button{font-size:.85rem}.intro>div{max-width:100%}article header{display:flex;flex-wrap:wrap}article h2{order:3;width:100%}.badge{margin-left:auto}}
@media print{nav,.toolbar,.intro button{display:none}article{break-inside:avoid}main{padding:0}}
'''

_SCRIPT = '''
(() => {
  const doc = document.documentElement;
  const find = id => document.getElementById(id);
  const filters = Array.from(document.querySelectorAll('button[data-filter]'));
  const rows = Array.from(document.querySelectorAll('article'));
  let filter = 'all';
  function update() {
    const query = find('search').value.trim().normalize('NFKC').toLowerCase();
    let count = 0;
    for (const row of rows) {
      const matches = row.textContent.normalize('NFKC').toLowerCase().includes(query);
      row.hidden = !(matches && row.dataset.tags.split(' ').includes(filter));
      if (!row.hidden) count++;
    }
    find('number').textContent = count;
    find('empty').hidden = count !== 0;
    for (const b of filters) b.setAttribute('aria-pressed', String(b.dataset.filter === filter));
  }
  filters.forEach(b => b.addEventListener('click', () => {filter = b.dataset.filter; update();}));
  find('search').addEventListener('input', update);
  find('reset').addEventListener('click', () => {
    find('search').value = ''; filter = 'all'; update(); find('search').focus();
  });
  find('language').addEventListener('click', () => {
    doc.lang = doc.lang === 'en' ? 'zh-Hans' : 'en';
    document.title = doc.lang === 'en' ? 'Portfolio review' : '作品集维护';
  });
  update();
})();
'''


def _hash(value):
    return base64.b64encode(hashlib.sha256(value.encode('utf-8')).digest()).decode('ascii')


def render(state: dict) -> str:
    """Render a complete local HTML document without reading files or remote data."""
    repos = state.get('repos') or {}
    cards = sorted((_card(row or {}) for row in repos.values()), key=lambda card: card[0])
    errors = _section(('检查未完成', 'Incomplete checks'), state.get('errors'))
    if errors:
        errors = '<aside role="alert">' + errors + '</aside>'
    checked = _e(state.get('checked')) or _bi('暂无记录', 'No timestamp')
    buttons = []
    for key, title in _FILTERS.items():
        count = sum(key in flags for _, flags, _ in cards)
        active = 'true' if key == 'all' else 'false'
        buttons.append(f'<button type="button" data-filter="{key}" aria-pressed="{active}">'
                       f'{_bi(*title)}<b>{count}</b></button>')
    content = ''.join(markup for _, _, markup in cards)
    no_results = (_bi('没有匹配的仓库', 'No matching repositories') if cards
                  else _bi('暂无仓库记录', 'No repository records yet'))
    hidden = ' hidden' if cards else ''
    return f'''<!doctype html>
<html lang="zh-Hans">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'sha256-{_hash(_STYLE)}'; script-src 'sha256-{_hash(_SCRIPT)}'; base-uri 'none'; form-action 'none'">
<title>作品集维护</title>
<style>{_STYLE}</style>
</head>
<body><main>
<div class="intro"><div><div class="eyebrow">GitHub {_bi('项目巡检', 'Repository checks')}</div>
<h1>{_bi('作品集维护', 'Portfolio review')}</h1>
<p>{_bi('最近检查', 'Last checked')}　{checked}</p></div>
<button type="button" id="language">{_bi('English', '简体中文')}</button></div>
{errors}
<nav aria-label="筛选 / Filters">{''.join(buttons)}</nav>
<div class="toolbar"><label for="search">{_bi('搜索', 'Search')}<input type="search" id="search" autocomplete="off"></label>
<button type="button" id="reset">{_bi('清除筛选', 'Reset filters')}</button>
<p role="status" aria-live="polite" aria-atomic="true">{_bi('显示', 'Showing')} <strong id="number">{len(cards)}</strong> / {len(cards)}</p></div>
<div class="empty" id="empty"{hidden}>{no_results}</div>
{content}
<footer><p>{_bi('此页面是本地检查快照。筛选项可以重叠。PR 链接在新标签页打开。', 'Local snapshot. Filters may overlap. PR links open in a new tab.')}</p></footer>
</main><script>{_SCRIPT}</script></body></html>'''
