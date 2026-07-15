#!/usr/bin/env python3
"""
Checks that the external facts this repo asserts still hold, because this
class of content rots silently: packages get renamed or unpublished,
action tags move, and nothing else in CI would notice.

What it verifies:

1. Every npm package launched via `npx` in mcp-configs/*.json exists on
   the npm registry.
2. Every PyPI package launched via `uvx` in mcp-configs/*.json exists on
   PyPI.
3. Every GitHub Actions reference (`uses: owner/repo@ref`, including
   subdirectory actions like github/codeql-action/init) in the repo's own
   workflows and in skill/command markdown examples resolves to a real
   repo and ref on GitHub.

MCP servers launched some other way (raw binaries like
terraform-mcp-server, bridge scripts, docker) are listed as SKIP so a
reviewer can eyeball them; they have no registry to check against.

This is network-dependent by design. It runs from the scheduled
freshness.yml workflow (monthly + manual dispatch), NOT the per-push CI,
so a registry hiccup can't fail unrelated pushes.

Usage:
  python scripts/check_freshness.py              # full check, exit 1 on any FAIL
  python scripts/check_freshness.py --self-test  # prove the failure path actually detects fakes

Set GITHUB_TOKEN to raise the GitHub API rate limit (60/hr anonymous).
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# `uses: owner/repo[/subdir]@ref` — local composite actions (./...) have no
# "@" and never match; ${{ ... }} version placeholders can't match either.
USES_RE = re.compile(
    r"uses:\s*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)((?:/[A-Za-z0-9_.-]+)*)@([A-Za-z0-9_./-]+)"
)

# Documentation placeholders, not external facts — `uses: owner/repo@ref`
# in prose explaining the syntax can't rot and shouldn't be checked.
PLACEHOLDER_OWNERS = {"owner", "org", "your-org", "example", "myorg"}


def http_status(url, token=None):
    """GET the URL, return the HTTP status code. Retries once on a
    transient (5xx / network) error so a single registry blip doesn't
    produce a false FAIL."""
    headers = {"User-Agent": "vidiv-freshness-check"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    for attempt in (1, 2):
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return resp.status
        except urllib.error.HTTPError as e:
            if e.code >= 500 and attempt == 1:
                time.sleep(2)
                continue
            return e.code
        except urllib.error.URLError:
            if attempt == 1:
                time.sleep(2)
                continue
            raise


def first_positional(args):
    """First arg that isn't a flag — the package for `npx -y <pkg> ...`
    and `uvx <pkg> ...` invocations. Strips a pinned @version suffix
    (any '@' past position 0, so scoped npm names survive)."""
    for a in args:
        if a.startswith("-"):
            continue
        at = a.rfind("@")
        if at > 0:
            a = a[:at]
        return a
    return None


def parse_git_from_spec(spec):
    """'git+https://github.com/owner/repo[@rev][#egg=...]' -> (owner/repo, rev)
    or None if it isn't a GitHub git spec."""
    if not spec.startswith("git+https://github.com/"):
        return None
    path = spec[len("git+https://github.com/"):].split("#", 1)[0]
    ref = "HEAD"
    if "@" in path:
        path, ref = path.rsplit("@", 1)
    parts = path.split("/")
    if len(parts) < 2:
        return None
    repo = f"{parts[0]}/{parts[1].removesuffix('.git')}"
    return repo, ref


def collect_mcp_packages():
    """-> (npm dict, pypi dict, gh dict, skipped list) from
    mcp-configs/*.json, each entry carrying the files that reference it."""
    npm, pypi, gh, skipped = {}, {}, {}, []
    for cfg in sorted((REPO_ROOT / "mcp-configs").glob("*.json")):
        if cfg.name == "plugin.json":
            continue
        data = json.loads(cfg.read_text(encoding="utf-8"))
        for server, spec in data.get("mcpServers", {}).items():
            command = spec.get("command", "")
            args = spec.get("args", [])
            if not command and spec.get("url"):
                skipped.append(f"{cfg.name}: {server} (remote server: {spec['url']})")
            elif command == "npx":
                pkg = first_positional(args)
                if pkg:
                    npm.setdefault(pkg, set()).add(cfg.name)
            elif command == "uvx":
                if "--from" in args and args.index("--from") + 1 < len(args):
                    source = args[args.index("--from") + 1]
                    git = parse_git_from_spec(source)
                    if git:
                        gh.setdefault(git, set()).add(cfg.name)
                    else:
                        pypi.setdefault(source, set()).add(cfg.name)
                else:
                    pkg = first_positional(args)
                    if pkg:
                        pypi.setdefault(pkg, set()).add(cfg.name)
            else:
                skipped.append(f"{cfg.name}: {server} (command: {command})")
    return npm, pypi, gh, skipped


