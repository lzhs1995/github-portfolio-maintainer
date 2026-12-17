#!/usr/bin/env python3
"""Read-only portfolio checks for root README*.md files (Python 3.10+).

Checks a practical subset of Markdown and HTML. Compare rendered GitHub pages,
source and dated metadata separately. PASS covers the selected local checks only
unless --online or --base is given. No checkout, fetch, or publish operations.
"""
import argparse
import hashlib
import html
import json
import re
import subprocess
import unicodedata
from datetime import date
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, quote, unquote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

# Based on the portfolio's check_anchors.py, recheck_main.py and related_check.py.
TITLES = {
    'features': ('features', '功能', '特性'),
    'architecture': ('architecture', '架构', '架構'),
    'related': ('related projects', '相关项目', '相關專案', '相關項目'),
    'changelog': ('changelog', '更新日志', '更新紀錄', '變更紀錄', '变更日志'),
    'citation': ('citation', 'how to cite', '引用', '引文', '引用方式', '如何引用'),
    'stars': ('star history', 'star 历史', 'star 歷史'),
}
REPO = re.compile(r'https://github\.com/([\w.-]+/[\w.-]+)', re.ASCII | re.I)
VIDEO = re.compile(r'https?://(?:www\.)?(?:youtu\.be/|youtube\.com/(?:watch\?v=|shorts/|embed/))([\w-]{11})')
DAY = re.compile(r'\b20\d\d-\d\d-\d\d\b')
DOCS = re.compile(r'(?:README(?:[._-][\w.-]+)?\.md|NOTICE(?:\.(?:md|txt))?|CITATION\.cff|CHANGELOG\.md|(?:\.github/)?assets/(?:[^/]+/)*[^/]+\.(?:svg|png|jpg|jpeg|gif|webp|avif|vtt|srt|mp4|webm))', re.I)
IMAGES = {
    'raw.githubusercontent.com': r'/[\w.-]+/[\w.-]+/.+',
    'img.shields.io': r'/(?:badge|github|pypi|npm)/.+',
    'api.star-history.com': r'/svg',
    'i.ytimg.com': r'/vi/[\w-]{11}/\w+\.jpg',
    'github.com': r'/[\w.-]+/[\w.-]+/actions/workflows/[\w.-]+/badge\.svg',
}


def blank(match):
    return '\n' * match[0].count('\n')


def visible(text):
    text = re.sub(r'(?ms)^ {0,3}((?:~{3,}|`{3,}))[^\n]*\n.*?(?:^ {0,3}\1[~`]*[ \t]*$|\Z)', blank, text)
    return re.sub(r'<!--.*?-->', blank, text, flags=re.S)


def explicit_anchors(text):
    return set(re.findall(r'<(?:a|h[1-6]|div|span)\b[^>]*?\s(?:id|name)=["\']([^"\']+)', text, re.I))


def heading_rows(text):
    """Use the same title, duplicate suffixes and line offsets for both audits."""
    auto = set()
    for m in re.finditer(r'^ {0,3}(#{1,6})[ \t]+(.+?)[ \t]*$', text, re.M):
        title = re.sub(r'!?\[([^]]*)\]\([^)]*\)', r'\1', m[2])
        title = html.unescape(re.sub(r'<[^>]*>|`|\*\*| +#+$', '', title)).strip().lower()
        base = ''.join(c for c in title if c in ' -_' or unicodedata.category(c)[0] in 'LNM').replace(' ', '-')
        slug, n = base, 1
        while slug in auto:
            slug = f'{base}-{n}'
            n += 1
        auto.add(slug)
        names = set(re.split(r'\s*[|｜/·]\s*', title))
        key = next((k for k, aliases in TITLES.items() if names.intersection(aliases)), None)
        yield m, key, slug


def headings(text):
    ids = explicit_anchors(text)
    ranges = []
    for m, key, slug in heading_rows(text):
        ids.add(slug)
        if len(m[1]) == 2:
            ranges.append((key, m.start(), m.end()))
    sections = {k: text[end:stop] for (k, _, end), (_, stop, _) in zip(ranges, ranges[1:] + [(None, len(text), 0)]) if k}
    return ids, sections


def reference_links(text):
    return {m[1].casefold(): m[2] for m in re.finditer(r'^ {0,3}\[([^]]+)\]:\s*<?([^\s>]+)>?', text, re.M)}


def is_redirect(name, original, nav):
    return (name != 'README.md' and len(original) <= 2500 and bool(nav)
            and not re.search(r'(?m)^ {0,3}(?:##+\s|@(?:software|misc)|[~`]{3,})', original))


