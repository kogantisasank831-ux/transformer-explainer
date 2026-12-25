"""contracts/llm_advisor.md, checked through the real SDK with a fake network."""

import json

import anthropic
import httpx2
import numpy as np
import pytest
from helpers import MemoryHistory, problem, run_record

from agentic_jade.adapters.claude_advisor import ClaudeAdvisor
from agentic_jade.common.errors import AdvisorError
from agentic_jade.core.advisors import FallbackAdvisor, RuleAdvisor
from agentic_jade.core.functions import sphere
from agentic_jade.core.models import StopRule
from agentic_jade.core.optimizer import optimize
from agentic_jade.core.warm_start import provided_population

START = {"reason": "Small budget.", "pop_size": 25, "p": 0.1, "c": 0.1, "mu_cr": 0.6, "mu_f": 0.5,
         "use_archive": True, "seed_fraction": 0.4}
REVIEW = {"reason": "Fine.", "p": None, "c": None, "mu_cr": None, "mu_f": 0.7, "restart_fraction": 0.0}


def reply(content, stop_reason="end_turn"):
    text = content if isinstance(content, str) else json.dumps(content)
    return httpx2.Response(200, json={
        "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-6",
        "content": [{"type": "text", "text": text}] if text else [], "stop_reason": stop_reason,
        "stop_sequence": None, "usage": {"input_tokens": 100, "output_tokens": 20}})


def advisor(handler):
    requests = []

    def handle(request):
        requests.append(json.loads(request.content))
        return handler(requests[-1])

    client = anthropic.Anthropic(api_key="test", max_retries=0,
                                 http_client=httpx2.Client(transport=httpx2.MockTransport(handle)))
    return ClaudeAdvisor(client=client), requests


def answer(request):
    return reply(START if "new run" in request["messages"][0]["content"] else REVIEW)


def test_full_run_with_claude():
    claude, requests = advisor(answer)
    result = optimize(problem(), sphere, stop=StopRule(1000), advisor=claude, seed=0, reviews=2)
    assert result.params.pop_size == 25
    assert [d.applied for d in result.decisions[1:]] == [{"mu_f": 0.7}] * 2
    assert claude.calls == 3 and claude.input_tokens == 300
    schema = requests[0]["output_config"]["format"]["schema"]
    assert set(schema["required"]) == set(START) and schema["additionalProperties"] is False
    assert requests[0]["output_config"]["effort"] == "medium"
    assert requests[0]["model"] == "claude-opus-5-6"


def test_candidate_solutions_stay_out_of_the_request():
    claude, requests = advisor(answer)
    claude.plan_start(problem(), StopRule(1000, 0.05), [run_record([([1.2345, 2.3456, 3.4567], 0.5)])])
    sent = json.dumps(requests)
    assert "0.5" in sent and "1.2345" not in sent


def test_claude_learns_how_the_simulation_performed():
    claude, requests = advisor(answer)
    now = problem(day="2026-12-24")
    history = MemoryHistory()
    for day in ("2026-12-24", "2026-12-23"):
        optimize(problem(day=day), sphere, stop=StopRule(300), advisor=RuleAdvisor(), history=history, seed=0)
    brought = provided_population(now, [[1, 1, 1], [2, 2, 2]], day="2026-12-22")
    claude.plan_start(now, StopRule(1000, 0.05), [*history.records, brought])
    sent = json.loads(requests[0]["messages"][0]["content"].split("\n\n", 1)[1])
    assert sent["stop_rule"] == {"budget": 1000, "improvement": 0.05, "target": None}
    same, other, own = sent["previous_runs"]
    assert sent["problem"]["day"] == same["day"] == "2026-12-24"
    assert same["relation"] == "same problem, same day" and other["relation"] == "same problem, other day"
    assert same["progress"][-1][0] == 300 and same["final_population"]["points"] == 10
    assert own["status"] == "provided" and own["final_population"]["points"] == 2
    assert "best" not in own and "settings" not in own


def test_infinite_values_can_be_sent():
    claude, _ = advisor(answer)
    result = optimize(problem(), lambda x: np.where(x[:, 0] > -5, np.inf, 1.0), stop=StopRule(200), advisor=claude, seed=0)
    assert result.evals == 200


@pytest.mark.parametrize(("response", "permanent"), [
    (reply("", "refusal"), False),
    (reply("", "schema_enforcement_failed"), False),
    (reply('{"reason": "cut', "max_tokens"), False),
    (reply({"reason": "wrong keys"}), False),
    (httpx2.Response(529, json={"type": "error", "error": {"type": "overloaded_error", "message": "x"}}), False),
    (httpx2.Response(401, json={"type": "error", "error": {"type": "authentication_error", "message": "x"}}), True),
])
def test_every_failure_becomes_an_advisor_error(response, permanent):
    claude, _ = advisor(lambda _: response)
    with pytest.raises(AdvisorError) as caught:
        claude.plan_start(problem(), StopRule(1000, 0.05), [])
    assert caught.value.permanent is permanent


def test_lost_connection_falls_back_to_the_rules():
    def lost(_):
        raise httpx2.ConnectError("no network")

    claude, _ = advisor(lost)
    result = optimize(problem(), sphere, stop=StopRule(500), advisor=FallbackAdvisor(claude, RuleAdvisor()), seed=0)
    assert result.evals == 500
    assert result.decisions[0].source == "rules (claude-opus-5-6 failed: APIConnectionError)"
