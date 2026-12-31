# Testing

`plasmagram.Telegram.Fake` stands in for Telegram. No token, no network. Put tests in a file such as `main_tests.blood` and run `blood test`.

```blood
fn greet(mut flow: plasmagram.Flow) -> Result<(), plasmagram.CallFailed> needs { plasmagram.Telegram } {
    try {
        let _ = plasmagram.Telegram.send_message(.Num(7), "Hello!")?
        .Ok(())
    } catch {
        plasmagram.CallFailed.Refused(refused) => .Err(.Refused(refused.clone())),
        plasmagram.CallFailed.Unreachable(lost) => .Err(.Unreachable(lost.clone())),
    }
}

test "greets" {
    let account = plasmagram.BotFullInfo { id: 42, first_name: "Bot", username: .Some("my_bot") }
    let update = plasmagram.Update { message: .Some(plasmagram.Message { chat: plasmagram.Chat { id: 7 } }) }
    provide { std.tasks.Tasks.Deterministic, plasmagram.Telegram.Fake } {
        // What Telegram answers to the next sendMessage.
        plasmagram.Script.add("sendMessage", .Answer(r#"{"message_id":1,"date":0,"chat":{"id":7,"type":"private"}}"#))
        let event = plasmagram.Event { update, account }
        let _ = plasmagram.Flow.run(event) { mut flow => assert greet(mut flow).is_ok() }
        assert plasmagram.Script.calls()[0].method == "sendMessage"
    }
}
```

For `Telegram.download`, add a step for `getFile` and one for `download`. The answer of the second is the content of the file.

A `Script` step can also be `.Refuse`, `.Drop` (network down) or `.Hang`.