def root_file(root, name):
    """Require an exact, non-symlinked root file before reading README or CFF."""
    path = root / name
    return (path.parent == root and not path.is_symlink() and path.is_file()
            and exact_case(root, path))


def links(text, refs):
    """Yield (destination, image, alt). Keep nested badge links and reference links."""
    text = re.sub(r'(`+)\S?.*?\1', '', text)
    for m in re.finditer(r'(?<!\\)\]\(\s*(?:<([^>]+)>|((?:[^\s()]|\([^()\s]*\))+))', text):
        alt = re.search(r'!\[([^\[\]]*)$', text[:m.start()])
        yield m[1] or m[2], bool(alt), alt[1].strip() if alt else ''
    for m in re.finditer(r'(!?)\[([^\[\]\n]+)\](?:\[([^\]]*)\])?(?![(:])', text):
        label = (m[3] or m[2]).casefold()
        if label in refs:
            yield refs[label], bool(m[1]), m[2].strip()
        elif m[3] is not None:
            yield '', bool(m[1]), m[2]
    for tag, attrs in re.findall(r'<(img|a|source)\b([^>]*)>', text, re.I):
        data = {k.lower(): a or b or c for k, a, b, c in re.findall(r'''([\w-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))''', attrs)}
        if tag.lower() == 'a':
            if 'href' in data:
                yield data['href'], False, ''
        elif tag.lower() == 'img':
            yield data.get('src', ''), True, data.get('alt', '').strip()
        if 'srcset' in data:
            for src in data['srcset'].split(','):
                if src.strip():
                    yield src.split()[0], True, 'picture source'


def git(root, *args):
    proc = subprocess.run(['git', '--no-optional-locks', '-C', str(root), *args],
                          capture_output=True, timeout=20, check=True)
    return proc.stdout.decode('utf-8', 'surrogateescape')


def changes(root, base):
    if Path(git(root, 'rev-parse', '--show-toplevel').strip()).resolve() != root:
        raise ValueError('use repository root for --base')
    sha = git(root, 'rev-parse', '--verify', '--end-of-options', base + '^{commit}').strip()
    diff = ('diff', '--no-ext-diff', '--no-textconv', '--no-renames', '--name-only', '-z')
    names = set()
    for args in [(*diff, sha, 'HEAD', '--'), (*diff, '--cached', 'HEAD', '--'),
                 (*diff, '--'), ('ls-files', '--others', '--exclude-standard', '-z')]:
        names.update(filter(None, git(root, *args).split('\0')))
    return {'base': sha, 'paths': sorted(names), 'runtime_files': sorted(
        p for p in names if not DOCS.fullmatch(p) or (root/p).is_symlink())}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def probe(url, expected=None):
    """Anonymous image GET, fixed hosts and paths, no redirect, capped size."""
    p = urlsplit(url)
    if p.scheme != 'https' or p.netloc not in IMAGES or not re.fullmatch(IMAGES[p.netloc], p.path, re.ASCII):
        return 'UNVERIFIED', 'outside permitted HTTPS image hosts and paths'
    try:
        with build_opener(NoRedirect).open(Request(url), timeout=8) as r:
            kind = r.headers.get_content_type()
            if r.status != 200 or not kind.startswith('image/'):
                return 'FAIL', f'HTTP {r.status} {kind}'
            data = r.read(12_000_001)
            if not data:
                return 'FAIL', 'empty image'
            if len(data) > 12_000_000:
                return 'UNVERIFIED', 'above 12 MB limit'
            digest = hashlib.sha256(data).hexdigest()
            if expected and digest != expected:
                return 'FAIL', 'published bytes differ from checkout'
            return 'PASS', f'HTTP 200 {kind} SHA256 {digest}'
    except HTTPError as exc:
        return ('FAIL' if exc.code in (404, 410) else 'UNVERIFIED'), f'HTTP {exc.code}'
    except (OSError, UnicodeError, ValueError) as exc:
        return 'UNVERIFIED', type(exc).__name__


def valid_date(text):
    for value in DAY.findall(text):
        try:
            date.fromisoformat(value)
            return True
        except ValueError:
            continue
    return False


def unresolved_value(value):
    """A known role word inside an explicitly unresolved field is insufficient."""
    return (not value or value in ('-', '—', '?') or
            re.search(r'\b(?:unknown|unspecified|noassertion|tbc|tbd|todo|n/a|pending|unconfirmed)\b'
                      r'|未定|未知|不明|待定|待确[认定]|待確[認定]|未确[认定]|未確[認定]', value, re.I))


