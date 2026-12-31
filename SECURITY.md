# Security

PlasmaGram is experimental. Do not use it in production.

## Report a problem

Please do not open a public issue. Use **Report a vulnerability** on the Security tab of this repository.

If your bot token leaked, revoke it with [@BotFather](https://t.me/BotFather) first.

## Good to know

- Blood's TLS and cryptography have not been audited. All calls to Telegram, and so your bot token, go through them.
- Errors leave the bot token out. `TelegramOptions.show_private_errors` turns that off, so keep such logs safe.
- Always give a webhook a secret. Requests without it are refused.
- `Upload.from_url` and `Upload.from_path` open whatever they are given. Do not pass them text from users.
