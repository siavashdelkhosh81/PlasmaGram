#!/usr/bin/env python3
"""Type checks every ```blood block in the README, the user guide and the skill, and runs their tests.
Does the same with the starter bot of the skill.

Each page becomes a small package that depends on the library in this checkout. The blocks of a
page go into one file, so names must not clash within a page.

Then it follows docs/guide/getting-started.md like a new user, with the library as a Git
dependency. Blood is stricter about what a package may touch there than inside one workspace.
"""
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
CAPS = "[.Clock, .Fs, .Net, .Process, .Random, .Scheduler]"

pages = [ROOT / "README.md"] + sorted(ROOT.glob("docs/guide/*.md")) + sorted(ROOT.glob("skills/**/*.md"))
with tempfile.TemporaryDirectory() as temp:
    work = pathlib.Path(temp)
    shutil.copytree(ROOT / "src", work / "plasmagram" / "src")
    shutil.copy(ROOT / "package.blood", work / "plasmagram")
    members = ["plasmagram"]
    for page in pages:
        blocks = re.findall(r"^```blood\n(.*?)^```$", page.read_text(), re.M | re.S)
        if not blocks:
            continue
        name = ("docs_" + page.parent.name + "_" + page.stem).lower().replace("-", "_")
        code = "\n".join(blocks)
        own = re.search(r"^namespace (\w+)$", code, re.M)
        if own:
            name = own.group(1)
        code = f"namespace {name}\n\n" + re.sub(r"^namespace \w+\n", "", code, flags=re.M)
        member = work / name
        member.mkdir()
        (member / "main.blood").write_text(code)
        (member / "package.blood").write_text(
            f'Package {{\n    name: "{name}"\n    src: "."\n    deps: [\n'
            f'        Dep {{ name: "plasmagram", source: .Path {{ path: "../plasmagram" }}, caps: {CAPS} }}\n'
            f'        Dep {{ name: "http", source: .Blood, caps: {CAPS} }}\n'
            '        Dep { name: "tls", source: .Blood, caps: [.Fs] }\n    ]\n}\n'
        )
        members.append(name)
        print(f"{page.relative_to(ROOT)}: {len(blocks)} block(s)")
    # The starter gets the library from GitHub. Here it must get the one in this checkout.
    starter = work / "starter"
    shutil.copytree(ROOT / "skills/plasmagram/starter", starter)
    for file in starter.glob("*.blood"):
        file.write_text(file.read_text().replace("mybot", "starter"))
    manifest = (starter / "package.blood").read_text()
    manifest, found = re.subn(r"source: \.Git \{.*?\}", 'source: .Path { path: "../plasmagram" }', manifest)
    if found != 1:
        sys.exit("the starter does not get plasmagram from GitHub")
    # Only the workspace may set these, so nothing compiles them here. They must equal the guide's.
    grants = re.compile(r"^    grants: \[\n.*?^    \]\n", re.M | re.S)
    if grants.findall(manifest) != grants.findall((ROOT / "docs/guide/getting-started.md").read_text()):
        sys.exit("the grants of the starter and of getting-started.md differ")
    manifest = re.sub(r"^    toolchain: .*?\n|^    grants: \[\n.*?^    \]\n", "", manifest, flags=re.M | re.S)
    (starter / "package.blood").write_text(manifest)
    members.append("starter")
    print("skills/plasmagram/starter")
    workspace = (ROOT / "workspace.blood").read_text()
    listed = ", ".join(f'"{m}"' for m in members)
    (work / "workspace.blood").write_text(re.sub(r"members: \[.*?\]", f"members: [{listed}]", workspace))
    for command in (["pkg", "lock"], ["check"], ["test"] + members[1:]):
        if subprocess.run(["blood", *command], cwd=work).returncode != 0:
            sys.exit(f"blood {command[0]} failed")

    print("docs/guide/getting-started.md, as a new project", flush=True)
    library = work / "library"
    shutil.copytree(ROOT, library, ignore=shutil.ignore_patterns(".git", ".blood"))
    git = ["git", "-c", "user.name=docs", "-c", "user.email=docs@localhost", "-c", "commit.gpgsign=false"]
    for command in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "docs"]):
        subprocess.run([*git, *command], cwd=library, check=True)
    guide = (ROOT / "docs/guide/getting-started.md").read_text()
    manifest = re.search(r"^```text manifest\n(.*?)^```$", guide, re.M | re.S).group(1)
    manifest, urls = re.subn(r'url: "[^"]*/plasmagram\.git", tag: "[^"]*"', f'url: "{library.as_uri()}", branch: "main"', manifest)
    if urls != 1:
        sys.exit("the manifest in getting-started.md does not name the library once")
    pin = re.search(r'toolchain: "[^"]*"', workspace).group(0)
    project = pathlib.Path(temp + "_project")
    project.mkdir()
    try:
        (project / "package.blood").write_text(re.sub(r'toolchain: "[^"]*"', pin, manifest))
        (project / "main.blood").write_text(re.search(r"^```blood\n(.*?)^```$", guide, re.M | re.S).group(1))
        for command in (["pkg", "lock"], ["check"]):
            if subprocess.run(["blood", *command], cwd=project).returncode != 0:
                sys.exit(f"blood {command[0]} failed in a new project")
    finally:
        shutil.rmtree(project)
