#!/usr/bin/env python3
"""Runs a bot against a pretend Telegram on this computer, and prints what the bot does.

    python3 try_bot.py [options] ./mybot < talk.txt

The talk has one step on each line:

    7: /start             person 7 writes to the bot in private
    7 press Buy           person 7 presses the newest button in the chat with "Buy" on it
    7 photo: look         person 7 sends a photo with a caption (also: document)
    -100/7: hello         person 7 writes in the group -100
    -100/7 reply: /ban    the same, as a reply to the last message in the chat
    -100/7 reply spam: no the same, as a reply to the last message with "spam" in it
    -100/7 join           person 7 joins the group
    wait 5                waits 5 seconds
    restart               stops the bot and starts it again
    update {...}          sends any other update, as JSON without update_id
    # a comment

Options: --admin 7 makes person 7 an admin of every group. --fail sendPhoto=400 refuses a method.
The bot runs in a new empty folder, so it starts with no saved data and leaves yours alone. With
--folder DIR it runs there, and you can look at the files that it writes.

The bot never sees the real Telegram or your real token: it gets TELEGRAM_BOT_TOKEN=42:TEST, and the
address of the pretend Telegram in PLASMAGRAM_API_ROOT and TELEGRAM_API_ROOT. Exits with 1 when the bot stops by itself.
"""
import argparse
import email
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BOT = {"id": 42, "is_bot": True, "first_name": "Test Bot", "username": "test_bot"}
QUIET_SECONDS = 0.5
LONGEST_WAIT_SECONDS = 4


def person(number):
    return {"id": number, "is_bot": False, "first_name": f"Person{number}"}


def chat_of(number):
    if number > 0:
        return {"id": number, "type": "private", "first_name": f"Person{number}"}
    return {"id": number, "type": "supergroup", "title": "Test Group"}


def utf16_length(text):
    return len(text.encode("utf-16-le")) // 2


def entities_of(text):
    """The marks that Telegram puts on commands and links."""
    found = []
    for kind, pattern in (("bot_command", r"(?<!\S)/\w+(@\w+)?"), ("url", r"https?://\S+")):
        for hit in re.finditer(pattern, text):
            found.append({"type": kind, "offset": utf16_length(text[: hit.start()]), "length": utf16_length(hit[0])})
    return found


class Telegram:
    def __init__(self, admins, failures):
        self.admins, self.failures = admins, failures
        self.changed = threading.Condition()
        self.updates, self.messages = [], []
        self.last_id = 0
        self.last_call = time.time()

    def new_id(self):
        self.last_id += 1
        return self.last_id

    def push(self, update):
        with self.changed:
            self.updates.append({"update_id": self.new_id(), **update})
            self.changed.notify_all()

    def message(self, chat, sender, **parts):
        made = {"message_id": self.new_id(), "date": int(time.time()), "chat": chat_of(chat), "from": sender, **parts}
        self.messages.append(made)
        return made

    def member(self, number):
        status = "administrator" if number in self.admins else "member"
        return {"status": status, "user": person(number)}

    def answer(self, method, given):
        """What Telegram gives back for a call, or a pair of an error code and a reason."""
        if method == "getUpdates":
            return self.next_updates(given)
        if method == "getMe":
            return BOT
        if method not in ("deleteWebhook", "getChatMember"):
            shown = {name: value for name, value in given.items() if name != "reply_markup"}
            print(f"  bot: {method} {json.dumps(shown, ensure_ascii=False)}", flush=True)
            markup = given.get("reply_markup")
            if isinstance(markup, dict):
                rows = markup.get("inline_keyboard") or markup.get("keyboard") or []
                print("       buttons: " + " / ".join(" | ".join(b["text"] for b in row) for row in rows if row), flush=True)
        self.last_call = time.time()
        if method in self.failures:
            return self.failures[method], "Bad Request: refused, as asked with --fail"
        text = given.get("text")
        if method in ("sendMessage", "editMessageText") and not str(text or "").strip():
            return 400, "Bad Request: message text is empty"
        if text and utf16_length(str(text)) > 4096:
            return 400, "Bad Request: message is too long"
        if method == "getChatMember":
            return self.member(int(given["user_id"]))
        if method == "getChatAdministrators":
            return [self.member(number) for number in self.admins]
        if method == "getChat":
            return chat_of(int(given["chat_id"]))
        if method.startswith(("send", "edit", "copy", "forward")) and "chat_id" in given and method != "sendChatAction":
            parts = {name: given[name] for name in ("text", "caption", "reply_markup") if name in given}
            if method in ("copyMessage", "forwardMessage"):
                parts = {**self.content_of(given), **parts}
            made = self.message(int(given["chat_id"]), BOT, **parts)
            return [made] if method == "sendMediaGroup" else made
        return True

    def content_of(self, given):
        """What the message holds that is copied or forwarded."""
        for message in self.messages:
            if [message["chat"]["id"], message["message_id"]] == [int(given["from_chat_id"]), int(given["message_id"])]:
                return {name: message[name] for name in ("text", "caption", "photo", "document") if name in message}
        return {}

    def next_updates(self, given):
        offset = int(given.get("offset") or 0)
        end = time.time() + min(int(given.get("timeout") or 0), 5)
        with self.changed:
            self.updates = [update for update in self.updates if update["update_id"] >= offset]
            while not self.updates and time.time() < end:
                self.changed.wait(0.2)
            return list(self.updates)


