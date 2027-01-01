# Getting started

You will run a small bot first, then make a project of your own.

## 1. Install Blood

PlasmaGram is built with Blood `0.0.30`. You need Git and Clang 16 or newer. Blood runs on Linux and Apple Silicon Macs. Windows is experimental. Using another Blood version? See [which PlasmaGram fits it](../blood-versions.md).

```sh
curl -fsSL https://blood-lang.org/install.sh | sh -s -- --version 0.0.30
export PATH="$HOME/.blood/bin:$PATH"
```

## 2. Get a token

Open [@BotFather](https://t.me/BotFather) in Telegram, send `/newbot`, and answer its questions. It gives you a token. Put it in your terminal:

```sh
export TELEGRAM_BOT_TOKEN=your-token
```

Whoever has the token controls the bot. Keep it out of your code and out of git.

## 3. Run the hello bot

```sh
git clone https://github.com/siavashdelkhosh81/plasmagram.git
cd plasmagram
blood run hello.main
```

The first run builds everything, so it takes a little longer. When it prints `Listening as @your_bot`, send your bot `/start`. Press Ctrl+C to stop it.

## 4. Make your own project

```sh
cd ..
blood new mybot
cd mybot
```

Replace `package.blood` with this:

```text manifest
Package {
    name: "mybot"
    version: "0.1.0"
    entry: "mybot.main"
    toolchain: "0.0.30"
    deps: [
        Dep {
            name: "plasmagram"
            source: .Git { url: "https://github.com/siavashdelkhosh81/plasmagram.git", tag: "v0.1.0" } // x-release-please-version
            caps: [.Clock, .Fs, .Net, .Process, .Random, .Scheduler, .Stdio]
        }
        Dep { name: "http", source: .Blood, caps: [.Clock, .Fs, .Net, .Process, .Random, .Scheduler] }
        Dep { name: "tls", source: .Blood, caps: [.Fs] }
    ]
    grants: [
        Grant { source: .Blood, via: ["http", "schedule"], caps: [.Clock] }
        Grant { source: .Blood, via: ["http", "tls.io"], caps: [.Fs, .Net] }
    ]
}
```

Blood asks you to list what each package may touch (network, files, clock, terminal). That is what `caps` and `grants` do.

Replace `main.blood` with this. It is the hello bot again:

```blood
namespace mybot

pub fn main() -> u8 fails { plasmagram.EmptyToken } {
    provide { std.sys.Host, std.tasks.PoolTasks, http.DnsLookup } {
        let .Some(token) = std.sys.Env.var("TELEGRAM_BOT_TOKEN") else {
            std.sys.Stdio.eprintln("Set TELEGRAM_BOT_TOKEN first.")
            return 2
        }
        provide {
            tls.Unaudited,
            http.ClientFetch(http.ClientFetchConfig {}),
            plasmagram.Telegram.Live(plasmagram.TelegramOptions { token }),
            plasmagram.Robot.Live(plasmagram.RobotOptions {}),
        } {
            plasmagram.Robot.run({ mut flow => try routes(mut flow) })
        }
    }
}

/// Runs once for every update, from top to bottom. The first route that fits wins.
fn routes(mut flow: plasmagram.Flow) needs { plasmagram.Telegram } fails { plasmagram.CallFailed } {
    flow.on_command(["start"]) { _, hit =>
        let _ = hit.message.say("Hello! Say something.")?
    }?
    flow.on_text(plasmagram.Pattern.any()) { _, hit =>
        let _ = hit.message.say("You said: ${hit.message.text ?? ""}")?
    }?
}
```

`main` connects your bot to Telegram, and stays the same as your bot grows. Your bot's logic goes in `routes`.

Download the packages and run it:

```sh
blood pkg lock
blood run
```

`package.lock` keeps the exact versions you got. To move to a newer release, change the `tag` and run `blood pkg update plasmagram`.

To make a program that you can copy to a server, run `blood build mybot.main --release -o ./mybot`.

## If it does not work

| It prints | What to do |
|---|---|
| `Set TELEGRAM_BOT_TOKEN first.` | Set the token in the same terminal, as in step 2. |
| `401: Unauthorized` or `404: Not Found` | The token is wrong. Copy it from @BotFather again. |
| `409: Conflict` | Another copy of the bot is running. Stop it first. |
| `Trying again.` | It cannot reach Telegram. Check your network, and look at the token for spaces or line breaks. |

**Behind a proxy?** Blood's HTTP client cannot use one. Run a local relay to `https://api.telegram.org`, pass its address as `TelegramOptions { token, root }`, and use `http.ClientFetchConfig { allow_http: true, allow_private_ips: true }`.

Next: [Routing](routing.md)
