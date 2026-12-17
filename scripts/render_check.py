#!/usr/bin/env python3
"""Check a public GitHub README or a trusted local HTML page in isolated Chrome.

Use OWNER/REPO or an HTTPS GitHub URL. Local HTML executes in Chrome. Pass only
trusted files. Exit 0 for pass, 1 for failed checks, 2 for input/runtime errors.
"""
import argparse
import base64
import json
import os
import re
import select
import shutil
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

SIZES = ((1280, 1024, 838), (390, 844, 324))
DEFAULT = ('Features|功能', 'Architecture|架构|架構', 'Related projects|相关项目|相關專案')


def target(value):
    u = urlparse(value)
    if u.scheme == 'https' and u.netloc == 'github.com':
        return value, 'github'
    path = Path(value).expanduser()
    local_file = path.is_file()
    suffix = path.suffix.lower()
    if local_file and suffix in ('.htm', '.html'):
        return path.resolve().as_uri(), 'local_trusted_html'
    # A relative README path can also match OWNER/REPO, even if the file is missing.
    if (local_file or path.name.partition('.')[0].lower() == 'readme'
            or suffix in ('.md', '.mdx', '.markdown', '.htm', '.html')):
        raise ValueError('Render the local README as trusted HTML first and pass an existing .html or .htm file. '
                         'For a repository with a similar name, use its explicit HTTPS GitHub URL.')
    if re.fullmatch(r'[A-Za-z0-9-]+/[A-Za-z0-9_.-]+', value):
        return 'https://github.com/' + value, 'github'
    raise ValueError('Use OWNER/REPO, HTTPS github.com URL or a trusted local HTML file')


def chrome_exe():
    for path in ('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
                 '/Applications/Chromium.app/Contents/MacOS/Chromium', 'google-chrome', 'chromium'):
        found = shutil.which(path)
        if found:
            return found
    raise OSError('Chrome or Chromium was not found')


