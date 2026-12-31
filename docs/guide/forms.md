# Forms

To ask several questions in a row, remember the answers so far. What is still missing tells you which question comes next. There is no separate system of states to learn.

```blood
@derive(std.Json, Eq, Show)
pub struct SignUp {
    pub is_open: bool = false
    pub name: Option<str> = .None
    pub age: Option<i64> = .None
}

pub enum SignUpFailed {
    Call(plasmagram.CallFailed)
    Memory(plasmagram.MemoryFailed)
}

impl std.Show for SignUpFailed {
    fn show(x: Self, mut s: str) {
        match x {
            .Call(failure) => s.push("$failure"),
            .Memory(failure) => s.push("$failure"),
        }
    }
}

/// Takes one more message into account. Gives back the form, and what to say next.
fn next_step(form: SignUp, text: str) -> (SignUp, str) {
    let filled = form.clone()
    if form.name.is_none() {
        filled.name = .Some(text.clone())
        return (filled, "Hi $text! How old are you?")
    }
    let .Some(age) = (try text.parse_i64()).ok() else { return (filled, "Please send a number.") }
    filled.age = .Some(age)
    filled.is_open = false
    (filled, "Thank you, you are signed up.")
}

fn sign_up(mut flow: plasmagram.Flow) -> Result<(), SignUpFailed> needs { plasmagram.Telegram, plasmagram.Shelf } {
    try {
        flow.remember<SignUp>(form_options(flow.event)) { mut flow, memory =>
            flow.on_command(["cancel"]) { _, hit =>
                memory.clear()?
                let _ = hit.message.say("Stopped.")?
            }?
            flow.on_command(["signup"]) { _, hit =>
                memory.set(SignUp { is_open: true })?
                let _ = hit.message.say("What is your name?")?
            }?
            let form = memory.get()? ?? SignUp {}
            flow.only_if(form.is_open) { mut flow =>
                flow.on_text(plasmagram.Pattern.any()) { _, hit =>
                    let (filled, answer) = next_step(form, hit.message.text ?? "")
                    memory.set(filled)?
                    let _ = hit.message.say(answer)?
                }?
            }?
        }?
        .Ok(())
    } catch {
        plasmagram.CallFailed.Refused(refused) => .Err(.Call(.Refused(refused.clone()))),
        plasmagram.CallFailed.Unreachable(lost) => .Err(.Call(.Unreachable(lost.clone()))),
        plasmagram.MemoryFailed.NoKey => .Err(.Memory(.NoKey)),
        plasmagram.MemoryFailed.Shelf(failed) => .Err(.Memory(.Shelf(failed.clone()))),
    }
}

/// One form for each person in each chat, so that people in a group do not fill in each other's.
fn form_options(event: plasmagram.Event) -> plasmagram.MemoryOptions<SignUp> {
    let key: Option<str> = match (event.any_chat_id(), event.sender()) {
        (.Some(chat), .Some(user)) => .Some("$chat:${user.id}"),
        _ => .None,
    }
    plasmagram.MemoryOptions<SignUp> { key: .Custom(key), prefix: "signup:" }
}
```

- An event without a chat or a sender, such as a channel post, has no key, and `memory.get` fails with `NoKey`. Put the form inside `flow.on_chat(["private", "group", "supergroup"])` if your bot is also in channels.
- When a handler fails, the form stays as it was, so the person can answer again.
- With `Shelf.InFolder`, people can go on with a form after a restart.
- `next_step` needs no Telegram, so it is easy to test:

```blood
test "the form asks again until it gets a number" {
    let (form, _) = next_step(SignUp { is_open: true }, "Ann")
    let (form, answer) = next_step(form, "old")
    assert answer == "Please send a number."
    let (form, _) = next_step(form, "30")
    assert form == SignUp { name: .Some("Ann"), age: .Some(30) }
}

test "the form runs from start to end" {
    provide { std.sys.MemFs, std.tasks.Tasks.Deterministic, plasmagram.Telegram.Fake, plasmagram.Shelf.InFolder("data") } {
        for text in ["/signup", "Ann", "30", "hello"] {
            plasmagram.Script.add("sendMessage", .Answer(r#"{"message_id":1,"date":0,"chat":{"id":7,"type":"private"}}"#))
            let _ = plasmagram.Flow.run(message_from_ann(text)) { mut flow => assert sign_up(mut flow).is_ok() }
        }
        // Nothing answers "hello", because the form is closed by then.
        assert plasmagram.Script.calls().len() == 3
    }
}

fn message_from_ann(text: str) -> plasmagram.Event {
    let message = plasmagram.Message {
        chat: plasmagram.Chat { id: 7, type: "private" },
        from: .Some(plasmagram.User { id: 7, first_name: "Ann" }),
        text: .Some(text.clone()),
    }
    if text.starts_with("/") {
        message.entities = .Some([plasmagram.MessageEntity { type: "bot_command", length: text.len().to_i64() }])
    }
    plasmagram.Event {
        update: plasmagram.Update { message: .Some(message) },
        account: plasmagram.BotFullInfo { id: 42 },
    }
}
```

Next: [Web Apps and logins](logins.md)
