# PlasmaGram

Build Telegram bots in [Blood](https://github.com/anomalyco/blood). A port of [grammY](https://github.com/grammyjs/grammY).

> [!WARNING]
> **This project is experimental.**
> Blood is not GA (generally available) yet. Both Blood and PlasmaGram may change in the future, including in ways that break your code. Do not use it in production.

This is the logic of a whole bot:

```blood
fn routes(mut flow: plasmagram.Flow) needs { plasmagram.Telegram } fails { plasmagram.CallFailed } {
    flow.on_command(["start"]) { _, hit =>
        let _ = hit.message.say("Hello! Say something.")?
    }?
    flow.on_text(plasmagram.Pattern.any()) { _, hit =>
        let _ = hit.message.say("You said: ${hit.message.text ?? ""}")?
    }?
}
```

<img src="docs/images/arcade.gif" width="360" alt="A chat with the demo bot: it shows a menu, plays tic-tac-toe on buttons until you win, and shows the score.">

## Run your first bot

You need Linux or an Apple Silicon Mac, with Git and Clang 16 or newer. Using another Blood version? See [which PlasmaGram fits it](docs/blood-versions.md).

1. Install Blood `0.0.30`, as shown on [Blood's GitHub page](https://github.com/anomalyco/blood).

2. Open [@BotFather](https://t.me/BotFather) in Telegram, send `/newbot`, and copy the token it gives you.

3. Run the [hello bot](examples/hello/main.blood) with your token:

   ```sh
   git clone https://github.com/siavashdelkhosh81/plasmagram.git
   cd plasmagram
   TELEGRAM_BOT_TOKEN=your-token blood run hello.main
   ```

When it prints `Listening as @your_bot`, send your bot `/start`. Press Ctrl+C to stop it.

Next, [make your own project](docs/guide/getting-started.md). It takes two files.

## What it does

- Every method and type of Bot API 10.5, with typed parameters and results
- Routing by command, text, button, filter string or any condition of your own
- Long polling and webhooks
- Uploads from a path, a URL or memory
- Sessions that survive a restart, in a folder or in your own storage
- Downloads of the files that users send
- Helpers for replies, long texts, safe HTML and Markdown, and buttons that carry values
- Waits and tries again when Telegram says that your bot sends too much
- Checks of logins from Web Apps and the Login Widget
- Reply keyboards, inline buttons and inline query results
- A fake Telegram, to test your bot without a network

## Known limits

- Blood's own TLS code has not been audited, and all calls to Telegram go through it.
- Uploads and downloads are held in memory. Rich messages cannot upload new files.
- Session storage in a folder is for one bot on one computer. There is no layer for a database yet.
- Blood's HTTP client cannot use a proxy.
- A trap in a handler, such as reading past the end of a list, stops the whole bot.
- It is new, and has not been used by many people or for long.
- There is no release yet. You install it from this repository.

## Docs

- [User guide](docs/guide/README.md)
- [Build a bot with an AI agent](docs/guide/ai-agents.md)
- [Contributing](CONTRIBUTING.md)
- [Security](SECURITY.md)
- [Changes](CHANGELOG.md)

## License

[MIT](LICENSE)
