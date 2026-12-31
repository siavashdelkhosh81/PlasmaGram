# Web Apps and logins

A web page can say "I am user 7", but anybody can write that. Telegram signs the data that it gives to your page, and PlasmaGram checks the signature with your bot token. Do this on your server, never in the page.

## Web Apps

Send `Telegram.WebApp.initData` from the page to your server, unchanged. Then:

```blood
fn who_opened(init_data: str, token: str) -> Option<i64> needs { std.sys.Clock } fails { plasmagram.BadLogin } {
    let login = plasmagram.WebAppLogin.check(init_data, token, std.time.seconds(3600))?
    .Some(login.user.clone()?.id)
}
```

`login` also has `query_id`, `start_param`, `auth_date` and all other `fields`.

## Login Widget

Give the part of the address after the `?`:

```blood
fn who_signed_in(query: str, token: str) -> i64 needs { std.sys.Clock } fails { plasmagram.BadLogin } {
    plasmagram.WidgetLogin.check(query, token, std.time.seconds(3600))?.id
}
```

## When it fails

- `Forged`: not signed by Telegram for this bot, or changed on the way.
- `TooOld`: signed longer ago than the time you gave. The limit matters, because stolen data would work forever without it.
- `Unreadable`: signed by Telegram, but not in a form that this version knows.

Trust nothing from the page when any of these comes back.

Next: [Testing](testing.md)
