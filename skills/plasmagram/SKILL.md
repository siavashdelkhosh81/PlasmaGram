---
name: plasmagram
description: Build or change a Telegram bot written in the Blood language with the PlasmaGram library. Use when code imports plasmagram, or the user wants a Telegram bot in Blood.
---

# Building Telegram bots with PlasmaGram

Blood is new, and you know little about it. Do not guess syntax or names. Start from the working bot in `starter/`, change it step by step, and compile often.

## 1. Start

Blood `0.0.30`, Git and Clang 16 or newer are needed. To install Blood: `curl -fsSL https://blood-lang.org/install.sh | sh -s -- --version 0.0.30`, then add `~/.blood/bin` to `PATH`.

For a new bot, copy the starter. `SKILL` is the folder of this file, and `teashop` is the name of the bot (small letters and digits):

```sh
cp -r "$SKILL/starter/." . && sed -i.old 's/mybot/teashop/g' *.blood .gitignore && rm -f *.old .gitignore.old
blood pkg lock && blood check && blood test
```

This must pass before you change anything. The first time it builds everything, which can take a few minutes. Then read the four files. They show commands, buttons, saved data for each person, and tests.

- `main.blood` starts the bot. You rarely change it.
- `bot.blood` has the routes and the logic. Your work goes here.
- `bot_tests.blood` has events to copy for your own tests.

## 2. Look things up

| You need | Look at |
|---|---|
| Timers, slow work, AI and web APIs, group admins, files, money | [references/recipes.md](references/recipes.md). Read it before you write any of these yourself. |
| Blood syntax | The mistakes below, then `blood guide language` and `blood guide std` |
| A function of PlasmaGram | `blood map --sig 'plasmagram.Flow.*'` |
| Docs and fields of one name | `blood show --docs plasmagram.Message` |
| The PlasmaGram guide | `blood pkg info plasmagram` prints a `cached:` folder. The guide is in its `docs/guide/`: `messages.md`, `forms.md`, `routing.md`, `sessions-and-webhooks.md`, `testing.md`, `logins.md`. |

`map` and `show` work only inside a project that has a `package.blood` and a `.blood` file, so copy the starter first.

## 3. Write the routes

- One function runs for every update, from top to bottom. The first `flow.` route that fits wins. **Code outside of a route always runs**, also after a route that fitted. Put a last resort, such as a help text, in `flow.handle { _ => ... }` at the end.
- A route ends in `}?` only when something inside of it can fail. Inside of a route, `flow` from outside cannot be used. Take the one that the closure gets, `{ mut flow, hit => ... }`, or copy what you need into a `let` before the route.
- There is no `bot.on`, `bot.use`, `ctx.reply` or `await`.
- Answer with `hit.message.say(text)` or `hit.message.reply(text)`. Everything else is on `plasmagram.Telegram`, in snake case: `sendPhoto` is `send_photo(chat, photo)`. Optional parameters go in the `_with` form: `send_photo_with(chat, photo, plasmagram.SendPhotoOptions { caption: .Some("Hi") })`.
- Text after a command is `hit.command.args`.
- Make buttons with `button_data("buy", ["42"])` and take them with `flow.on_data("buy", 1)`. Answer every press, as `stop_spinner` in the starter does.
- `on_text` also takes captions. Then `hit.message.text` is `.None`.
- Without a `key`, `flow.remember` keeps one value for the whole chat, so everybody in a group shares it. The starter shows a key for each person.
- A new kind of failure goes into `BotFailed`, the `catch` in `routes`, and the `fails` of `handle`.
- With `parse_mode`, put every text that comes from a user through `plasmagram.escape_html`.

## 4. Never crash, never block

- A trap stops the whole bot for everybody, and nothing can catch it: a position past the end of a list, a number that is too large, a division by zero, or a cut inside a letter such as `é`. Users can send anything. Use `.get_cloned(i)`, check the limits before you calculate, and cut texts only at a position that `find` gave you.
- The bot handles one update at a time. A handler that waits stops everybody else. For timers and slow calls, use the recipes. When Telegram says "too many requests", `Telegram.Patient` in `main` waits up to 60 seconds, and everybody waits with it. For a busy bot, set `longest_wait_seconds` lower.
- When a route fails, `Robot.run` logs it and goes on with the next update. What `flow.remember` changed in that route is not saved.

