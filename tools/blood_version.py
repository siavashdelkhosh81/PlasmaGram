#!/usr/bin/env python3
"""Keeps PlasmaGram working on each new Blood version.

    tools/blood_version.py newest        print the pinned and the newest Blood version
    tools/blood_version.py try 0.0.26    check, test and check the docs on that version, in a copy
    tools/blood_version.py use 0.0.27    move this checkout to that version
    tools/blood_version.py next          check and test on Blood's newest commit, built from source

`try` and `next` change nothing in this checkout. `use` changes the pin, `package.lock`, the
workflows and the docs, but not CHANGELOG.md or docs/blood-versions.md: those need a person's words.
"""
import concurrent.futures
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
BLOOD = "https://github.com/anomalyco/blood"
PIN = re.compile(r'toolchain: "(\d+\.\d+\.\d+)"')
# Files that tell people, or GitHub, which Blood version to install.
NAMES_THE_PIN = [
    "README.md", "CONTRIBUTING.md", "docs/guide/*.md", "skills/**/*.md", "skills/**/*.blood", "examples/**/*.md",
    ".github/workflows/*.yml",
]


def pinned():
    return PIN.search((ROOT / "workspace.blood").read_text()).group(1)


def newest():
    tags = subprocess.run(
        ["git", "ls-remote", "--tags", "--refs", BLOOD], check=True, capture_output=True, text=True
    ).stdout
    versions = re.findall(r"refs/tags/v(\d+\.\d+\.\d+)$", tags, re.M)
    if not versions:
        sys.exit(f"no version tags found in {BLOOD}")
    return max(versions, key=as_numbers)


def as_numbers(version):
    return tuple(int(part) for part in version.split("."))


def blood_env(version):
    # Blood refuses a pin older than the installed compiler, unless this variable names it too.
    env = {**os.environ, "BLOOD_TOOLCHAIN": version, "BLOOD_TOOLCHAIN_AUTO": "1"}
    env.pop("TELEGRAM_BOT_TOKEN", None)  # Tests use a fake Telegram and must never reach a real bot.
    return env


def install(version):
    """Downloads the compiler if it is missing. The default compiler stays the same."""
    if (pathlib.Path.home() / ".blood" / "toolchains" / f"v{version}" / "blood").exists():
        return
    script = f"{BLOOD.replace('github.com', 'raw.githubusercontent.com')}/v{version}/tools/install/install.sh"
    with tempfile.TemporaryDirectory() as temp:
        path = pathlib.Path(temp) / "install.sh"
        subprocess.run(["curl", "-fsSL", script, "-o", path], check=True)
        subprocess.run(["sh", path, "--version", version, "--no-default"], check=True)


def pin(folder, version):
    """Pins `version` in `folder` and locks Blood's own packages to it."""
    workspace = folder / "workspace.blood"
    workspace.write_text(PIN.sub(f'toolchain: "{version}"', workspace.read_text()))
    if as_numbers(version) < (0, 0, 27):  # From 0.0.27 on a grant must have a source, before it must not.
        for path in (workspace, folder / "docs/guide/getting-started.md", folder / "skills/plasmagram/starter/package.blood"):
            path.write_text(path.read_text().replace("Grant { source: .Blood, ", "Grant { "))
    subprocess.run(["blood", "pkg", "update"], cwd=folder, env=blood_env(version), check=True)


def try_version(version):
    install(version)
    steps = {
        "blood check": ["blood", "check"],
        "blood test": ["blood", "test"],
        "tools/check_docs.py": ["tools/check_docs.py"],
    }
    with tempfile.TemporaryDirectory() as temp:
        first = pathlib.Path(temp) / "plasmagram"
        shutil.copytree(ROOT, first, ignore=shutil.ignore_patterns(".git", ".blood"))
        pin(first, version)

        def run(number, command):
            folder = first.with_name(f"copy{number}")
            shutil.copytree(first, folder)
            return subprocess.run(
                command, cwd=folder, env=blood_env(version), text=True,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            )

        # Each step has a copy of its own, so all of them can run at the same time.
        with concurrent.futures.ThreadPoolExecutor() as pool:
            results = list(pool.map(run, range(len(steps)), steps.values()))
    failed = []
    for name, result in zip(steps, results):
        print(f"== {name}, Blood {version}\n{result.stdout}")
        if result.returncode != 0:
            failed.append(name)
    if failed:
        sys.exit(f"PlasmaGram does not work on Blood {version}: {', '.join(failed)} failed")
    print(f"PlasmaGram works on Blood {version}")