def role_aliases(tables, projects):
    """Only a well-formed relationship row may name a column in a second table."""
    identities = {p: {p} for p in projects}
    roles = set()
    link = re.compile(
        r'\[([^\[\]]+)\]\(https://github\.com/([\w.-]+/[\w.-]+)/?\)'
        r'(?:\s*(?:\(([\w-]+)\)|（([\w-]+)）))?', re.ASCII | re.I)
    for header, divider, *data in tables:
        indices = [i for i, label in enumerate(header) if re.fullmatch(
            r'role|relationship|relation|角色|关系|關係|關聯|分工|用途', label, re.I)]
        if len(indices) != 1 or not indices[0] or not valid_divider(header, divider):
            continue
        for row in data:
            match = link.fullmatch(row[0])
            if not match or len(row) != len(header):
                continue
            label, slug, short, wide = match.groups()
            project = slug.casefold().removesuffix('.git')
            if project not in projects:
                continue
            for name in (label, short, wide):
                if name:
                    identities.setdefault(name.strip(' *`').casefold(), set()).add(project)
            role = row[indices[0]].strip(' *`')
            if unresolved_value(role):
                continue
            if re.search(r'\b(?:code origin|design comparison|similar project|competing extension|'
                         r'competitor|alternative|direct comparison|dependency|inspiration|service|referenced?)\b'
                         r'|代码来源|程式碼來源|设计对照|設計對照|设计对比|設計比較|参考|參考|竞品|競品|同类项目|同類專案|依赖|依賴|相依|服务|服務', role, re.I):
                roles.add(project)
    return {key: next(iter(hits)) for key, hits in identities.items()
            if len(hits) == 1 and hits <= roles}


def valid_divider(header, divider):
    return len(header) == len(divider) and all(re.fullmatch(r':?-+:?', v) for v in divider)


def transposed_metadata(tables, projects, external, issues):
    """Check named project columns independently of the existing row-based audit."""
    names = role_aliases(tables, projects)
    labels = {
        'license': r'(?:spdx(?:\s*/\s*)?)?licen[cs]e|许可(?:证)?|許可(?:證)?|授权(?:条款)?|授權(?:條款)?',
        'stars': r'(?:github\s*)?(?:stars?|星数|星數|星标|星標|星号|星號)(?:\s*(?:\(.*\)|（.*）))?',
        'commit': r'last commit on the default branch|default branch commit(?: date)?|默认分支最近提交|預設分支最近提交',
    }
    found, ambiguous = {}, set()
    for header, divider, *data in tables:
        if header[0].casefold() not in ('', 'metric', '指标', '指標') or not valid_divider(header, divider):
            continue
        metrics = [(key, row) for row in data for key, pattern in labels.items()
                   if re.fullmatch(pattern, row[0], re.I)]
        if not metrics:
            continue
        for i, title in enumerate(header[1:], 1):
            project = names.get(title.strip(' *`').casefold())
            if project not in external:
                continue
            values = found.setdefault(project, {})
            for key, row in metrics:
                if key in values or len(row) != len(header):
                    ambiguous.add(project)
                    continue
                value = row[i].strip(' *`')
                values[key] = value
                if key == 'stars':
                    day = re.search(r'(?:\((20\d\d-\d\d-\d\d)\)|（(20\d\d-\d\d-\d\d)）)$', row[0])
                    if not day or not valid_date(day[1] or day[2]):
                        issues.append(f'{project}: missing or invalid star snapshot date')
                    if not re.fullmatch(r'(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)', value.strip('★ ')):
                        issues.append(f'{project}: invalid star count')
                elif key == 'commit' and not (DAY.fullmatch(value) and valid_date(value)):
                    issues.append(f'{project}: invalid commit date')
                elif key == 'license' and unresolved_value(value):
                    issues.append(f'{project}: missing license')
    for project in sorted(ambiguous):
        issues.append(f'{project}: irregular or conflicting related table')
    return {p for p, values in found.items() if p not in ambiguous and values.keys() == labels.keys()}