class Browser:
    """POSIX Chrome pipe transport adapted from the phase 5 README checks."""
    def __init__(self, exe, profile):
        incoming, self.writer = os.pipe()
        self.reader, outgoing = os.pipe()
        self.buf, self.seq = b'', 0

        def setup_fds():
            a, b = os.dup(incoming), os.dup(outgoing)
            os.dup2(a, 3)
            os.dup2(b, 4)
            os.set_inheritable(3, True)
            os.set_inheritable(4, True)

        args = [exe, '--headless=new', '--remote-debugging-pipe', '--hide-scrollbars',
                '--no-first-run', '--no-default-browser-check', '--disable-background-networking',
                '--disable-sync', '--disable-extensions', '--disable-component-update', '--disable-gpu',
                '--disable-threaded-scrolling', '--run-all-compositor-stages-before-draw',
                '--disk-cache-size=12000000', '--user-data-dir=' + str(profile), 'about:blank']
        self.proc = subprocess.Popen(args, preexec_fn=setup_fds, close_fds=False,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.close(incoming)
        os.close(outgoing)

    def call(self, method, params=None, sid=None):
        self.seq += 1
        req = dict(id=self.seq, method=method, params=params or {})
        if sid:
            req['sessionId'] = sid
        os.write(self.writer, json.dumps(req).encode() + b'\0')
        end = time.monotonic() + (5 if method == 'Browser.close' else 65)
        while time.monotonic() < end:
            if b'\0' not in self.buf:
                if not select.select([self.reader], [], [], max(0, end - time.monotonic()))[0]:
                    break
                chunk = os.read(self.reader, 1 << 20)
                if not chunk:
                    raise RuntimeError('Chrome pipe closed')
                self.buf += chunk
                continue
            message, self.buf = self.buf.split(b'\0', 1)
            result = json.loads(message)
            if result.get('id') == self.seq:
                if 'error' in result:
                    raise RuntimeError(str(result['error']))
                return result.get('result', {})
        raise TimeoutError('Chrome timed out during ' + method)

    def js(self, source, sid):
        response = self.call('Runtime.evaluate', dict(expression=source, awaitPromise=True,
                                                      returnByValue=True, timeout=57000), sid)
        if 'exceptionDetails' in response:
            raise RuntimeError(str(response['exceptionDetails']))
        return response['result'].get('value')

    def close(self):
        try:
            self.call('Browser.close')
        except (OSError, RuntimeError):
            self.proc.terminate()
        try:
            self.proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(timeout=5)
        os.close(self.writer)
        os.close(self.reader)


DOM = r"""(async spec => {
  const root = document.querySelector('article.markdown-body') || document.querySelector('[data-testid="readme-panel"] article') || (spec.local ? (document.querySelector('main') || document.body) : null);
  if (!root) return {error:'README article missing'};
  const visible = e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden';
  const headings = [...root.querySelectorAll('h1,h2,h3,h4')].filter(visible).map(h => h.textContent.trim());
  const norm = s => s.normalize('NFKC').toLowerCase().replace(/\s+/g,' ').trim();
  const matched = spec.headings.map(g => ({required:g,found:headings.find(h=>g.split('|').some(a=>norm(h).split(/\s*[|｜·]\s*/).includes(norm(a))))||null}));
  const images = [...root.querySelectorAll('img')];
  if (!images.length) return {error:'no README images'};
  images.forEach(i=>{i.loading='eager'});
  const decoded = new Set();
  await Promise.race([Promise.all(images.map(i=>i.decode().then(()=>decoded.add(i)).catch(()=>{}))), new Promise(r=>setTimeout(r,30000))]);
  const fig = spec.figure ? root.querySelector(spec.figure) : (root.querySelector('img[src*="features"],img[alt*="Figure 1"],img[alt*="图 1"],img[alt*="圖 1"]') || images.find(i=>visible(i)&&i.naturalWidth>=320));
  if (!(fig instanceof HTMLImageElement)) return {error:'figure not found, specify --figure CSS selector',headings};
  fig.scrollIntoView({block:'center',behavior:'instant'});
  await new Promise(r=>setTimeout(r,350));
  const b = fig.getBoundingClientRect();
  return {
    title:document.title,url:location.href,headings,matched,
    articleWidth:root.clientWidth,articleScrollWidth:root.scrollWidth,
    pageScrollWidth:document.documentElement.scrollWidth,viewportWidth:innerWidth,viewportHeight:innerHeight,
    images:images.map(i=>({src:(i.currentSrc||i.src).slice(0,300),complete:i.complete,decoded:decoded.has(i),naturalWidth:i.naturalWidth,naturalHeight:i.naturalHeight})),
    figure:{src:(fig.currentSrc||fig.src).slice(0,300),alt:fig.alt,visible:!!visible(fig),decoded:decoded.has(fig),naturalWidth:fig.naturalWidth,naturalHeight:fig.naturalHeight,width:b.width,height:b.height,left:b.left,top:b.top}
  };
})"""


def inspect(url, mode, headings, selector, shots, width_gate):
    errors, measurements = [], []
    with tempfile.TemporaryDirectory(prefix='portfolio-chrome-', dir=shots) as profile:
        browser = Browser(chrome_exe(), profile)
        try:
            version = browser.call('Browser.getVersion')['product']
            tid = browser.call('Target.createTarget', {'url':'about:blank'})['targetId']
            sid = browser.call('Target.attachToTarget', dict(targetId=tid, flatten=True))['sessionId']
            browser.call('Page.enable', sid=sid)
            spec = json.dumps(dict(headings=headings, figure=selector, local=mode!='github'))
            for width, height, expected in SIZES:
                browser.call('Emulation.setDeviceMetricsOverride', dict(width=width, height=height,
                             deviceScaleFactor=1, mobile=width==390), sid)
                if not measurements:
                    nav = browser.call('Page.navigate', {'url':url}, sid)
                    if nav.get('errorText'):
                        raise RuntimeError(nav['errorText'])
                    limit = time.monotonic() + 35
                    while time.monotonic() < limit:
                        if browser.js("location.href !== 'about:blank' && document.readyState !== 'loading'", sid):
                            break
                        time.sleep(.25)
                time.sleep(.8)
                result = browser.js(f'{DOM}({spec})', sid)
                measurements.append(result)
                if result.get('error'):
                    errors.append(f'{width}.dom: ' + result['error'])
                    continue
                missing = [m['required'] for m in result['matched'] if not m['found']]
                bad = [i['src'] for i in result['images'] if not all((i['complete'], i['decoded'], i['naturalWidth'], i['naturalHeight']))]
                result.update(missingHeadings=missing, badImages=bad, expectedFigureWidth=expected,
                              utc=datetime.now(timezone.utc).isoformat())
                if missing:
                    errors.append(f'{width}.missing_headings: {missing}')
                if bad:
                    errors.append(f'{width}.images_failed_to_decode: {len(bad)}')
                fig = result['figure']
                if not fig['visible'] or not fig['decoded'] or min(fig['width'], fig['height']) <= 0:
                    errors.append(f'{width}.figure_not_rendered')
                if width_gate and abs(fig['width'] - expected) > 1:
                    errors.append(f'{width}.expected_width_{expected}_got_' + str(fig['width']))
                if result['articleScrollWidth'] > result['articleWidth'] + 1:
                    errors.append(f'{width}.article_horizontal_overflow')
                if result['pageScrollWidth'] > width + 1 or abs(result['viewportWidth'] - width)>1:
                    errors.append(f'{width}.page_overflow_or_viewport_mismatch')
                if shots:
                    raw = browser.call('Page.captureScreenshot', dict(format='jpeg', quality=88, fromSurface=True), sid)['data']
                    (shots / f'{width}.jpg').write_bytes(base64.b64decode(raw))
        finally:
            browser.close()
    return dict(target=url, mode=mode, chrome=version, measurements=measurements,
                standard_width_checked=width_gate, errors=errors, ok=not errors)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('target', help='OWNER/REPO, an HTTPS github.com page, or a trusted .html file')
    p.add_argument('--out', type=Path, help='Save JSON receipt here')
    p.add_argument('--shots', type=Path, help='Directory for 1280.jpg and 390.jpg')
    p.add_argument('--heading', action='append', help='Repeat for required headings, use | between exact aliases. Default: Features, Architecture, Related projects')
    p.add_argument('--figure', help='CSS selector of the target img in the README')
    p.add_argument('--no-standard-image-width', action='store_true', help='Report widths without applying the 838/324 reference gate (e.g. profiles)')
    args = p.parse_args()
    if args.out and args.out.resolve() == Path(args.target).resolve():
        p.error('Output must have its own path')
    try:
        url, mode = target(args.target)
        if args.shots:
            args.shots.mkdir(parents=True, exist_ok=True)
        hs = args.heading or DEFAULT
        if any(not alias.strip() for group in hs for alias in group.split('|')):
            raise ValueError('Required heading alias cannot be empty')
        data = inspect(url, mode, hs, args.figure, args.shots, not args.no_standard_image_width)
        rc = int(not data['ok'])
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        data, rc = dict(target=args.target, ok=False, errors=[str(exc)]), 2
    data['status'] = ('PASS', 'FAIL', 'ERROR')[rc]
    text = json.dumps(data, ensure_ascii=False, indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + '\n', encoding='utf-8')
    print(text)
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
