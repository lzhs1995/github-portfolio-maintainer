#!/usr/bin/env python3
"""Compare README citation blocks with GitHub's ruby-cff sidebar output."""
import argparse, html, json, os, re, subprocess
from datetime import date as Date
from pathlib import Path
from urllib.parse import unquote, urlsplit

# Both tools live in the same skill directory and use one Markdown parser.
if __package__:
    from . import audit_repo_readme as readme
else:
    import audit_repo_readme as readme

SCRIPT = Path(__file__).resolve().with_name("cite.rb")
FENCE = chr(96) * 3

class CheckFailure(Exception):
    pass

class ToolFailure(Exception):
    pass

def ruby_cite(cff):
    try:
        run = subprocess.run(["ruby", str(SCRIPT), "--json", str(cff)], capture_output=True, text=True)
    except OSError as exc:
        raise ToolFailure(f"cannot run ruby-cff: {exc}") from exc
    if run.returncode == 2:
        raise ToolFailure(run.stderr.strip() or "ruby-cff 1.3.0 unavailable")
    if run.returncode:
        raise CheckFailure(f"ruby-cff rejected CITATION.cff: {run.stderr.strip()}")
    try:
        value = json.loads(run.stdout)
    except json.JSONDecodeError as exc:
        raise ToolFailure(f"ruby-cff returned invalid JSON: {exc}") from exc
    if value.get("ruby_cff") != "1.3.0":
        raise ToolFailure(f"requires ruby-cff 1.3.0, found {value.get('ruby_cff')!r}")
    if not value.get("apa") or not value.get("bibtex"):
        raise CheckFailure("ruby-cff returned an empty citation")
    return value

def citation_section(text, filename):
    clean = readme.visible(text)
    rows = list(readme.heading_rows(clean))
    citations = [row for row in rows if row[1] == "citation"]
    if len(citations) != 1:
        raise CheckFailure(f"{filename}: expected exactly one Citation/引用 heading, found {len(citations)}")
    heading, _, slug = citations[0]
    # visible() preserves line numbers while hiding comments and fenced examples.
    start = clean.count("\n", 0, heading.start())
    lines = re.sub(r"<!--.*?-->", readme.blank, text, flags=re.S).split("\n")
    end = next((clean.count("\n", 0, m.start()) for m, _, _ in rows
                if m.start() > heading.start() and len(m[1]) <= len(heading[1])), len(lines))
    section = "\n".join(lines[start:end])
    fences = re.findall(r"(?ms)^" + re.escape(FENCE) + r"([^\n]*)\n(.*?)^" + re.escape(FENCE) + r"\s*$", section)
    apa = [body.removesuffix("\n") for label, body in fences if label == "text"]
    bib = [body.removesuffix("\n") for label, body in fences if label == "bibtex"]
    if len(apa) != 1 or len(bib) != 1:
        raise CheckFailure(f"{filename}: need one text fence and one BibTeX fence")
    prior = next((row for row in reversed(clean.split("\n")[:start]) if row.strip()), "")
    ids = readme.explicit_anchors(prior) | {slug}
    targets = set()
    for link, image, _ in readme.links(clean, readme.reference_links(clean)):
        if not image and link.startswith("#"):
            targets.add(unquote(html.unescape(link[1:])))
    if "[CITATION.cff](CITATION.cff)" not in readme.visible(section):
        raise CheckFailure(f"{filename}: missing link to CITATION.cff")
    if not targets.intersection(ids):
        raise CheckFailure(f"{filename}: no table-of-contents link to citation anchor {sorted(ids)}")
    return apa[0], bib[0]


def local_readme_links(clean):
    """Return names only. No path supplied by a README is opened here."""
    result = []
    for link, image, _ in readme.links(clean, readme.reference_links(clean)):
        if image or not link:
            continue
        target = urlsplit(html.unescape(link))
        if target.scheme or target.netloc:
            if target.scheme not in ("https", "http", "mailto"):
                raise CheckFailure("unexpected URL scheme")
            continue
        path = unquote(target.path)
        relative = Path(path.lstrip("/"))
        if ".." in relative.parts or "\\" in path or "\0" in path:
            raise CheckFailure(f"path outside repository or invalid: {path}")
        if relative.name.lower().startswith("readme") and relative.suffix.lower() == ".md":
            if len(relative.parts) != 1:
                continue  # Only root README variants count as language redirects.
            result.append((relative.name, unquote(target.fragment)))
    return result