def try_next():
    """Blood publishes no builds between releases, so this builds the compiler first.

    That takes about ten minutes on a small machine, with the tests on top.
    """
    with tempfile.TemporaryDirectory() as temp:
        temp = pathlib.Path(temp)
        source, bootstrap, work, compiler = temp / "source", temp / "bootstrap", temp / "work", temp / "blood"
        subprocess.run(["git", "clone", "-q", "--depth", "1", BLOOD, source], check=True)
        commit = subprocess.run(
            ["git", "log", "-1", "--format=%H %cI"], cwd=source, check=True, capture_output=True, text=True
        ).stdout.strip()
        sha = commit.split()[0]
        tell(f"Blood commit [{sha[:12]}]({BLOOD}/commit/{sha}), {commit.split()[1]}")

        # Blood names the release that can build its newest code.
        seed = json.loads((source / ".github/release/seed.json").read_text())["tag"].removeprefix("v")
        install(seed)
        subprocess.run(["sh", "tools/stage-bootstrap-ws.sh", bootstrap], cwd=source, check=True)
        subprocess.run(
            ["blood", "build", "--dev", "blood.drive.main", "-o", compiler],
            cwd=bootstrap, env=blood_env(seed), check=True,
        )

        # A new compiler has no packages of its own to download yet, so its standard library and
        # packages become members of one workspace, next to this checkout.
        work.mkdir()
        shutil.copytree(source / "std", work / "std", symlinks=True)
        shutil.copytree(source / "pkg", work / "pkg", symlinks=True)
        shutil.copytree(ROOT, work / "plasmagram", ignore=shutil.ignore_patterns(".git", ".blood", "package.lock"))
        workspace = work / "plasmagram" / "workspace.blood"
        text = PIN.sub("", workspace.read_text())
        ours = re.findall(r'"([^"]+)"', re.search(r"members: \[(.*?)\]", text).group(1))
        ours = [str(pathlib.PurePosixPath("plasmagram", member)) for member in ours]
        listed = ", ".join(f'"{member}"' for member in ["std", "pkg/**", *ours])
        (work / "workspace.blood").write_text(re.sub(r"members: \[.*?\]", f"members: [{listed}]", text))
        workspace.unlink()
        shutil.copy(ROOT / "blood-lint.json", work)
        for member in ours:
            package = work / member / "package.blood"
            package.write_text(re.sub(r", source: (\.Blood|\.Path \{.*?\})", "", package.read_text()))

        env = {**blood_env("local"), "BLOOD_STD_STORE": "0"}
        failed = [
            verb for verb in ("check", "test")
            if subprocess.run([compiler, verb, *ours], cwd=work, env=env).returncode != 0
        ]
    if failed:
        tell(f"PlasmaGram does **not** work on it: {', '.join(failed)} failed")
        sys.exit(1)
    tell("PlasmaGram works on it: check and all tests pass")


def tell(line):
    """Prints a line, and puts it on the summary page when GitHub runs this."""
    print(line, flush=True)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(summary, "a") as page:
            page.write(line + "\n\n")


def use_version(version):
    old = pinned()
    install(version)
    pin(ROOT, version)
    for pattern in NAMES_THE_PIN:
        for path in ROOT.glob(pattern):
            text = path.read_text()
            if old in text:
                path.write_text(re.sub(rf"(?<![\d.]){re.escape(old)}(?![\d.]*\d)", version, text))
                print(f"updated {path.relative_to(ROOT)}")
    print(f"Moved from Blood {old} to {version}. Now add it to docs/blood-versions.md and CHANGELOG.md.")


match sys.argv[1:]:
    case ["newest"]:
        print(f"pinned {pinned()}\nnewest {newest()}")
    case ["try", version]:
        try_version(version)
    case ["use", version]:
        use_version(version)
    case ["next"]:
        try_next()
    case _:
        sys.exit(__doc__)
