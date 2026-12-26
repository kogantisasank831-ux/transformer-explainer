# Chat page and streaming answers

Both are optional and off by default.

## Chat page

Ask questions in the browser and see each answer with its sources, the route it took and the steps behind it.

```yaml
# config/service.yaml
chat_page_enabled: true
```

```bash
python3 start.py chat               # or: rag chat
python3 start.py chat --user alice  # when documents have lists of people
```

It opens in your browser. Stop it with Ctrl+C. `--port` chooses another port, `--no-browser` only prints the address.

**It is for trying things out, not a website for others.** The package has no logins, so a page cannot know who is typing.

- Only the computer that runs it can open it. No setting changes that, so it also cannot be reached in a container.
- The name it asks as is chosen in the terminal, by someone who can read `.env` anyway. The page shows the name and cannot
  change it. With [lists of people](ACCESS.md) on, it does not start without `--user`.
- Every start makes a new key, which is part of the address. Without it nobody can ask, neither another user of this
  computer nor another website in your browser. Do not share the address.
- Questions are recorded like all others.

Follow-up questions work when chat history is on (`chat_enabled` in `config/chat.yaml`). To offer a chat to other people,
build it into your own application, which knows its users, and use the API below.

## Streaming

```yaml
# config/service.yaml
streaming_enabled: true
```

The reader then sees each step as it starts, such as "Searching the documents", and the words as the model writes them.

### When the words have to wait

Some checks need the finished answer, and can change or refuse it. The words are then held back until it has passed, so
nobody reads what a check would have hidden. The steps still appear at once.

| Held back by | Setting |
|---|---|
| Guardrails that look at the answer, or LiteLLM Proxy guardrails | `guardrails_enabled` with `answer` in the stages |
| Answer check | `answer_check_enabled` |
| JSON answers | `json_answer_enabled` |
| Length limit | `cut_off_answers: enforce` |
| Source check: the answer must name its sources | `require_sources`, **on by default** |

So with the default settings an answer appears whole. To see the words sooner although sources are required:

```yaml
streaming_before_source_check: true
```

An answer that names no source, or an invented one, is then visible for a moment and is taken back. This setting never skips
the others. Answers from [what the model knows](ROUTING.md) are held back in the same way, because they must not
name sources.

`rag check` says which checks hold the words back in your settings.

### In Python

```python
def show(event):
    if event["type"] == "text":
        print(event["text"], end="", flush=True)

answer = rag.ask("How much annual leave?", scope=scope, on_event=show)
```

`on_event` is called in the thread that answers, so it should return quickly.

### Over HTTP

`POST /ask/stream` takes the same body and headers as `POST /ask` and answers with server-sent events:

```text
data: {"type": "step", "step": "write"}

data: {"type": "text", "text": "Employees get "}

data: {"type": "answer", "answer": {"status": "answered", "answer": "Employees get 20 days [S1].", "sources": [...]}}
```

| Event | Meaning |
|---|---|
| `step` | A step has started; the names are in [WORKFLOW.md](WORKFLOW.md) |
| `text` | The next words. Only a preview |
| `discard` | Remove the words so far: the model starts again, or the answer was refused |
| `answer` | The last event, with the same content as the reply of `/ask`. Show this text instead of the preview |
| `error` | The last event if the question failed, with `error` and `message` |

- Remove the preview on `error` too, and when the connection ends without `answer` or `error`.
- A question that is refused before its first step gets the usual HTTP status instead, such as 401, 403 or 429.
- Lines that start with `:` keep the connection open and mean nothing.
- When the reader leaves, the question is still finished and recorded.
- The API key must stay on your server, as with every call; see [ACCESS.md](ACCESS.md).

A connection that breaks off is noticed, and the answer starts again or fails. The same happens when a
server ends an answer early without an error. An answer that stops at `max_tokens` gets a note
in the `answer` event, which comes after the words.

If a provider does not report tokens for streamed answers, LiteLLM estimates them, and the estimate is recorded.
A gateway of your own streams when it has a method `stream(alias, messages, budget, progress)`; otherwise answers
appear whole. `POST /requests/{id}/resume` does not stream.