def check_readmes(root, citation):
    # Read only root files checked by name. Resolve redirects from this in-memory
    # index so an encoded URL can never select an arbitrary file for inspection.
    pages = {}
    if not readme.root_file(root, "README.md"):
        raise CheckFailure(f"{root}: missing or unsafe primary README.md")
    for path in sorted(root.glob("README*.md")):
        if not readme.root_file(root, path.name):
            raise CheckFailure(f"{path.name}: not a regular file in the repository root")
        try:
            text = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError) as exc:
            raise CheckFailure(f"{path.name}: cannot read UTF-8: {exc}") from exc
        clean = readme.visible(text)
        pages[path.name] = (text, clean, readme.headings(clean)[0])
    full, redirects, results = set(), [], []
    for name, (text, clean, _) in pages.items():
        navigation = local_readme_links(clean)
        for target, anchor in navigation:
            if target not in pages:
                raise CheckFailure(f"{name}: README target missing: {target}")
            if anchor and anchor not in pages[target][2]:
                raise CheckFailure(f"{name}: broken README anchor {target}#{anchor}")
        if any(key == "citation" for _, key, _ in readme.heading_rows(clean)):
            if citation_section(text, name) != (citation["apa"], citation["bibtex"]):
                raise CheckFailure(f"{name}: APA/BibTeX differs from ruby-cff output")
            full.add(name)
            results.append({"file": name, "status": "PASS", "citation_anchor": True})
            continue
        if not readme.is_redirect(name, text, navigation):
            raise CheckFailure(f"{name}: missing full citation section or short README redirect")
        redirects.append((name, navigation))
        results.append({"file": name, "status": "REDIRECT", "targets": [p + ("#" + a if a else "") for p, a in navigation]})
    for name, navigation in redirects:
        if not all(target in full for target, _ in navigation):
            raise CheckFailure(f"{name}: redirect has no complete README with verified citation")
    return results

def check_release(args, citation):
    version, date = citation["version"].strip(), citation["date"].strip()
    if not args.no_release and not args.release_tag:
        return {"status":"NOT_CHECKED", "version": version or None, "date": date or None}
    if args.no_release:
        if version or date:
            raise CheckFailure(f"--no-release requires empty CFF version/date-released, got {version!r}/{date!r}")
        if re.search(r"\(Version\s+[^)]+\)", citation["apa"], re.I) or re.search(r"(?im)^version\s*=", citation["bibtex"]):
            raise CheckFailure("ruby-cff emitted a version without a declared release")
        return {"status": "NO_RELEASE", "version": None, "date": None}
    expected = args.release_tag[1:] if re.match("^[vV][0-9]", args.release_tag) else args.release_tag
    if version != expected or not version:
        raise CheckFailure(f"CFF version {version!r} does not match tag {args.release_tag!r}")
    if date != args.release_date:
        raise CheckFailure(f"CFF date-released {date!r} does not match {args.release_date!r}")
    return {"status": "RELEASE", "tag": args.release_tag, "version": version, "date": date}

def validate_schema(executable, cff):
    try:
        run = subprocess.run([str(executable), "--validate", "-i", str(cff)], capture_output=True, text=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    except OSError as exc:
        raise ToolFailure(f"cannot run cffconvert {executable}: {exc}") from exc
    if run.returncode:
        raise CheckFailure(f"cffconvert schema validation failed: {(run.stderr or run.stdout).strip()}")
    return (run.stdout or run.stderr).strip()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    state = parser.add_mutually_exclusive_group()
    state.add_argument("--no-release", action="store_true", help="require version/date-released to be absent")
    state.add_argument("--release-tag", help="verified existing tag, such as v1.2.3")
    parser.add_argument("--release-date", help="verified YYYY-MM-DD date, required with --release-tag")
    parser.add_argument("--cffconvert", help="optional executable used only for schema --validate")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("REPO", nargs="+", type=Path)
    args = parser.parse_args()
    if bool(args.release_tag) != bool(args.release_date):
        parser.error("--release-tag and --release-date must be supplied together")
    if args.release_date:
        try:
            if Date.fromisoformat(args.release_date).isoformat() != args.release_date:
                raise ValueError
        except ValueError:
            parser.error("--release-date must be a valid YYYY-MM-DD")
    reports = []
    for root in args.REPO:
        root = root.resolve()
        try:

            cff = root / "CITATION.cff"
            if not readme.root_file(root, "CITATION.cff"):
                raise CheckFailure(f"{root}: missing or unsafe CITATION.cff")
            citation = ruby_cite(cff)
            release = check_release(args, citation)
            readmes = check_readmes(root, citation)
            schema = validate_schema(args.cffconvert, cff) if args.cffconvert else "NOT_RUN"
            reports.append({"repository": root.name, "path": str(root), "status": "PASS",
                            "ruby_cff": citation["ruby_cff"], "release": release,
                            "readmes": readmes, "cffconvert": schema})
        except ToolFailure as exc:
            reports.append({"repository": root.name, "path": str(root), "status": "TOOL_ERROR", "error": str(exc)})
        except (CheckFailure, OSError, ValueError) as exc:
            reports.append({"repository": root.name, "path": str(root), "status": "FAIL", "error": str(exc)})
    passed = all(x["status"] == "PASS" for x in reports)
    if args.json:
        print(json.dumps({"passed": passed, "results": reports}, ensure_ascii=False, indent=2))
    else:
        for item in reports:
            print(f"{item['repository']}: {item['status']}")
            if item["status"] == "PASS":
                print(f"  release={item['release']['status']} cffconvert={item['cffconvert']}")
                for variant in item["readmes"]:
                    print(f"  {variant['file']}: {variant['status']}")
            else:
                print(f"  {item['error']}")
    if any(x["status"] == "TOOL_ERROR" for x in reports):
        return 2
    return 0 if passed else 1

if __name__ == "__main__":
    raise SystemExit(main())
