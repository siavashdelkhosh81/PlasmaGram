# For coding agents

PlasmaGram is a Telegram bot library for the Blood language.

**You are building a bot with it:** read [skills/plasmagram/SKILL.md](skills/plasmagram/SKILL.md) and follow it. It has a starter bot, recipes, a tool to try a bot without Telegram, and the mistakes that agents make in Blood.

**You are changing the library itself:** read [CONTRIBUTING.md](CONTRIBUTING.md).

- Run `blood check`, `blood lint`, `blood test` and `tools/check_docs.py` before you finish.
- Tests sit next to the code they check, in `name_tests.blood`.
- When you change a public name, change the guide and the skill too.
- Start pull request titles with `fix:`, `feat:` or `docs:` and so on. The changelog is made from them, so do not edit it by hand. See [CONTRIBUTING.md](CONTRIBUTING.md#release).
- Do not start a bot with a real token. `TELEGRAM_BOT_TOKEN` may be set to a live bot.
