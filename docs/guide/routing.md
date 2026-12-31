# Routing

You write one function that takes a `plasmagram.Flow`. It runs for every update, from top to bottom. The first route that fits takes the update, and the routes after it are skipped.

There is no `bot.use(...)`: you do not register handlers, you call them.

## Routes

```blood
fn routes(mut flow: plasmagram.Flow) fails { plasmagram.BadPattern, plasmagram.BadFilter } {
    // "/help" or "/start"
    flow.on_command(["help", "start"]) { _, hit => log(hit.command.args) }

    // Text that matches. `Pattern.any`, `Pattern.exact` and `Pattern.any_of` work too.
    let order = plasmagram.Pattern.regex("^order ([0-9]+)$")?
    flow.on_text(order) { _, hit => log(hit.found.text) }

    // A pressed inline button
    flow.on_button(plasmagram.Pattern.exact("buy")) { _, hit => log(hit.data) }

    // Filter strings
    flow.on(["message:photo", "::url"]) { _ => log("a photo or a link") }?

    // Any condition of your own
    flow.only_if(flow.event.is_in_chat(["group", "supergroup"])) { _ => log("from a group") }

    // Whatever is left
    flow.handle { _ => log("something else") }
}

fn log(text: str) {}
```

More routes: `on_chat`, `on_reaction`, `on_inline_query`, `on_chosen_result`, `on_game`, `on_checkout`, `on_shipping`, `unless`, `either`.

Real handlers call Telegram. See [the first bot](getting-started.md) for how the errors are turned into one type.

## Let the update go on

Call `pass` to run a route and still try the ones below.

```blood
fn logged(mut flow: plasmagram.Flow) {
    flow.handle { mut inner =>
        log("got an update")
        inner.pass()
    }
    flow.handle { _ => log("still runs") }
}
```

## The event

`flow.event` is the update plus your bot's account.

- `any_message()`, `any_chat()`, `any_chat_id()`, `any_message_id()`, `sender()` work for most kinds of update.
- `message()`, `callback_query()`, `inline_query()` and so on give one exact kind.

Each returns an `Option`.

## Errors

`Flow.guard` keeps failures of some routes inside. `Flow.alongside` runs two sets of routes at the same time. Whatever is not caught reaches the `on_failure` function you give `Robot.listen`.

A failure is something you return. A trap (such as reading past the end of a list) cannot be caught and stops the whole bot.

```blood
fn guarded(mut flow: plasmagram.Flow) {
    flow.guard<str>(
        { _, failure => log("$failure") },
        { mut inner => risky(mut inner) },
    )
}

fn risky(mut flow: plasmagram.Flow) -> Result<(), str> { .Err("broken") }
```

Next: [Messages, keyboards and files](messages.md)
