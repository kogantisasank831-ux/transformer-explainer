# Who may see which document

With this switched on, every document has a list of the people who may see it, and every question says who is asking.
The access check comes first. Only then does the keyword or vector search run, and only over the documents of that
person. It is off by default and works with every search database.

## Switching it on

In `config/search.yaml`, or on the setup page under "Document search":

```yaml
access_enabled: true
access_record_field: rfq_id            # optional: the record that a document belongs to
access_record_pattern: "RFQ-[0-9]+"    # optional: what its number looks like in a question
```

The fields `allowed_people` and `rfq_id` then exist by themselves. Other names: `access_people_field` and
`access_record_field`. Run `rag init` and add your documents again, because the search index changes.

RFQ is only an example. Use `contract_id`, `project_id` or `patient_id` with its own pattern in the same way.

## Adding a document

```python
rag.ingest_document({
    "source": {"type": "path", "path": "rfq-118.pdf"},
    "document_id": "rfq-118",
    "metadata": {"allowed_people": ["alice", "bob"], "rfq_id": "RFQ-118"},
})
```

`metadata` is the same in the HTTP API, in the lines of a manifest, and in the JSON file for `rag ingest --metadata`.
A job that copies rows from a database can fill the list from a column with an array or a JSON array, `["alice","bob"]`.

- A document without the list is refused, so none becomes visible by mistake. `["*"]` is everyone.
- Names are compared exactly: `Alice` and `alice` are different people. Use the login or email address that your
  application also sends with a question. A list may have 1,000 names.
- To change who may see a document, add it again with the same `document_id` and the new list.

## Asking

```python
rag.ask("What does RFQ-118 cost?", scope={"user_id": current_user.login})
```

```bash
rag ask "What does RFQ-118 cost?" --user alice
curl http://127.0.0.1:8000/ask -H "Authorization: Bearer $RAG_API_KEY" -H "X-RAG-User: alice" \
  -H "Content-Type: application/json" -d '{"question": "What does RFQ-118 cost?"}'
```

What happens:

1. Without a name the question is refused.
2. If the question or its filter names a record, the package looks up whether this person may see it. If not, the question
   stops: no search runs and no AI model is called. The message is the same for a record that does not exist, so nobody
   can find out which ones do. If a question names several records, all must be allowed.
3. The search looks only at documents that list this person or everyone. This also protects a question that names no
   record, or writes the number in a way that the pattern does not know.
4. The results are checked again, and the list of people is removed before the AI or the reader sees them.

In a chat, a follow-up such as "and the other one?" is checked again when it has been completed. That takes one
call to the AI model.

## What the package trusts

**The package does not check who somebody is.** It has no logins; it believes the name that your application sends.

- Take the name from the login that your application has verified, never from the question or a field that the
  person can edit.
- Whoever has `RAG_API_KEY` can ask as anybody. Keep it on your server, never in a browser or a phone app.
- The [chat page](STREAMING.md) asks as the one person named in the terminal, and only your own computer can open it.
- Adding and deleting documents is not limited by the lists. Only your application should be able to do it.

These lists protect **documents in the search**. Two other sources have rules of their own:

- Files in the `context` folder go to everyone who can ask. Do not put restricted files there.
- For SQL, use the trusted name in your approved queries, or `scope` for tables that the AI may read; see
  [SQL.md](SQL.md).

A question that was stopped and is resumed within `resume_hours` can use what it found before a list was changed.