def collect_action_refs():
    """-> {(owner/repo, ref): set of files} from workflows and markdown."""
    refs = {}
    files = list((REPO_ROOT / ".github" / "workflows").glob("*.yml"))
    files += [p for p in REPO_ROOT.rglob("*.md") if ".git" not in p.parts]
    for f in files:
        rel = f.relative_to(REPO_ROOT).as_posix()
        for m in USES_RE.finditer(f.read_text(encoding="utf-8")):
            refs.setdefault((m.group(1), m.group(3)), set()).add(rel)
    return refs


def check_npm(pkg, token=None):
    return http_status(
        "https://registry.npmjs.org/" + urllib.parse.quote(pkg, safe="@")
    ) == 200


def check_pypi(pkg, token=None):
    return http_status(f"https://pypi.org/pypi/{urllib.parse.quote(pkg)}/json") == 200


def check_gh_ref(repo, ref, token=None):
    """/commits/{ref} resolves tags, branches, and SHAs alike."""
    status = http_status(f"https://api.github.com/repos/{repo}/commits/{ref}", token)
    if status == 403:
        raise RuntimeError(
            f"GitHub API rate-limited checking {repo}@{ref} — "
            "set GITHUB_TOKEN and re-run; this is not a freshness failure."
        )
    return status == 200


def self_test(token):
    """The checker is only trustworthy if a rotted reference actually
    fails it — verify the failure path with known-fake names."""
    fake_npm = "@vidiv/definitely-not-a-real-package-xyz931"
    fake_ref = ("vidiv-no-such-org-931/no-such-repo", "v1")
    ok = True
    if check_npm(fake_npm):
        print(f"SELF-TEST FAIL: fake npm package {fake_npm} reported as existing")
        ok = False
    if check_gh_ref(*fake_ref, token=token):
        print(f"SELF-TEST FAIL: fake action ref {fake_ref[0]}@{fake_ref[1]} reported as existing")
        ok = False
    if ok:
        print("SELF-TEST PASS: fake npm package and fake action ref both detected as missing")
    return 0 if ok else 1


def main():
    token = os.environ.get("GITHUB_TOKEN") or None
    if "--self-test" in sys.argv:
        return self_test(token)

    failures = []
    npm, pypi, gh_extra, skipped = collect_mcp_packages()
    for pkg, sources in sorted(npm.items()):
        exists = check_npm(pkg)
        print(f"{'OK  ' if exists else 'FAIL'} npm  {pkg}  ({', '.join(sorted(sources))})")
        if not exists:
            failures.append(f"npm package not found: {pkg}")
    for pkg, sources in sorted(pypi.items()):
        exists = check_pypi(pkg)
        print(f"{'OK  ' if exists else 'FAIL'} pypi {pkg}  ({', '.join(sorted(sources))})")
        if not exists:
            failures.append(f"PyPI package not found: {pkg}")

    gh_refs = collect_action_refs()
    for key, sources in gh_extra.items():
        gh_refs.setdefault(key, set()).update(sources)
    for (repo, ref), sources in sorted(gh_refs.items()):
        if repo.split("/")[0].lower() in PLACEHOLDER_OWNERS:
            skipped.append(f"placeholder ref, nothing to rot: {repo}@{ref} ({', '.join(sorted(sources))})")
            continue
        exists = check_gh_ref(repo, ref, token)
        srcs = ", ".join(sorted(sources))
        print(f"{'OK  ' if exists else 'FAIL'} gh   {repo}@{ref}  ({srcs})")
        if not exists:
            failures.append(f"GitHub action ref not found: {repo}@{ref} (in {srcs})")

    for entry in skipped:
        print(f"SKIP no registry to check: {entry}")

    if failures:
        print(f"\n{len(failures)} stale external reference(s):")
        for f in failures:
            print(f"  - {f}")
        return 1
    print("\nAll external references resolve.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
