"""LLM client: forced JSON, Pydantic validation, one retry on invalid output."""
from unittest.mock import patch

import pytest

from app.services.llm import LLMError, complete_json, render_prompt
from app.services.summarizer import StorySummary, offline_summary

GOOD = '{"summary": "Git stores snapshots as trees of blobs.", "why_it_matters": "Useful in interviews.", "category": "Open Source"}'


@pytest.fixture(autouse=True)
def llm_on(monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "llm_api_key", "test")


def test_valid_json_first_try():
    with patch("app.services.llm._chat", return_value=GOOD) as chat:
        out = complete_json("p", StorySummary)
    assert out.category == "Open Source" and chat.call_count == 1


def test_retries_once_then_succeeds():
    with patch("app.services.llm._chat", side_effect=["not json", GOOD]) as chat:
        complete_json("p", StorySummary)
    assert chat.call_count == 2


def test_gives_up_after_one_retry():
    bad = '{"summary": "x", "why_it_matters": "y", "category": "Gossip"}'
    with patch("app.services.llm._chat", side_effect=[bad, bad]), pytest.raises(LLMError):
        complete_json("p", StorySummary)


def test_prompt_template_fills_placeholders():
    text = render_prompt("summarize_story", title="T", source="S", excerpt="E", categories="A, B")
    assert "Title: T" in text and "$title" not in text


def test_offline_summary_never_invents_beyond_excerpt():
    s = offline_summary("Some title", "First sentence here is long enough. Second one follows. Third.")
    assert s.summary.startswith("First sentence here is long enough.")
    assert offline_summary("Only a title", None).summary.startswith("Only a title")


def test_http_client_parses_openai_style_response(monkeypatch):
    """Exercise the real HTTP path (_chat) with a fake OpenAI-compatible server response."""
    import httpx

    from app.services import llm

    calls = []

    def fake_post(url, headers, json, timeout):
        calls.append((url, headers["Authorization"], json["response_format"]))
        content = "```json\n" + GOOD + "\n```"  # some providers wrap JSON in a fence
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]},
                              request=httpx.Request("POST", url))

    monkeypatch.setattr(llm.httpx, "post", fake_post)
    out = complete_json("p", StorySummary)
    assert out.category == "Open Source"
    assert calls[0][0].endswith("/chat/completions") and calls[0][1] == "Bearer test"
    assert calls[0][2] == {"type": "json_object"}
