# Build a bot with an AI agent

You describe the bot, and a coding agent writes it. Blood is so new that agents do not know it, so give yours the PlasmaGram skill first. It holds a starter bot, recipes, the mistakes that agents make in Blood, and a tool that tries your bot without Telegram.

## 1. Install Blood

See [Getting started](getting-started.md#1-install-blood).

## 2. Give your agent the skill

Run this in an empty folder. It works for Claude Code, Codex, Cursor, Gemini CLI, GitHub Copilot and others, and needs Node.js:

```sh
npx skills add siavashdelkhosh81/plasmagram
```

Without Node.js, copy the folder [skills/plasmagram](../../skills/plasmagram) to where your agent looks for skills. For Claude Code that is `.claude/skills/` in your project.

If your agent has no skills, tell it to read this address first:

```text
https://raw.githubusercontent.com/siavashdelkhosh81/plasmagram/main/llms.txt
```

## 3. Say what you want

Say what people send, what the bot answers, and what it must remember. For example:

> Build me a Telegram bot in Blood with PlasmaGram. /add 12.50 lunch saves an expense, /total shows the sum, /undo removes the last one. Everyone has their own list.

## 4. Run it

Get a token from [@BotFather](https://t.me/BotFather), then run this in the folder of your bot:

```sh
export TELEGRAM_BOT_TOKEN=your-token
blood run
```

Do not paste the token into the chat with your agent. It does not need one.
