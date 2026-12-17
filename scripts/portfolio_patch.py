"""Prepare a conservative documentation patch for an already verified stable release.

Supply the complete set of root README variants and CITATION.cff as UTF-8 text.
The caller confirms the release and chooses its publication date. No network or
repository operations are performed. A private temporary copy is used by ruby-cff.
"""
from datetime import date as Date
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from types import SimpleNamespace

if __package__:
    from . import check_cite as cite
else:
    import check_cite as cite


_VERSION = r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"
_TAG = re.compile(r"[vV]?(" + _VERSION + r")")
_SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+")
_README = re.compile(r"README(?:[._-][A-Za-z0-9][A-Za-z0-9._-]*)?\.md")
_BADGE = re.compile(
    r"\[!\[(?P<label>[Rr]elease)(?P<alt> [^\]]+)?\]"
    r"\(https://img\.shields\.io/badge/(?P<badge>[Rr]elease)-(?P<tag>[vV]?[0-9.]+)-"
    r"(?P<color>[A-Za-z0-9]+)\)\]\(https://github\.com/(?P<slug>[^/\s]+/[^/\s]+)/"
    r"releases/tag/(?P<link>[^\s)]+)\)"
)


def _date(value):
    if Date.fromisoformat(value).isoformat() != value:
        raise ValueError('Expected a calendar date in YYYY-MM-DD form')
    return value


def _scalar(text, key, new=None):
    # Only simple, single-line root values. Keep spacing, quotes and comments.
    lines = list(re.finditer(r'(?m)^(?:["\']?' + re.escape(key) + r'["\']?)[ \t]*:.*$', text))
    if len(lines) != 1:
        raise ValueError(f'CITATION.cff requires one top-level {key}')
    row = lines[0]
    m = re.fullmatch(re.escape(key) + r'''[ \t]*:[ \t]+(["']?)([^\s#"']+)\1(?:[ \t]+#.*)?[ \t]*\r?''', row[0])
    if not m:
        raise ValueError(f'Unsupported CITATION.cff {key} syntax')
    if new is None:
        return m[2]
    return text[:row.start() + m.start(2)] + new + text[row.start() + m.end(2):]


def _badge(text, slug, previous, tag):
    # Inspect only the visible header before the first section. A release history
    # table or a sample lower down must never become a current-release claim.
    lines = text.split('\n')
    found = False
    for i, line in enumerate(cite.readme.visible(text).split('\n')):
        if re.match(r'^ {0,3}#{2,6}\s', line):
            break
        if not re.search(r'img\.shields\.io/badge/release-', line, re.I):
            continue
        m = _BADGE.fullmatch(line.strip())
        if not m or found or line != lines[i]:
            raise ValueError('Ambiguous release badge in README header')
        old = m['tag']
        if (m['slug'].lower() != slug.lower() or old != m['link'] or
                m['alt'] not in (None, ' ' + old) or old.lstrip('vV') != previous):
            raise ValueError('Release badge, link, repository or CFF version disagree')
        found = True
        for key in ('link', 'tag', 'alt'):
            if m[key] is None:
                continue
            a, b = m.span(key)
            replacement = (' ' if key == 'alt' else '') + tag
            offset = len(line) - len(line.lstrip())
            lines[i] = lines[i][:offset + a] + replacement + lines[i][offset + b:]
    return '\n'.join(lines)


def _blocks(text, before, after, name):
    # Match the complete generated block once. Requiring a unique match also
    # prevents rewriting a second copy in a historical example or HTML comment.
    fence = cite.FENCE
    for field, label in [('apa', 'text'), ('bibtex', 'bibtex')]:
        start = fence + label + '\n'
        old = start + before[field] + '\n' + fence
        new = start + after[field] + '\n' + fence
        if text.count(old) != 1:
            raise ValueError(f'{name} needs one unambiguous {label} citation block')
        text = text.replace(old, new, 1)
    return text