## 5. Try it

Test the logic with `blood test`. Then run the real program against a pretend Telegram. You need no token and no server of your own:

```sh
blood build teashop.main -o ./teashop
python3 "$SKILL/scripts/try_bot.py" ./teashop <<'TALK'
7: /start
7: milk
7 press Delete 1
8: /list
restart
7: /list
TALK
```

It prints every call that the bot makes, and `THE BOT STOPPED` after a crash. The bot gets the address of the pretend Telegram in `PLASMAGRAM_API_ROOT`, which the starter reads. It runs in an empty folder of its own, or in the one you give with `--folder`. The tool can also do groups, admins, replies, photos and waiting: `python3 "$SKILL/scripts/try_bot.py" --help`. Try wrong input too.

**Do not start the bot in any other way unless the user asks for it.** `TELEGRAM_BOT_TOKEN` may already be set to the token of a real bot with real users. `try_bot.py` replaces it.

Finish with `blood check`, `blood test` and `blood lint`. Then tell the user how to run it: get a token from [@BotFather](https://t.me/BotFather), `export TELEGRAM_BOT_TOKEN=...`, `blood run`. Never print a token or write it into a file.

## Mistakes that agents make in Blood

| Wrong | Right |
|---|---|
| `let mut x = 1` | `let x = 1`. It can change. |
| `"a" + b` | `"a$b"`, `"a${b.name}"`, or `text.push(b)` |
| `fn f() fails { E } needs { S } -> T` | `fn f() -> T needs { S } fails { E }` |
| `f(options)` when `f` takes `move` | `f(move options)` or `f(options.clone())`. A parameter of your own that you give away must be `move options: T`. |
| Giving away the same value twice, or in a loop | `.clone()` it |
| Returning or storing a field of something borrowed | `.clone()` it |
| `result ?? other` on a `Result` | `??` works on an `Option`, and on a call that `fails`. For a `Result`: `result.ok() ?? other`. |
| `let r = try f()` when `f` has two or more failure types | `let r: Option<T> = try f()`, or `try { f()? } catch { ... }` |
| `a ?? b` when `b` is an `Option` too | `if a.is_some() { a } else { b }` |
| `try f().ok()` | `(try f()).ok()` |
| `try f()` when `f` returns a `Result` or cannot fail | Just `f()` |
| `if try f() is .Err(e) { ... }` | `let done = try f()`, then `if done is .Err(e) { ... }` |
| `match list.filter { ... } { ... }` | `match list.filter({ ... }) { ... }` |
| `.unwrap()`, `as`, `x == .None`, `.Some(ref x)` | `??` or `let .Some(x) = y else { return }`, `.to_i64()`, `x is .None`, `.Some(x)` |
| `"$item"` on an enum of your own, for users | It shows `Product.Tea`. Write a function that gives the name. |
| `let x = if a { .Some(1) } else { .None }` | Say the type: `let x: Option<i64> = ...` |
| `let numbers = [1, 2]`, `f([event])` when `f` takes a `Vec` | `let numbers: Vec<i64> = [1, 2]` |
| `for x in list { if x.id == id { return .Some(x) } }` | `return .Some(x.clone())` |
| `type Names = Vec<str>` | Write the whole type, or make a struct. |
| `main` without `tls.Unaudited`, or `Grant { via: ... }`, as in code for Blood 0.0.26 and older | `tls.Unaudited,` above `http.ClientFetch(...)`, and `Grant { source: .Blood, via: ... }`. Copy both files from the starter. |
| `let _ = fork { ... }` | Tasks, channels and locks must be ended by hand. Copy the recipe. |
| The same name in two files | One package is one namespace. Names must differ, also names of tests. |
| `provide { Telegram.Fake }` in a helper of a test | Put it in the `test`, and `needs { plasmagram.Telegram, plasmagram.Script }` on the helper. |

In tests, `std.sys.Stdio.Null` stands in for the terminal, `std.sys.MemFs` for the disk and `std.sys.Clock.Test` for the clock. Give each service once: `std.sys.Host` already holds all of them. Do not put many events or messages in one list, because they are too big for the stack. Make each one where you use it. Write `assert a == b`, which shows both values when it fails.

The compiler prints a `hint` with most errors. It is usually right. Fix the first error first.
