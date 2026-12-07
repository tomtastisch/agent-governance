#!/usr/bin/env python3
"""Prepare and merge one verified npm Dependabot update on the default branch."""

import json
import os
import re
import subprocess
import tempfile
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

if __package__:
    from .prepare_release import prepare
else:
    from prepare_release import prepare


PACKAGE_FILES = {"package.json", "package-lock.json"}
DEPENDENCY_SECTIONS = ("dependencies", "devDependencies")
BRANCH = re.compile(r"dependabot/npm_and_yarn/[a-zA-Z0-9._/-]+")
SHA = re.compile(r"[a-f0-9]{40}")
PREPARATION_MARKER = re.compile(
    r"Versions-Doctor: (\d+) ([a-f0-9]{40}) ([a-f0-9]{40}) (\d{4}-\d{2}-\d{2})"
)
PACKAGE_NAME = re.compile(r"(?:@[a-z0-9._-]+/)?[a-z0-9._-]+")
VERSION = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)")
BOT_NAME = "agent-governance-versions-doctor[bot]"
BOT_EMAIL = "versions-doctor@users.noreply.github.com"


def command(*args, cwd=None, input_text=None):
    return subprocess.run(
        args, cwd=cwd, input=input_text, check=True, text=True, stdout=subprocess.PIPE,
    ).stdout.strip()


def git(*args, cwd=None, input_text=None):
    return command("git", *args, cwd=cwd, input_text=input_text)


def github(route, *args):
    return json.loads(command("gh", "api", route, *args))


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def changed_packages(baseline, candidate):
    """Only existing dependency pins may change in package.json."""
    for key in (baseline.keys() | candidate.keys()) - set(DEPENDENCY_SECTIONS):
        require(baseline.get(key) == candidate.get(key), f"unexpected package.json change: {key}")
    changes = []
    for section in DEPENDENCY_SECTIONS:
        old, new = baseline.get(section, {}), candidate.get(section, {})
        require(old.keys() == new.keys(), f"dependencies were added or removed in {section}")
        for name, previous in old.items():
            target = new[name]
            if target == previous:
                continue
            old_match, new_match = VERSION.fullmatch(previous), VERSION.fullmatch(target)
            require(PACKAGE_NAME.fullmatch(name) and old_match and new_match,
                    f"expected exact stable npm versions for {name}")
            require(tuple(map(int, new_match.groups())) > tuple(map(int, old_match.groups())),
                    f"expected an upgrade for {name}")
            changes.append((name, previous, target))
    require(len(changes) == 1, "expected exactly one updated direct npm dependency")
    return changes[0]


def changed_transitive_pin(baseline, candidate):
    old, new = baseline["packages"], candidate["packages"]
    require(old[""] == new[""], "a lockfile-only PR changed the root npm pins")
    changes = set()
    for location in old.keys() & new.keys():
        if not location.startswith("node_modules/"):
            continue
        previous, target = old[location].get("version"), new[location].get("version")
        if previous == target:
            continue
        name = location.rsplit("node_modules/", 1)[-1]
        old_match, new_match = VERSION.fullmatch(previous or ""), VERSION.fullmatch(target or "")
        require(PACKAGE_NAME.fullmatch(name) and old_match and new_match,
                f"expected exact stable npm versions for {name}")
        require(tuple(map(int, new_match.groups())) > tuple(map(int, old_match.groups())),
                f"expected an upgrade for {name}")
        changes.add((name, previous, target))
    require(len(changes) == 1, "expected exactly one updated transitive npm pin")
    return changes.pop()


def is_dependabot(pr, repository):
    return (
        pr["user"]["login"] == "dependabot[bot]"
        and pr["user"]["id"] == 49699333
        and (pr["head"]["repo"] or {}).get("full_name") == repository
        and BRANCH.fullmatch(pr["head"]["ref"]) is not None
        and pr["base"]["ref"] == "main"
    )


def doctor_passed(repository, number, branch, head, base):
    runs = github(
        f"repos/{repository}/actions/workflows/ci.yml/runs?event=pull_request&head_sha={head}"
    )["workflow_runs"]
    for run in runs:
        if (run["head_sha"] != head or run["head_branch"] != branch
                or run["head_repository"]["full_name"] != repository):
            continue
        if run["status"] != "completed" or run["conclusion"] != "success":
            return False
        jobs = github(f"repos/{repository}/actions/runs/{run['id']}/jobs?per_page=100")["jobs"]
        for job in jobs:
            if job["name"] != "Versions-Doctor" or job["conclusion"] != "success":
                continue
            # Dependabot runs can have an empty pull_requests array. The final
            # CI job runs no package code and records GitHub's PR event identity.
            log = command("gh", "api", "--allow-escape-sequences",
                          f"repos/{repository}/actions/jobs/{job['id']}/logs")
            marker = f"Versions-Doctor verified PR {number} head {head} base {base}"
            return any(line.rstrip().endswith(marker) for line in log.splitlines())
        return False
    return False


def current_base(repository):
    return github(f"repos/{repository}/git/ref/heads/main")["object"]["sha"]