def _snapshot(root, contents):
    for name, text in contents.items():
        (root / name).write_bytes(text.encode('utf-8'))
    citation = cite.ruby_cite(root / 'CITATION.cff')
    pages = cite.check_readmes(root, citation)
    if not any(page['file'] == 'README.md' and page['status'] == 'PASS' for page in pages):
        raise ValueError('Missing primary README citation')
    return citation, {page['file'] for page in pages if page['status'] == 'PASS'}


def prepare(files: dict[str, str], slug: str, tag: str, date: str) -> dict[str, str]:
    """Return just the changed text files or raise ValueError for unsafe inputs."""
    if (not isinstance(files, dict) or not all(isinstance(v, str) for v in (slug, tag, date))
            or not _SLUG.fullmatch(slug) or slug.split('/')[1] in ('.', '..')):
        raise ValueError('Expected an owner/repository slug and text inputs')
    target = _TAG.fullmatch(tag)
    if not target:
        raise ValueError('Expected a stable x.y.z release tag with optional v prefix')
    version = target[1]
    _date(date)
    if 'README.md' not in files or 'CITATION.cff' not in files:
        raise ValueError('Supply the root README.md and CITATION.cff')
    if any(not isinstance(k, str) or (k != 'CITATION.cff' and not _README.fullmatch(k))
           or not isinstance(v, str) or '\0' in v for k, v in files.items()):
        raise ValueError('Only root README variants and CITATION.cff text are accepted')
    if len({name.lower() for name in files}) != len(files):
        raise ValueError('Conflicting filenames')
    cff = files['CITATION.cff']
    old = _scalar(cff, 'version')
    prior_date = _date(_scalar(cff, 'date-released'))
    if not re.fullmatch(_VERSION, old) or tuple(map(int, old.split('.'))) > tuple(map(int, version.split('.'))):
        raise ValueError('Unsupported previous version or release downgrade')
    if old != version and date < prior_date:
        raise ValueError('Release date precedes the previous release')
    if re.search(r'(?m)^preferred-citation\s*:', cff):
        raise ValueError('Check preferred-citation manually')
    if re.search(r'(?m)^["\']?repository-code["\']?\s*:', cff):
        repo = _scalar(cff, 'repository-code').lower().rstrip('/').removesuffix('.git')
        if repo != 'https://github.com/' + slug.lower():
            raise ValueError('CITATION.cff points to a different repository')
    proposed = _scalar(_scalar(cff, 'version', version), 'date-released', date)
    result = dict(files)
    try:
        with TemporaryDirectory(prefix='portfolio-patch-') as tmp:
            root = Path(tmp)
            before, full = _snapshot(root, files)
            if before['version'] != old or before['date'] != prior_date:
                raise ValueError('Ambiguous original CITATION.cff fields')
            result['CITATION.cff'] = proposed
            path = root / 'CITATION.cff'
            path.write_bytes(proposed.encode('utf-8'))
            after = cite.ruby_cite(path)
            for name in sorted(full):
                text = files[name]
                newline = '\r\n' if '\r\n' in text else '\n'
                text = text.replace(newline, '\n')
                if '\r' in text or text.replace('\n', newline) != files[name]:
                    raise ValueError(f'{name} has inconsistent line endings')
                text = _blocks(text, before, after, name)
                text = _badge(text, slug, old, tag)
                if _badge(text, slug, version, tag) != text:
                    raise ValueError(f'{name} badge failed verification')
                result[name] = text.replace('\n', newline)
            checked, pages = _snapshot(root, result)
            cite.check_release(SimpleNamespace(no_release=False, release_tag=tag, release_date=date), checked)
            if checked != after or full != pages:
                raise ValueError('Inconsistent generated citations or language variants')
    except (cite.CheckFailure, cite.ToolFailure, OSError) as exc:
        raise ValueError(f'Cannot verify release citations: {exc}') from exc
    return {name: text for name, text in result.items() if files[name] != text}