def related(text, issues, unknown, advisories, owner, details, root=None):
    projects = {x.removesuffix('.git').casefold() for x in re.findall(r'https://github\.com/([\w.-]+/[\w.-]+)(?=/?(?:[?#)\s"\']|$))', text, re.ASCII | re.I)}
    if not valid_date(text):
        issues.append('related projects need a valid YYYY-MM-DD snapshot date')
    if not projects:
        # A project may deliberately contrast two paths through its own code.
        if root and text.strip().splitlines()[:1] in (['**Local comparison**'], ['**本機比較**'], ['**本机比较**']):
            sources = set()
            for href, image, _ in links(text, reference_links(text)):
                url = urlsplit(href)
                path = Path(unquote(url.path))
                if image or url.scheme or url.netloc or path.is_absolute() or '..' in path.parts:
                    continue
                file = root / path
                if (file.suffix in {'.py', '.rb', '.sh', '.js', '.ts', '.go', '.R', '.rs'}
                        and file.is_file() and file.stat().st_size and not file.is_symlink()
                        and file.resolve().is_relative_to(root) and exact_case(root, file)):
                    sources.add(str(file.resolve().relative_to(root)))
            if len(sources) >= 2 and not re.search(r'https?://', text, re.I):
                details['local_sources'] = sorted(sources)
                return sorted(sources)
        unknown.append('related projects without GitHub URLs require manual provenance review')
        return []
    # An attribution, a service dependency and a direct comparison are different roles.
    # Count only explicit comparison rows or named columns in side-by-side tables.
    direct, other, seen = set(), set(), set()
    aliases = {slug: {slug} for slug in projects}
    headings_to_check, tables = [], []
    comparison = re.compile(r'^(?:(?:direct|design|similar)\s+)?(?:comparison|alternative|competitor|competing extension|similar project)\b|^(?:直接)?(?:对比|對比|比較|比较|竞品|競品|同类项目|同類專案|设计对比|設計比較)', re.I)
    attribution = re.compile(r'\b(?:dependency|dependencies|service|inspiration|reference|code origin|source only|credit)\b|依赖|依賴|相依|服務|服务|來源|来源|参照|參照|参考|參考|致谢|致謝', re.I)
    for block in re.findall(r'(?m)(?:^\|.*\|[ \t]*(?:\n|$)){3,}', text):
        rows = [[v.strip() for v in re.split(r'(?<!\\)\|', row.strip()[1:-1])] for row in block.splitlines()]
        tables.append(rows)
        cols = {'license': 'spdx|licen[cs]e|许可|許可|授權|授权', 'stars': 'stars?|★|星',
                'commit': 'commit|提交', 'role': 'role|relation|source|原始碼|分工|用途|关系|關係|關聯|角色|来源|來源'}
        index = {k: next((i for i, v in enumerate(rows[0]) if re.search(p, v, re.I)), None) for k, p in cols.items()}
        if not rows[0][0] and any(re.match(r'stars?|github (?:stars|星)|license|许可|授權', r[0], re.I) for r in rows[2:]):
            headings_to_check.extend(rows[0][1:])
        for row in rows[2:]:
            names = REPO.findall(row[0])
            if len(names) != 1:
                continue
            project = names[0].removesuffix('.git').casefold()
            if project not in projects:
                continue
            for label in re.findall(r'\[([^]]+)\]|[（(]([a-zA-Z0-9_-]+)[）)]', row[0]):
                aliases.setdefault((label[0] or label[1]).casefold(), set()).add(project)
            if index['role'] is not None and len(row) > index['role']:
                role = row[index['role']].strip(' *`')
                if comparison.search(role):
                    direct.add(project)
                elif attribution.search(role):
                    other.add(project)
            if any(i is None for i in index.values()):
                continue
            seen.add(project)
            if len(row) != len(rows[0]):
                issues.append(f'{project}: irregular related table')
                continue
            values = {k: row[i] for k, i in index.items()}
            stars = values['stars'].split('/')[0].strip().strip(' *★')
            if not re.fullmatch(r'(?:\d+|\d{1,3}(?:,\d{3})+)', stars):
                issues.append(f'{project}: invalid star count')
            if not valid_date(values['commit']):
                issues.append(f'{project}: invalid commit date')
            for col in ('role', 'license'):
                if values[col].casefold() in ('', '-', '—', '?', 'todo', 'tbd'):
                    issues.append(f'{project}: missing {col}')
    # Metadata is required for external comparisons, not for the owner's navigation links.
    for label in headings_to_check:
        match = aliases.get(label.strip(' *`').casefold(), set())
        if len(match) == 1:
            direct.update(match)
    external = {p for p in projects if p.split('/')[0] != owner}
    seen.update(transposed_metadata(tables, projects, external, issues))
    confirmed = direct & external
    unresolved = external - confirmed - other
    if owner and len(confirmed) > 4:
        advisories.append('more than four direct comparisons; keep Figure 3 focused while retaining substantiated relationships in prose/table: '
                          + ', '.join(sorted(confirmed)))
    if len(external) > 4 and (unresolved or not owner):
        unknown.append('prefer up to four direct comparisons. Verify roles and ownership before counting: '
                       + ', '.join(sorted(unresolved or external)))
    details['direct_comparisons'] = sorted(confirmed) if owner else []
    details['other_roles'] = sorted(other & external - confirmed)
    details['unclassified_links'] = sorted(unresolved)
    for project in sorted(external - seen):
        unknown.append(f'{project}: verify role, stars, SPDX/license and latest commit manually')
    return sorted(projects)