def candidate_tree(root, base, source, release_date):
    baseline = json.loads(git("show", f"{base}:package.json", cwd=root))
    common = git("merge-base", base, source, cwd=root)
    paths = set(git("diff", "--name-only", "--no-renames", "-z", common, source, cwd=root)
                .removesuffix("\0").split("\0"))
    require(paths in (PACKAGE_FILES, {"package-lock.json"}),
            "the source PR must only change npm package and lock files")
    for path in PACKAGE_FILES:
        require(git("ls-tree", source, "--", path, cwd=root).startswith("100644 blob "),
                f"expected a regular file for {path}")
    with tempfile.TemporaryDirectory(prefix="versions-doctor-") as directory:
        worktree = Path(directory) / "candidate"
        git("worktree", "add", "--detach", str(worktree), base, cwd=root)
        try:
            git("merge", "--no-commit", "--no-ff", source, cwd=worktree)
            if "package.json" in paths:
                package = json.loads((worktree / "package.json").read_text(encoding="utf-8"))
                name, old, new = changed_packages(baseline, package)
            else:
                baseline_lock = json.loads(git("show", f"{base}:package-lock.json", cwd=root))
                lock = json.loads((worktree / "package-lock.json").read_text(encoding="utf-8"))
                name, old, new = changed_transitive_pin(baseline_lock, lock)
            changelog = worktree / "CHANGELOG.md"
            text = changelog.read_text(encoding="utf-8")
            needle = "### Changed\n\n"
            section, rest = text.split("\n## [", 2)[1:]
            require(section.startswith("Unreleased]") and needle in section,
                    "Unreleased changelog must have a Changed section")
            line = f"- npm-Abhängigkeit `{name}` von `{old}` auf `{new}` aktualisiert.\n"
            section = section.replace(needle + "- Keine.\n", needle, 1)
            section = section.replace(needle, needle + line, 1)
            changelog.write_text(text.split("\n## [", 1)[0] + "\n## [" + section + "\n## [" + rest,
                                 encoding="utf-8")
            version = prepare(worktree, bump="patch", release_date=release_date)
            git("add", "VERSION", "CHANGELOG.md", "CITATION.cff", "package.json",
                "package-lock.json", "release.files.sha256", cwd=worktree)
            return git("write-tree", cwd=worktree), version, name
        finally:
            git("worktree", "remove", "--force", str(worktree), cwd=root)


def run():
    repository = os.environ["GITHUB_REPOSITORY"]
    root = Path.cwd()
    base = git("rev-parse", "HEAD")
    require(base == current_base(repository), "main changed after checkout; retry with a fresh base")
    pages = github(f"repos/{repository}/pulls?state=open&base=main&per_page=100",
                   "--paginate", "--slurp")
    queued = sorted((pr["number"] for page in pages for pr in page
                     if is_dependabot(pr, repository)))
    if not queued:
        print("No npm Dependabot update queued.")
        return
    number = queued[0]
    route = f"repos/{repository}/pulls/{number}"
    pr = github(route)
    require(is_dependabot(pr, repository) and pr["state"] == "open",
            "queue head is no longer an open Dependabot update")
    if pr["draft"]:
        print(f"Waiting for draft PR #{number}.")
        return
    head = pr["head"]["sha"]
    require(SHA.fullmatch(head), "invalid pull request commit")
    git("fetch", "--no-tags", "origin", f"refs/pull/{number}/head")
    require(git("rev-parse", "FETCH_HEAD") == head, "PR head changed during fetch")
    today = datetime.now(ZoneInfo("Europe/Berlin")).date().isoformat()
    marker = next((match for line in git("log", "-1", "--format=%B", head).splitlines()
                   if (match := PREPARATION_MARKER.fullmatch(line))), None)
    source, release_date = head, today
    if marker:
        marker_pr, source, prepared_base, prepared_date = marker.groups()
        require(int(marker_pr) == number and date.fromisoformat(prepared_date).isoformat() == prepared_date,
                "invalid preparation marker")
        git("merge-base", "--is-ancestor", source, head)
        if prepared_base == base:
            release_date = prepared_date
    tree, version, name = candidate_tree(root, base, source, release_date)
    require(base == current_base(repository) and github(route)["head"]["sha"] == head,
            "main or pull request changed during preparation")
    ready = marker and marker.group(3) == base and git("rev-parse", f"{head}^{{tree}}") == tree
    if not ready:
        commit = git("-c", f"user.name={BOT_NAME}", "-c", f"user.email={BOT_EMAIL}",
                     "commit-tree", tree, "-p", head, "-p", base,
                     input_text=f"chore(deps): prepare {name} for {version}\n\n"
                                f"Versions-Doctor: {number} {source} {base} {release_date}\n")
        git("merge-base", "--is-ancestor", head, commit)
        ref = f"refs/heads/{pr['head']['ref']}"
        git("push", f"--force-with-lease={ref}:{head}", "origin", f"{commit}:{ref}")
        print(f"Prepared #{number} against {base} for {version}. Waiting for its CI.")
        return
    if not doctor_passed(repository, number, pr["head"]["ref"], head, base):
        print(f"Waiting for successful Versions-Doctor CI on #{number} at {head}.")
        return
    git("merge-base", "--is-ancestor", base, head)
    require(base == current_base(repository), "main advanced before merge; retry the doctor")
    merged = github(f"{route}/merge", "--method", "PUT", "-f", f"sha={head}",
                    "-f", "merge_method=merge", "-f", f"commit_title=chore(deps): {name} ({version}, #{number})")
    require(merged.get("merged") is True, "GitHub did not merge the verified update")
    print(f"Merged #{number} at {merged['sha']} with version {version}.")


if __name__ == "__main__":
    run()
