# Sessions and webhooks

## Remembering things

`flow.remember` reads a value for this chat, runs your code, and saves it back.

```blood
@derive(std.Json, Copy, Eq, Show)
pub struct Visits {
    pub count: u64 = 0
}

fn count(mut flow: plasmagram.Flow) needs { plasmagram.Shelf } fails { plasmagram.MemoryFailed } {
    let options = plasmagram.MemoryOptions<Visits> { initial: .Some(Visits {}) }
    let edited: Result<(), plasmagram.MemoryFailed> = .Ok(())
    flow.remember<Visits>(options) { _, memory =>
        edited = try memory.edit({ visits => Visits { count: visits.count + 1 } })
    }?
    edited?
}
```

`Memory` has `get`, `set`, `edit` and `clear`. `remember_lazily` reads only when you ask.

The place values are kept is the `plasmagram.Shelf` service. Add one of these to your `provide` list:

- `plasmagram.Shelf.InFolder("data")` keeps them in a folder, one file for each. They survive a restart. Opening the folder can fail with `ShelfFailed`.
- `plasmagram.Shelf.InMemory(plasmagram.InMemoryOptions {})` forgets everything on restart. Good for tests.

`InFolder` is for one bot on one computer. For a database, write your own layer for `Shelf`: it has only `read`, `write` and `erase`. To make values expire, put `plasmagram.Shelf.Wrapped(plasmagram.WrapOptions { lifetime: .Some(std.time.seconds(86_400)) })` right after it.

With webhooks, two updates from one chat can be handled at the same time. Then the last one to finish wins, and the change of the other is lost.

## Webhooks

Instead of `Robot.listen`, Telegram can send updates to your web server. `plasmagram.Hook` takes a request and gives you the answer to send back. This works with any server.

```blood
fn on_request(
    body: str,
    secret: Option<str>,
    answer: (plasmagram.HookAnswer) -> (),
) -> Result<(), plasmagram.HookFailed<plasmagram.CallFailed>> needs { plasmagram.Robot, std.tasks.Tasks } {
    plasmagram.Hook.receive<plasmagram.CallFailed>(
        plasmagram.HookOptions { secret: .Some("a-long-random-string") },
        plasmagram.HookRequest { body: body.clone(), secret: secret.clone() },
        answer,
        { _ => .Ok(()) },
    )
}
```

A whole server with Blood's `http` package:

```blood
fn serve() needs {
    plasmagram.Robot,
    std.tasks.Tasks,
    std.sys.Net,
    std.sys.Poll,
    std.sys.Clock,
} fails { std.sys.IoError, http.RouteConflict } {
    // Listens on 127.0.0.1. Put a server with HTTPS, such as Caddy or nginx, in front of it.
    provide { Web } { http.serve(8080)? }
}

layer Web: http.App needs { plasmagram.Robot, std.tasks.Tasks } {
    fn routes(mut b: http.RouterBuilder) fails { http.RouteConflict } { b.add(.Post, "/telegram", 1)? }
    fn handle(mut req: http.Request) -> http.Response {
        let request = plasmagram.HookRequest.from_http(req)
        let reply = plasmagram.HookAnswer { status: 500 }
        // Log the failure here. This example drops it.
        let _ = on_request(request.body, request.secret, { answer => reply = answer.clone() })
        reply.into_http()
    }
}
```

- Put your routes where `{ _ => .Ok(()) }` is.
- Always set a secret. Without one, anyone who finds the address can send your bot fake updates.
- `secret` is the `X-Telegram-Bot-Api-Secret-Token` header. Give the same string to Telegram with `set_webhook_with`.
- With Blood's `http` package, use `plasmagram.HookRequest.from_http(request)` and `answer.into_http()`.
- A bot can listen or use a hook, not both.

Next: [Forms](forms.md)