def fields_of(content_type, body):
    if "multipart" in content_type:
        whole = email.message_from_bytes(b"Content-Type: " + content_type.encode() + b"\r\n\r\n" + body)
        fields = {}
        for part in whole.get_payload():
            name = part.get_param("name", header="content-disposition")
            text = part.get_payload(decode=True).decode(errors="replace")
            file_name = part.get_filename()
            fields[name] = f"file {file_name}: {text[:300]}" if file_name else text
    else:
        fields = json.loads(body or b"{}")
    for name, value in fields.items():
        if isinstance(value, str) and value[:1] in ("{", "["):
            try:
                fields[name] = json.loads(value)
            except ValueError:
                pass
    return fields


def serve(telegram):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *_):
            pass

        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("content-length") or 0))
            method = self.path.rsplit("/", 1)[-1]
            result = telegram.answer(method, fields_of(self.headers.get("content-type") or "", body))
            if isinstance(result, tuple):
                status, reply = result[0], {"ok": False, "error_code": result[0], "description": result[1]}
            else:
                status, reply = 200, {"ok": True, "result": result}
            sent = json.dumps(reply).encode()
            try:
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(sent)))
                self.end_headers()
                self.wfile.write(sent)
            except OSError:
                pass

        do_GET = do_POST

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_port}"


def button_with(messages, chat, label):
    for message in reversed(messages):
        if message["chat"]["id"] == chat:
            for row in (message.get("reply_markup") or {}).get("inline_keyboard", []):
                for button in row:
                    if label.lower() in button["text"].lower() and "callback_data" in button:
                        return message, button["callback_data"]
    sys.exit(f"There is no button with {label!r} in chat {chat}.")


STEP = re.compile(r"(?:(?P<chat>-\d+)/)?(?P<user>\d+)\s*(?P<verb>press|photo|document|join|reply)?\s*(?P<which>[^:]*?)\s*(?::\s?(?P<text>.*))?$")


def do_step(telegram, line):
    if line.startswith("update "):
        telegram.push(json.loads(line[len("update "):]))
        return
    step = STEP.match(line)
    if not step or (not step["verb"] and (step["which"] or step["text"] is None)):
        sys.exit(f"Cannot read this step: {line}")
    user, verb, which = int(step["user"]), step["verb"], step["which"]
    chat = int(step["chat"] or user)
    text = (step["text"] or "").replace("\\n", "\n")
    if verb == "press":
        message, data = button_with(telegram.messages, chat, line.split("press", 1)[1].strip())
        query = {"id": str(telegram.new_id()), "from": person(user), "chat_instance": "1", "message": message, "data": data}
        telegram.push({"callback_query": query})
        return
    parts = {}
    if verb == "join":
        parts["new_chat_members"] = [person(user)]
    elif verb in ("photo", "document"):
        file = {"file_id": f"FILE{telegram.last_id}", "file_unique_id": "1", "width": 9, "height": 9}
        parts = {"photo": [file]} if verb == "photo" else {"document": {**file, "file_name": "file.txt"}}
        if text:
            parts["caption"] = text
    else:
        parts = {"text": text}
        if entities_of(text):
            parts["entities"] = entities_of(text)
    if verb == "reply":
        fits = [m for m in telegram.messages if m["chat"]["id"] == chat and which in str(m.get("text") or m.get("caption") or "")]
        if not fits:
            sys.exit(f"There is no message to reply to: {line}")
        parts["reply_to_message"] = {name: value for name, value in fits[-1].items() if name != "reply_to_message"}
    telegram.push({"message": telegram.message(chat, person(user), **parts)})


def main():
    options = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    options.add_argument("--admin", type=int, action="append", default=[])
    options.add_argument("--fail", action="append", default=[], metavar="METHOD=CODE")
    options.add_argument("--folder")
    options.add_argument("bot", nargs=argparse.REMAINDER)
    given = options.parse_args()
    if not given.bot:
        options.error("say which program to run")
    failures = {name: int(code) for name, code in (each.split("=") for each in given.fail)}
    telegram = Telegram(given.admin, failures)
    root = serve(telegram)
    environment = {**os.environ, "TELEGRAM_BOT_TOKEN": "42:TEST", "PLASMAGRAM_API_ROOT": root, "TELEGRAM_API_ROOT": root}

    # The program may be given as a path from here.
    program = [os.path.abspath(given.bot[0]) if os.path.exists(given.bot[0]) else given.bot[0], *given.bot[1:]]
    fresh = tempfile.TemporaryDirectory()

    def start():
        return subprocess.Popen(program, env=environment, cwd=given.folder or fresh.name)

    running = start()
    try:
        for line in sys.stdin:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            print(line, flush=True)
            if line == "restart":
                running.terminate()
                running.wait()
                running = start()
                continue
            if re.fullmatch(r"wait [\d.]+", line):
                time.sleep(float(line.split()[1]))
            else:
                begun = telegram.last_call = time.time()
                do_step(telegram, line)
                # Until the bot has taken the update and is quiet again.
                while time.time() - begun < LONGEST_WAIT_SECONDS and running.poll() is None:
                    if telegram.last_call > begun and time.time() - telegram.last_call > QUIET_SECONDS:
                        break
                    time.sleep(0.05)
            if running.poll() is not None:
                sys.exit(f"THE BOT STOPPED with status {running.returncode}.")
    finally:
        running.kill()
        running.wait()
        fresh.cleanup()


if __name__ == "__main__":
    main()
