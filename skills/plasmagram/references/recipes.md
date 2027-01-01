# Recipes

Working code for the parts that are hard to guess. All of it compiles with Blood 0.0.30. Copy a part and change it.

- [Timers and work in the background](#timers-and-work-in-the-background)
- [Slow work, such as AI calls](#slow-work-such-as-ai-calls)
- [Calling a web API](#calling-a-web-api)
- [Groups: admins, replies, links, new members](#groups-admins-replies-links-new-members)
- [Files](#files)
- [Saving things under a key of your own](#saving-things-under-a-key-of-your-own)
- [Reading numbers and money](#reading-numbers-and-money)

Buttons, formatted text and long texts are in the guide's `messages.md`. Questions one after the other are in `forms.md`.

## Timers and work in the background

`Robot.run` handles one update at a time, so a handler must never sleep. Put the loop next to it in a `race`. State that both sides use goes in a `shareable service` with a lock.

```blood
@derive(Eq, Show)
pub struct Reminder {
    pub chat: i64
    /// When to send it, in milliseconds since 1970. Whole seconds would send it too early.
    pub due: i64
    pub text: str
}

pub shareable service Agenda {
    fn add(reminder: Reminder) -> ();
    fn waiting(chat: i64) -> Vec<Reminder>;
    /// Removes the reminders whose time has come, and returns them.
    fn take_due(now: i64) -> Vec<Reminder>;
}

pub layer Agenda.InMemory: Agenda {
    let kept: Shared<std.sync.Mutex<Vec<Reminder>>> = Shared.new_mutex([])
    defer release_agenda(move kept)

    fn add(reminder: Reminder) -> () { kept.with_mutex { mut kept => kept.push(reminder.clone()) } }
    fn waiting(chat: i64) -> Vec<Reminder> {
        kept.with_mutex { kept => kept.filter { reminder => reminder.chat == chat } }
    }
    fn take_due(now: i64) -> Vec<Reminder> {
        kept.with_mutex { mut kept =>
            let due = kept.filter { reminder => reminder.due <= now }
            kept = kept.filter { reminder => reminder.due > now }
            due
        }
    }
}

fn release_agenda(move kept: Shared<std.sync.Mutex<Vec<Reminder>>>) { Shared.release_mutex(move kept) }

/// Call this in `main` in place of `Robot.run`, with `Agenda.InMemory` in the `provide` list.
fn run_with_timer() -> u8 needs {
    plasmagram.Robot,
    plasmagram.Telegram,
    Agenda,
    std.tasks.Tasks,
    std.sys.Clock,
    std.sys.Stdio,
} {
    // The side that ends first stops the other one.
    race {
        { plasmagram.Robot.run({ mut flow => try remind(mut flow) }) },
        { deliver_forever() },
    }
}

fn deliver_forever() -> u8 needs { plasmagram.Telegram, Agenda, std.tasks.Tasks, std.sys.Clock, std.sys.Stdio } {
    while (try std.tasks.sleep(std.time.millis(500))).is_ok() {
        for reminder in Agenda.take_due(now_ms()) {
            let sent = try plasmagram.Telegram.send_message(.Num(reminder.chat), reminder.text)
            if sent is .Err(failure) { std.sys.Stdio.eprintln("A reminder was not sent: $failure") }
        }
    }
    0
}

fn now_ms() -> i64 needs { std.sys.Clock } { std.time.wall_ns() / 1_000_000 }

fn remind(mut flow: plasmagram.Flow) needs { plasmagram.Telegram, Agenda, std.sys.Clock } fails { plasmagram.CallFailed } {
    flow.on_command(["remind"]) { _, hit =>
        let .Some((seconds, text)) = read_delay(hit.command.args) else {
            let _ = hit.message.say("Write it like this: /remind 10m buy milk")?
            return
        }
        Agenda.add(Reminder { chat: hit.message.chat.id, due: now_ms() + seconds * 1000, text })
        let _ = hit.message.say("I will remind you.")?
    }?
}

/// Reads "10m buy milk" as 600 seconds and "buy milk". Safe for any text.
fn read_delay(args: str) -> Option<(i64, str)> {
    let line = args.trim().replace("\n", " ")
    let space = line.find(" ") ?? return .None
    let (delay, text) = (line[0..space].clone(), line[space..line.len()].trim().clone())
    let unit: i64 = if delay.ends_with("s") { 1 } else if delay.ends_with("m") { 60 } else if delay.ends_with("h") { 3600 } else { return .None }
    let .Some(count) = whole_number(delay[0..delay.len() - 1], 1, 10_000) else { return .None }
    .Some((count * unit, text))
}
```

Before real use: limit how many reminders one chat can have, and put a reminder back when sending fails with `.Unreachable`. `Agenda.InMemory` forgets everything on restart. To keep reminders, save them on the `Shelf`.

In tests, `std.sys.Clock.Test` is a clock that you move by hand: `std.sys.Clock.Test.advance(std.time.seconds(600))`.

## Slow work, such as AI calls

A handler that waits 20 seconds for an answer keeps everybody else waiting. Hand the work to workers. Each chat always goes to the same worker, so its messages stay in order, and the worker can remember the chat in a plain `Map`.

```blood
pub struct Question {
    pub chat: i64
    pub text: str
}

/// One thing that was said. The role is "user" or "assistant", as most AI services want it.
@derive(std.Json)
pub struct Turn {
    pub role: str
    pub content: str
}

/// So many chats can wait for an answer at the same time.
priv const WORKERS: u64 = 16
/// So many questions can wait for one worker.
priv const LONGEST_QUEUE: u64 = 50
/// So many turns of a chat are remembered.
priv const REMEMBERED: u64 = 10

/// Call this in `main` in place of `Robot.run`.
fn run_with_workers() -> u8 needs {
    plasmagram.Robot,
    plasmagram.Telegram,
    http.Client,
    std.tasks.Tasks,
    std.sys.Stdio,
} {
    let lanes = Vec.new_linear<std.sync.Channel<Question>>()
    for _ in 0..WORKERS { lanes.push_linear(std.sync.Channel<Question>.new(LONGEST_QUEUE)) }
    let status: u8 = 0
    scope {
        let workers = Vec.new_linear()
        for i in 0..WORKERS { workers.push_linear(fork { answer_forever(lanes[i]) }) }
        status = plasmagram.Robot.run({ mut flow => try hand_over(mut flow, lanes) })
        for i in 0..WORKERS { std.sync.Channel.close(lanes[i]) }
        Vec.drain_with(move workers) { move worker => std.tasks.Task.join_ok(move worker) }
    }
    Vec.drain_with(move lanes) { move lane => std.sync.Channel.release(move lane) }
    status
}

/// The routes. They only pass the message on, so they are always quick.
fn hand_over(
    mut flow: plasmagram.Flow,
    lanes: Vec<std.sync.Channel<Question>>,
) needs { plasmagram.Telegram } fails { plasmagram.CallFailed } {
    flow.on_text(plasmagram.Pattern.any()) { _, hit =>
        let .Some(text) = hit.message.text else { return }
        let chat = hit.message.chat.id
        let sent = lanes[chat.abs().to_u64() % WORKERS].try_send(Question { chat, text: text.clone() })
        if sent.is_err() { let _ = hit.message.say("Too many questions at once. Please try again later.")? }
    }?
}

fn answer_forever(lane: std.sync.Channel<Question>) needs {
    plasmagram.Telegram,
    http.Client,
    std.tasks.Tasks,
    std.sys.Stdio,
} {
    let chats: Map<i64, Vec<Turn>> = Map.new()
    while (try lane.recv()) is .Ok(question) {
        let turns = chats.lookup(question.chat) ?? []
        turns.push(Turn { role: "user", content: question.text.clone() })
        let found = ask_while_typing(question.chat, turns)
        let answer = found ?? "Sorry, I could not find an answer. Please try again."
        // A question without an answer is not remembered.
        if found.is_some() {
            turns.push(Turn { role: "assistant", content: answer.clone() })
            if turns.len() > REMEMBERED { turns = turns.slice(turns.len() - REMEMBERED, turns.len()) }
            chats.insert(question.chat, move turns)
        }
        // Cuts the text into as many messages as it needs.
        let sent = try plasmagram.Telegram.send_long_message(.Num(question.chat), answer)
        if sent is .Err(failure) { std.sys.Stdio.eprintln("An answer was not sent: $failure") }
    }
}

/// Shows "typing" until the answer is there. Keep a `race` in a function of its own.
fn ask_while_typing(chat: i64, turns: Vec<Turn>) -> Option<str> needs {
    plasmagram.Telegram,
    http.Client,
    std.tasks.Tasks,
} {
    race {
        { (try ask(turns)).ok() },
        { keep_typing(chat) },
    }
}

fn keep_typing(chat: i64) -> Option<str> needs { plasmagram.Telegram, std.tasks.Tasks } {
    loop {
        // Only a hint for the reader, so a failure does not matter.
        let _ = try plasmagram.Telegram.send_chat_action(.Num(chat), "typing")
        if (try std.tasks.sleep(std.time.seconds(4))).is_err() { break .None }
        continue()
    }
}
```

## Calling a web API

`http.Client` comes from `http.ClientFetch`, which `main` provides already. For an `http://` address, set `allow_http` and `allow_private_ips` there too.

```blood
@derive(std.Json)
struct Ask {
    model: str
    messages: Vec<Turn>
}

/// Only the fields you need. The others are skipped. Use `Option` for one that can be missing.
@derive(std.Json)
struct Answer {
    text: str
}

pub struct ApiFailed {
    pub reason: str
}

fn ask(turns: Vec<Turn>) -> str needs { http.Client } fails { ApiFailed } {
    try {
        let request = http.ClientRequest.post("https://api.example.com/v1/ask")
            .with_bearer("your-key")?
            .with_json_body(std.json.encode(Ask { model: "a-model", messages: turns.clone() }))
        request.timeout = http.ClientTimeout { connect_ms: 10_000, headers_ms: 60_000, total_ms: 60_000, idle_ms: 60_000 }
        let response = http.Client.execute(request)?.filter_status_ok()?
        std.json.decode<Answer>(response.body.to_str()?)?.text.clone()
    } catch {
        // Do not send the reason to users. It can hold private addresses.
        _ => fail ApiFailed { reason: "the API gave no usable answer" }
    }
}
```

## Groups: admins, replies, links, new members

```blood
fn moderate(mut flow: plasmagram.Flow) needs { plasmagram.Telegram, std.sys.Clock } fails { plasmagram.CallFailed } {
    flow.on_command(["mute"]) { _, hit =>
        if !is_admin(hit.message)? {
            let _ = hit.message.reply("Only admins can do that.")?
            return
        }
        // A message inside a message is `Nested`. `get` takes it out.
        let .Some(spam) = hit.message.reply_to_message else {
            let _ = hit.message.reply("Send this as a reply to a message.")?
            return
        }
        let .Some(user) = spam.get().from else { return }
        let options = plasmagram.RestrictChatMemberOptions { until_date: .Some(now_ms() / 1000 + 3600) }
        let silent = plasmagram.ChatPermissions { can_send_messages: .Some(false) }
        let _ = plasmagram.Telegram.restrict_chat_member_with(.Num(hit.message.chat.id), user.id, silent, options)?
    }?

    // Use `any_message` to look at edited messages too. A link can be added later.
    flow.on_value(flow.event.any_message()) { _, message =>
        if has_link(message) {
            if !is_admin(message)? {
                let _ = plasmagram.Telegram.delete_message(.Num(message.chat.id), message.message_id)?
            }
        }
        for user in message.new_chat_members ?? [] {
            let _ = message.say("Welcome, ${user.first_name}!")?
        }
    }?
}

fn is_admin(message: plasmagram.Message) -> bool needs { plasmagram.Telegram } fails { plasmagram.CallFailed } {
    // An admin who hides their name writes as the group itself.
    if message.sender_chat is .Some(sender) { return sender.id == message.chat.id }
    let .Some(user) = message.from else { return false }
    let member = plasmagram.Telegram.get_chat_member(.Num(message.chat.id), user.id)?
    member.status == "creator" || member.status == "administrator"
}

/// Telegram marks links for you, also those hidden behind words and those under a photo.
fn has_link(message: plasmagram.Message) -> bool {
    let entities = message.entities.clone() ?? message.caption_entities.clone() ?? []
    for entity in entities {
        if entity.type == "url" || entity.type == "text_link" { return true }
    }
    false
}
```

In a group with topics, `reply_to_message` can be the notice that opened the topic (`forum_topic_created` is set) and not a real reply.

The bot must be an admin of the group for this. To see all messages of a group, it must be an admin, or have privacy mode turned off in @BotFather.

## Files

```blood
/// Passes on any kind of message: text, photo, voice, file. Returns the id of the copy.
fn pass_on(message: plasmagram.Message, to: i64) -> i64 needs { plasmagram.Telegram } fails { plasmagram.CallFailed } {
    plasmagram.Telegram.copy_message(.Num(to), .Num(message.chat.id), message.message_id)?.message_id
}

fn send_table(chat: i64, rows: Vec<Vec<str>>) needs { plasmagram.Telegram } fails { plasmagram.CallFailed } {
    let table = ""
    for row in rows { table.push(csv_line(row)) }
    let file = plasmagram.Upload.from_bytes(std.bytes.of_str(table)).with_file_name("table.csv")
    let _ = plasmagram.Telegram.send_document(.Num(chat), .New(file))?
}

fn csv_line(values: Vec<str>) -> str {
    let quoted = [quoted_value(value) for value in values]
    "${std.text.join(quoted, ",")}\n"
}

fn quoted_value(value: str) -> str {
    let inside = value.replace("\"", "\"\"")
    "\"$inside\""
}
```

To read a file that a user sent: `plasmagram.Telegram.download(file_id)`.

`std.sys.Fs` has no call that adds to the end of a file. Read it, and write it again as a whole:

```blood
fn add_line(path: str, line: str) needs { std.sys.Fs } fails { std.sys.IoError, std.Malformed } {
    let table = if std.sys.Fs.exists(path)? { std.sys.Fs.read_text(path)? } else { "" }
    table.push(line)
    // Never leaves half a file behind.
    std.sys.Fs.write_atomic(path, std.bytes.of_str(table))?
}
```

## Saving things under a key of your own

`flow.remember` is for the person or the chat of the event. To look something up by another id, use the `Shelf` itself. This remembers who wrote a message that the bot passed on to a team, so that an answer can go back:

```blood
@derive(std.Json, Eq, Show)
pub struct Customer {
    pub chat: i64
    pub name: str
}

fn save_customer(team: i64, copy_id: i64, customer: Customer) needs { plasmagram.Shelf } fails { plasmagram.ShelfFailed } {
    plasmagram.Shelf.write("copy:$team:$copy_id", std.json.encode(customer))?
}

fn customer_of(team: i64, copy_id: i64) -> Option<Customer> needs { plasmagram.Shelf } fails { plasmagram.ShelfFailed } {
    let .Some(saved) = plasmagram.Shelf.read("copy:$team:$copy_id")? else { return .None }
    (try std.json.decode<Customer>(saved)).ok()
}
```

`plasmagram.Shelf.erase(key)` removes it.

## Reading numbers and money

Too large a number, a cut inside a letter such as `é`, or a position past the end stops the whole bot. Check first.

```blood
/// The number in this text, when it is one and lies between the two limits.
fn whole_number(text: str, lowest: i64, highest: i64) -> Option<i64> {
    // `parse_i64` also takes "-5" and "+5".
    for i in 0..text.len() {
        if text.byte(i) < '0' || text.byte(i) > '9' { return .None }
    }
    let number = (try text.parse_i64()).ok()?
    if number < lowest || number > highest { return .None }
    .Some(number)
}

/// Reads "12.5" as 1250 cents. Never use `f64` for money.
fn cents(text: str) -> Option<i64> {
    let parts = text.split(".")
    if parts.len() > 2 { return .None }
    let whole = whole_number(parts[0], 0, 1_000_000)?
    if parts.len() == 1 { return .Some(whole * 100) }
    let part = whole_number(parts[1], 0, 99)?
    match parts[1].len() {
        1 => .Some(whole * 100 + part * 10),
        2 => .Some(whole * 100 + part),
        _ => .None,
    }
}

fn money(cents: i64) -> str {
    let rest = cents % 100
    if rest < 10 { "${cents / 100}.0$rest" } else { "${cents / 100}.$rest" }
}

test "numbers and money" {
    assert read_delay("10m buy milk") == .Some((600, "buy milk"))
    for bad in ["", "10m", "m x", "é x", "5é x", "-5m x", "99999999999999999999h x"] { assert read_delay(bad).is_none() }
    assert cents("12.5") == .Some(1250)
    assert cents("7.05") == .Some(705)
    for bad in ["", ".", "1.234", "1.-5", "1.-0", "-0.50", "+5", "é", "99999999999999999999"] { assert cents(bad).is_none() }
    assert money(705) == "7.05"
    assert csv_line(["a, \"b\"", "c"]) == "\"a, \"\"b\"\"\",\"c\"\n"
}
```
