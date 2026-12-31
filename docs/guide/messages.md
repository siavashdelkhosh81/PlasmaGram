# Messages, keyboards and files

## Calling Telegram

Each Bot API method is a function on `plasmagram.Telegram`, in snake case: `sendMessage` is `send_message`. Required parameters are arguments. For optional ones use the `_with` form and an options struct.

```blood
fn answer(chat: plasmagram.ChatId) needs { plasmagram.Telegram } fails { plasmagram.CallFailed } {
    let _ = plasmagram.Telegram.send_message(chat, "Hi")?

    let options = plasmagram.SendMessageOptions { parse_mode: .Some("HTML") }
    let sent = plasmagram.Telegram.send_message_with(chat, "<b>Hi</b>", options)?
}
```

`ChatId` is `.Num(123)` or `.Name("@channel")`.

A call fails with `CallFailed`: `.Refused` (Telegram said no, with a code and a description) or `.Unreachable` (no usable answer).

## Answering a message

`say` sends to the same chat, and to the same topic if there is one. `reply` also shows the message that it answers.

```blood
fn thank(message: plasmagram.Message) needs { plasmagram.Telegram } fails { plasmagram.CallFailed } {
    let _ = message.say("Thank you!")?
    let _ = message.reply("This one is great.")?
}
```

Both have a `_with` form that takes `SendMessageOptions`.

A few large or rare parts, such as `message.reply_to_message` and `message.external_reply`, have the type `Nested`. Call `.get()` on them to read the value.

## Bold, links and text from users

Set `parse_mode` to `HTML` or `MarkdownV2`. Then put every text that you did not write yourself through `escape_html` or `escape_markdown`. Without it, a name such as `<3` makes the call fail.

```blood
fn greet_user(message: plasmagram.Message, name: str) needs { plasmagram.Telegram } fails { plasmagram.CallFailed } {
    let options = plasmagram.SendMessageOptions { parse_mode: .Some("HTML") }
    let _ = message.say_with("Hello <b>${plasmagram.escape_html(name)}</b>!", options)?
}
```

In MarkdownV2, use `escape_markdown_code` inside backticks and `escape_markdown_link` for the address of a link.

## Long texts

A message holds up to 4096 characters. `plasmagram.Telegram.send_long_message(chat, text)` sends as many messages as it takes. `plasmagram.split_text(text)` only cuts the text. Both are for plain text, because a cut could fall inside a tag.

## When Telegram says "too many requests"

Add `Telegram.Patient` right after `Telegram.Live` in your `provide` list. It waits as long as Telegram asks, then makes the call again:

```blood
fn patient() needs { plasmagram.Telegram, std.tasks.Tasks } fails { plasmagram.CallFailed } {
    provide { plasmagram.Telegram.Patient(plasmagram.PatientOptions { longest_wait_seconds: 30 }) } {
        let _ = plasmagram.Telegram.send_message(.Num(7), "Hi")?
    }
}
```

It does not repeat a call after a network failure, because the message could have arrived, and would go out twice. While it waits, `Robot.listen` handles no other update.

## Inline buttons

```blood
fn menu(chat: plasmagram.ChatId) needs { plasmagram.Telegram } fails { plasmagram.CallFailed } {
    let board = plasmagram.ButtonBoard.new()
        .callback("Yes", "vote:yes")
        .callback("No", "vote:no")
        .next_row()
        .link("Read more", "https://core.telegram.org/bots")
    let options = plasmagram.SendMessageOptions { reply_markup: .Some(.Inline(board.markup.clone())) }
    let _ = plasmagram.Telegram.send_message_with(chat, "Vote?", options)?
}
```

Answer every button press, or Telegram keeps showing a spinner: `plasmagram.Telegram.answer_callback_query(query.id)`.

A button can carry values, up to 64 bytes in all. `on_data` takes the presses that have this name and this many values:

```blood
fn shop(mut flow: plasmagram.Flow, chat: plasmagram.ChatId) needs { plasmagram.Telegram } fails {
    plasmagram.CallFailed,
    plasmagram.BadButtonData,
} {
    flow.on_data("buy", 2) { _, hit =>
        let _ = plasmagram.Telegram.answer_callback_query(hit.query.id)?
        let _ = plasmagram.Telegram.send_message(chat, "Item ${hit.values[0]}, in ${hit.values[1]}")?
    }?
    flow.handle { _ =>
        let board = plasmagram.ButtonBoard.new().callback("Buy", plasmagram.button_data("buy", ["42", "red"])?)
        let options = plasmagram.SendMessageOptions { reply_markup: .Some(.Inline(board.markup.clone())) }
        let _ = plasmagram.Telegram.send_message_with(chat, "A red hat", options)?
    }?
}
```

## Reply keyboard

```blood
fn keyboard(chat: plasmagram.ChatId) needs { plasmagram.Telegram } fails { plasmagram.CallFailed } {
    let board = plasmagram.ReplyBoard.new().label("Menu").ask_contact("Share my number").fit_height(true)
    let options = plasmagram.SendMessageOptions { reply_markup: .Some(.Keyboard(board.markup.clone())) }
    let _ = plasmagram.Telegram.send_message_with(chat, "Choose:", options)?
}
```

## Files

A file is either `.Stored` (a Telegram file id or a URL) or `.New` (an upload).

```blood
fn photos(chat: plasmagram.ChatId) needs { plasmagram.Telegram } fails { plasmagram.CallFailed } {
    let _ = plasmagram.Telegram.send_photo(chat, .Stored("https://example.com/cat.jpg"))?
    let _ = plasmagram.Telegram.send_document(chat, .New(plasmagram.Upload.from_path("report.pdf")))?
}
```

The same goes for files inside other objects, such as stickers, stories, profile photos, paid media and polls:

```blood
fn new_look() needs { plasmagram.Telegram } fails { plasmagram.CallFailed } {
    let photo = plasmagram.InputProfilePhotoStatic { photo: .New(plasmagram.Upload.from_path("me.jpg")) }
    let _ = plasmagram.Telegram.set_my_profile_photo(.Static(photo))?
}
```

Rich messages (`send_rich_message`) are the exception: they take only files that Telegram already has.

Also: `Upload.from_bytes`, `Upload.from_url`, `.with_file_name("name.txt")`. Uploads are held in memory. For albums, build each item with `plasmagram.MediaItem` and call `send_media_group`.

To download a file that a user sent, use its file id:

```blood
fn read_document(message: plasmagram.Message) -> Option<Vec<u8>> needs { plasmagram.Telegram } fails { plasmagram.CallFailed } {
    let .Some(document) = message.document else { return .None }
    .Some(plasmagram.Telegram.download(document.file_id)?)
}
```

The content is held in memory. Telegram gives bots files of up to 20 MB. A photo comes in several sizes, and the last one is the largest.

## Links to your bot

`flow.event.account.start_link("ref_7")` makes `https://t.me/your_bot?start=ref_7`. Whoever opens it sends `/start ref_7`, so your `start` command gets `ref_7` in `hit.command.args`. `group_link` is for adding the bot to a group.

## Inline queries

```blood
fn results(query_id: str) needs { plasmagram.Telegram } fails { plasmagram.CallFailed } {
    let article = plasmagram.InlineAnswer.of_article("1", "Say hello", plasmagram.InlineAnswer.say("Hello!"))
    let _ = plasmagram.Telegram.answer_inline_query(query_id, [.Article(article)])?
}
```

## Methods with no typed function

`plasmagram.Telegram.call(method, payload)` sends any method and returns the result as JSON text.

Next: [Sessions and webhooks](sessions-and-webhooks.md)
