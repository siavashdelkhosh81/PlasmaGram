# Blood Arcade

A demo bot built with PlasmaGram: tic-tac-toe on inline buttons, dice, darts and a score.

You need [Blood 0.0.30](../../docs/guide/getting-started.md#1-install-blood). From the repository's root folder:

```sh
blood pkg lock
blood build arcade.main -o ./arcade
TELEGRAM_BOT_TOKEN=... ./arcade
```

Blood's HTTP client cannot use a proxy. Where you need one, run a local relay to
`https://api.telegram.org` and set `PLASMAGRAM_API_ROOT=http://127.0.0.1:<port>`.

Scores are kept in memory, so they reset when the bot restarts.
