# Which PlasmaGram for which Blood

Blood is young, and a new version often breaks older code. Pick the PlasmaGram release that was tested with your Blood version (`blood --version`).

| PlasmaGram | Made for Blood | Also passes all tests on |
|---|---|---|
| `v0.1.0` | 0.0.28 | 0.0.30, 0.0.29, 0.0.27, 0.0.26 |
| `main` | 0.0.30 | 0.0.29, 0.0.28, 0.0.27, 0.0.26 |

- For a release newer than the ones listed here, open this page at its tag: the `main` row there is that release.
- **Made for** is the version in `workspace.blood`. New code is written and checked with it.
- **Also passes** means the same tests run on that version for every change. It is dropped when a newer Blood makes that impossible.
- Any other version is untested.

GitHub also tests PlasmaGram on Blood's newest commit once a day, under "next Blood" on the Actions page. That is an early warning, not a promise that unreleased Blood works.

## Use Blood 0.0.26

The library is the same, but `package.blood` is written a little differently. In [Getting started](guide/getting-started.md), take `source: .Blood, ` out of each `Grant`. Newer versions need it there, and 0.0.26 refuses it.

## Move a bot from Blood 0.0.26 to a newer version

1. In `package.blood`, set `toolchain: "0.0.30"` and add `source: .Blood, ` to each `Grant`.
2. Add `Dep { name: "tls", source: .Blood, caps: [.Fs] }`, and remove the grant for `["http", "tls"]`.
3. In `main`, add `tls.Unaudited,` above `http.ClientFetch(...)`. Since 0.0.27, Blood asks each program to choose its own TLS code. This is the same code as before, and it has not been audited.
4. Run `blood pkg update`.

From 0.0.27 or later, change only `toolchain` and run `blood pkg update`.

## Stay on one release

Name a release in your `package.blood`, so that a change here cannot break your bot:

```text
source: .Git { url: "https://github.com/siavashdelkhosh81/plasmagram.git", tag: "v0.1.0" } // x-release-please-version
```

`package.lock` then keeps the exact commit. Commit that file too. To move to another release, change the tag, set `toolchain` to its Blood version and run `blood pkg update`.
