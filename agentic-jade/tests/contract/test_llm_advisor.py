"""contracts/llm_advisor.md for models other than Claude, through a real local server and the real SDK."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from helpers import problem, run_record

import agentic_jade
from agentic_jade.adapters.llm_advisor import LLMAdvisor
from agentic_jade.common.errors import AdvisorError, InvalidProblem
from agentic_jade.core.functions import sphere
from agentic_jade.core.models import StopRule

START = {"reason": "Small budget.", "pop_size": 25, "p": 0.1, "c": 0.1, "mu_cr": 0.6, "mu_f": 0.5,
         "use_archive": True, "seed_fraction": 0.4}
REVIEW = {"reason": "Fine.", "p": None, "c": None, "mu_cr": None, "mu_f": 0.7, "restart_fraction": 0.0}


def answer(system, message):
    return json.dumps(START if "new run" in message else REVIEW)


@pytest.fixture
def server():
    """An OpenAI-compatible API. Set `status` to make it fail."""
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            http.seen.append((self.path, self.headers["Authorization"], body))
            text = answer(*(m["content"] for m in body["messages"]))
            reply = {"id": "1", "object": "chat.completion", "created": 0, "model": body["model"], "choices": [
                {"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": text}}]}
            data = json.dumps(reply if http.status == 200 else {"error": {"message": "no"}}).encode()
            self.send_response(http.status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *_):
            pass

    http = HTTPServer(("127.0.0.1", 0), Handler)
    http.seen, http.status = [], 200
    http.url = f"http://127.0.0.1:{http.server_port}/v1"
    threading.Thread(target=http.serve_forever, daemon=True).start()
    yield http
    http.shutdown()
    http.server_close()


def run(**options):
    return agentic_jade.optimize(sphere, [-5] * 3, [5] * 3, name="s", vectorized=True, budget=1000, reviews=2,
                                 seed=0, history=None, **options)


def test_any_openai_compatible_server_can_decide(server, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "openai-key")
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    result = run(advisor="llm", model="some-model", base_url=server.url)
    assert result.params.pop_size == 25
    assert [d.source for d in result.decisions] == ["some-model"] * 3
    assert [d.applied for d in result.decisions[1:]] == [{"mu_f": 0.7}] * 2
    path, authorization, body = server.seen[0]
    assert path == "/v1/chat/completions" and body["model"] == "some-model"
    assert "openai-key" not in authorization  # never sent to another provider
    monkeypatch.setenv("LLM_API_KEY", "my-key")
    run(advisor="llm", model="some-model", base_url=server.url)
    assert server.seen[-1][1] == "Bearer my-key"


def test_a_rejected_key_hands_over_to_the_rules(server):
    server.status = 401
    result = run(advisor="llm", model="some-model", base_url=server.url)
    assert result.decisions[-1].source == "rules (some-model failed: AuthenticationError 401)"
    assert len(server.seen) == 1  # not asked again


def test_missing_openai_credentials_hand_over_to_the_rules(monkeypatch):
    for name in ("OPENAI_API_KEY", "OPENAI_ADMIN_KEY"):
        monkeypatch.delenv(name, raising=False)
    assert run(advisor="llm", model="some-model").decisions[0].source.startswith("rules (some-model failed: no cred")


@pytest.mark.parametrize("options", [{"advisor": "llm"}, {"advisor": "claude", "base_url": "http://x"},
                                     {"advisor": "gpt"}])
def test_incomplete_choices_are_explained(options):
    with pytest.raises(InvalidProblem):
        run(**options)


def test_any_function_can_decide():
    result = run(advisor=answer, model="mine")
    assert result.params.pop_size == 25 and result.decisions[0].source == "mine"


def test_a_failing_function_hands_over_to_the_rules():
    def broken(system, message):
        raise RuntimeError("down")

    assert run(advisor=broken).decisions[0].source == "rules (llm failed: RuntimeError)"


@pytest.mark.parametrize("text", [
    f"```json\n{json.dumps(START)}\n```",
    f"<think>maybe {{pop_size: 9}} or {{\"p\": 1}}</think> Here it is: {json.dumps(START)} Good luck!",
])
def test_text_around_the_answer_is_ignored(text):
    plan = LLMAdvisor(lambda system, message: text).plan_start(problem(), StopRule(1000), [])
    assert plan.params.pop_size == 25


def test_an_unusable_answer_is_sent_back_once():
    replies = ["I would use 25.", json.dumps({**START, "pop_size": "many"}), json.dumps(START)]
    messages = []

    def ask(system, message):
        messages.append(message)
        return replies.pop(0)

    advisor = LLMAdvisor(ask)
    with pytest.raises(AdvisorError):
        advisor.plan_start(problem(), StopRule(1000), [])
    assert advisor.calls == 2 and "no JSON object" in messages[1]
    assert advisor.plan_start(problem(), StopRule(1000), []).params.pop_size == 25


def test_candidate_solutions_stay_out_of_the_request():
    sent = []
    advisor = LLMAdvisor(lambda system, message: sent.append(system + message) or json.dumps(START))
    advisor.plan_start(problem(), StopRule(1000, 0.05), [run_record([([1.2345, 2.3456, 3.4567], 0.5)])])
    assert "0.5" in sent[0] and "1.2345" not in sent[0]
