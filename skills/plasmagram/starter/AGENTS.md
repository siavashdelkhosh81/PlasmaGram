# For coding agents

This is a Telegram bot in Blood, built with PlasmaGram. Both are new, so do not guess syntax or names.

- Use the `plasmagram` skill. Without it, read `skills/plasmagram/SKILL.md` in the folder that `blood pkg info plasmagram` prints as `cached:`. It has the rules, common mistakes and recipes.
- `bot.blood` holds the routes and the logic, `main.blood` starts the bot, `bot_tests.blood` tests it.
- After each change run `blood check` and `blood test`.
- Do not start the bot with a real token unless the user asks. The skill has `scripts/try_bot.py`, which runs it against a pretend Telegram.
