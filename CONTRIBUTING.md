# Contributing

Bug reports and pull requests are welcome. For a large change, open an issue first.

## Set up

Install Blood 0.0.28 as in [Getting started](docs/guide/getting-started.md#1-install-blood). Then, in this folder:

```sh
blood check            # types
blood lint             # style
blood test             # all tests, no network needed
tools/check_docs.py    # the code in the README, the guide, the skill and its starter bot
```

GitHub runs the same four for every pull request, and repeats them on [older Blood versions that still work](docs/blood-versions.md).

## Rules

- Put tests next to the code, in `name_tests.blood`. A bug fix comes with a test that failed before.
- Give every public name a doc comment that says what it does, in plain words.
- Never put a bot token in code, tests, logs or issues.

## When Telegram adds something

`src/types` and `src/api/methods.blood` are written by hand and follow the [Bot API docs](https://core.telegram.org/bots/api).

1. Add the type or method, with Telegram's field names.
2. Add it to `src/types/every_type_tests.blood` or `src/api/every_method_tests.blood`.
3. For a new kind of update, add it to `src/context/event.blood`, `src/context/shortcuts_tests.blood` and `src/routing/filter_parts.blood`.
4. Note it in `CHANGELOG.md`.

## When Blood has a new version

```sh
tools/blood_version.py newest        # is there one?
tools/blood_version.py try VERSION   # does PlasmaGram work on it?
tools/blood_version.py use VERSION   # move this checkout to it
```

1. Fix what breaks. Blood's own upgrade notes are in `~/.blood/toolchains/vVERSION/share/migrations/UPGRADE.md`.
2. Put the old version in the `older` list in `.github/workflows/tests.yml` if it still works. Take out those that do not.
3. Update the `main` row in `docs/blood-versions.md`, and note the move in `CHANGELOG.md`.

`tools/blood_version.py next` does the same test on Blood's newest commit. It builds the compiler first, so it is slow.

## Release

Users install a Git tag, and their `package.lock` keeps its commit. So never move or reuse a tag.

1. Set `version` in `package.blood`.
2. In `CHANGELOG.md`, rename "Unreleased" to the version and date, and say which Blood version it is made for.
3. In `docs/blood-versions.md`, add a row for the release above the older ones. Put the new tag in `docs/guide/getting-started.md` and `skills/plasmagram/starter/package.blood`.
4. Merge that. When the checks on `main` are green, tag that commit: `git tag v0.1.0 && git push origin v0.1.0`.