def exact_case(root, file):
    # APFS may accept the wrong case while GitHub rejects it.
    for part in file.relative_to(root).parts:
        if part not in {child.name for child in root.iterdir()}:
            return False
        root = root / part
    return True


def inspect_repo(root, args):
    root = root.resolve()
    errors, unknown, advisories, pages, checks = [], [], [], {}, {}
    result = dict(root=str(root), pages=pages, errors=errors, unverified=unknown, advisories=advisories,
                  image_http=checks if args.online else 'not requested', changes='not requested')
    git_errors = (OSError, subprocess.SubprocessError, ValueError)
    if args.base is not None:
        try:
            result['changes'] = changes(root, args.base)
            if result['changes']['runtime_files']:
                errors.append('changes outside documentation allowlist')
        except git_errors:
            result['changes'] = None
            unknown.append('could not compare --base and working tree')
    owner = raw = None
    try:
        if Path(git(root, 'rev-parse', '--show-toplevel').strip()).resolve() == root:
            origin = git(root, 'remote', 'get-url', 'origin').strip()
            match = re.fullmatch(r'(?:https://github\.com/|git@github\.com:)([\w.-]+/[\w.-]+?)(?:\.git)?/?', origin, re.ASCII)
            if match:
                owner = match[1].split('/')[0].casefold()
                if args.online:
                    sha = git(root, 'rev-parse', '--verify', 'HEAD').strip()
                    raw = f'https://raw.githubusercontent.com/{match[1]}/{sha}/'
    except git_errors:
        pass
    result['owner_from_origin'] = owner
    if not root.is_dir():
        errors.append('missing repository directory')
        return result
    if not root_file(root, 'README.md'):
        errors.append('missing root README.md')
    for page in sorted(root.glob('README*.md')):
        issues, pending = [], []
        if not root_file(root, page.name):
            errors.append(f'{page.name}: not a file in the repository')
            continue
        original = page.read_text(encoding='utf-8-sig')
        text = visible(original)
        if not original.strip():
            errors.append(f'{page.name}: empty')
        anchors, sections = headings(text)
        refs = reference_links(text)
        found = list(links(text, refs))
        nav, videos, images = set(), set(), set()
        for link, image, alt in found:
            if not link:
                issues.append('empty or unresolved destination')
                continue
            if image:
                images.add(link)
                if args.full and not alt:
                    issues.append('image missing alt text')
            else:
                videos.update(VIDEO.findall(link))
            target = html.unescape(link)
            url = urlsplit(target)
            expected = None
            line_link = not image and re.fullmatch(r'L\d+(?:-L\d+)?', url.fragment)
            plain = line_link and parse_qs(url.query, keep_blank_values=True).get('plain') == ['1']
            if url.scheme or url.netloc:
                if url.scheme not in ('https', 'http', 'mailto'):
                    issues.append('unexpected URL scheme')
                    continue
                if (line_link and not plain and url.scheme in ('http', 'https') and url.hostname == 'github.com'
                        and re.fullmatch(r'/[\w.-]+/[\w.-]+/blob/[^/]+/.+\.md', unquote(url.path), re.I)):
                    note = (f'{page.name}: {url.path}#{url.fragment} may open in Preview. '
                            'For source lines set plain=1 and verify highlighting in Code.')
                    if note not in advisories:
                        advisories.append(note)
            else:
                path = unquote(url.path)
                file = (root/path.lstrip('/')) if path else page
                if '..' in file.parts or not file.resolve().is_relative_to(root):
                    issues.append(f'path outside repository {path}')
                    continue
                if not file.exists() or (image and (not path or not file.is_file() or not file.stat().st_size)):
                    issues.append(f'missing or empty local target {path}')
                    continue
                if path and not exact_case(root, file):
                    issues.append(f'path case differs from the repository {path}')
                    continue
                if file.parent == root and file.name.startswith('README') and file != page and not image:
                    nav.add(file.name)
                if url.fragment and file.suffix.casefold() == '.md' and not plain:
                    ids = anchors if page == file else headings(visible(file.read_text(encoding='utf-8-sig')))[0]
                    if unquote(url.fragment) not in ids:
                        issues.append(f'unknown anchor {target}')
                elif line_link and file.is_file():
                    indices = [int(x) for x in re.findall(r'\d+', url.fragment)]
                    with file.open('rb') as handle:
                        if not 1 <= indices[0] <= indices[-1] <= sum(1 for _ in handle):
                            issues.append(f'unknown line range {url.path}#{url.fragment}')
                elif url.fragment and not image:
                    pending.append(f'non-Markdown fragment {target}')
                if not (args.online and image):
                    continue
                if not raw:
                    pending.append('anonymous local image check requires GitHub origin and HEAD')
                    continue
                target = raw + quote(file.resolve().relative_to(root).as_posix())
                expected = hashlib.sha256(file.read_bytes()).hexdigest()
            if image and args.online:
                if target not in checks and len(checks) >= 24:
                    pending.append('online check limit of 24 unique images per root exceeded')
                    continue
                if target not in checks:
                    checks[target] = probe(target, expected)
                state, msg = checks[target]
                if state != 'PASS':
                    (issues if state == 'FAIL' else pending).append(f'{url.path}: {msg}')
        alias = is_redirect(page.name, original, nav)
        details = pages[page.name] = dict(redirect=alias, links=len(found), images=len(images),
                                        nav=sorted(nav), videos=sorted(videos), sections=sorted(sections))
        if args.full and not alias:
            missing = sorted(set(TITLES) - sections.keys())
            if missing:
                issues.append('missing core headings ' + ', '.join(missing))
            for key in ('features', 'architecture', 'related'):
                if key in sections and not any(img for _, img, _ in links(sections[key], refs)):
                    issues.append(f'missing figure in {key}')
            if 'related' in sections:
                details['related'] = related(sections['related'], issues, pending, advisories, owner, details, root)
        errors.extend(f'{page.name}: {i}' for i in dict.fromkeys(issues))
        unknown.extend(f'{page.name}: {i}' for i in dict.fromkeys(pending))
    primary = pages.get('README.md', {})
    full_pages = {name for name, info in pages.items() if not info['redirect']}
    for name, info in pages.items():
        if info['redirect']:
            if not set(info['nav']) <= full_pages:
                errors.append(f'{name}: redirect must link to a complete README')
            continue
        required = (full_pages - {name}) if name == 'README.md' else {'README.md'}
        for dest in sorted(required - set(info['nav'])):
            errors.append(f'{name}: missing language link to {dest}')
        for key in ['videos', 'sections', 'related']:
            if primary and info.get(key) != primary.get(key):
                errors.append(f'{name}: {key} differ from README.md')
    if args.full:
        for filename in ('CITATION.cff', 'CHANGELOG.md'):
            if not root_file(root, filename) or not (root/filename).stat().st_size:
                errors.append('missing ' + filename)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('roots', metavar='ROOT', nargs='+', type=Path)
    parser.add_argument('--full', action='store_true', help='check six portfolio headings, three figures, related table fields, CHANGELOG and CFF')
    parser.add_argument('--base', help='compare docs-only changes to this exact commit or ref, including staged, unstaged and untracked paths')
    parser.add_argument('--online', action='store_true', help='public repositories only: anonymously GET fixed public image hosts and compare raw GitHub HEAD image bytes')
    args = parser.parse_args()
    results = []
    for root in args.roots:
        try:
            result = inspect_repo(root, args)
        except (OSError, ValueError, RuntimeError) as exc:
            result = dict(root=str(root), errors=[], unverified=[str(exc)])
        result['status'] = 'FAIL' if result['errors'] else 'UNVERIFIED' if result['unverified'] else 'PASS'
        results.append(result)
    code = 1 if any(r['errors'] for r in results) else 2 if any(r['unverified'] for r in results) else 0
    print(json.dumps(dict(status=['PASS', 'FAIL', 'UNVERIFIED'][code], full=args.full, results=results,
                          exclusions='semantic translation, licenses and live metadata, visual rendering, unsupported Markdown forms, citation text and external non-image links'), indent=2, ensure_ascii=False))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
