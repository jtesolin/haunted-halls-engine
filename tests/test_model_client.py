import asyncio
from typing import Any

from types import SimpleNamespace

from pydantic import BaseModel
import pytest

from app.ai.model_client import ModelClient, ModelUsage


class _FakeResponsesAPI:
    def __init__(self, response: Any) -> None:
        if isinstance(response, list):
            self._responses = list(response)
        else:
            self._responses = [response]
        self.last_kwargs: dict[str, Any] | None = None
        self.call_count = 0

    async def create(self, **kwargs: Any) -> Any:
        self.last_kwargs = kwargs
        self.call_count += 1
        index = min(self.call_count - 1, len(self._responses) - 1)
        return self._responses[index]

    async def parse(self, **kwargs: Any) -> Any:
        self.last_kwargs = kwargs
        self.call_count += 1
        index = min(self.call_count - 1, len(self._responses) - 1)
        return self._responses[index]


class _FakeClient:
    def __init__(self, response: Any) -> None:
        self.responses = _FakeResponsesAPI(response)


class _ResponseWithText:
    def __init__(self, text: str) -> None:
        self.output_text = text
        self.output: list[Any] = []


class _ContentItem:
    def __init__(self, text: str) -> None:
        self.text = text


class _OutputItem:
    def __init__(self, content: list[_ContentItem]) -> None:
        self.content = content


class _ResponseWithOutput:
    def __init__(self, output: list[_OutputItem]) -> None:
        self.output_text = ""
        self.output = output


class _IncompleteDetails:
    def __init__(self, reason: str) -> None:
        self.reason = reason


class _IncompleteResponseNoText:
    def __init__(self) -> None:
        self.output_text = ""
        self.output: list[Any] = []
        self.status = "incomplete"
        self.incomplete_details = _IncompleteDetails("max_output_tokens")


class _ActionPayload(BaseModel):
    action: str


class _ParsedResponse:
    def __init__(self, output_parsed: Any) -> None:
        self.output_parsed = output_parsed


class _StructuredIncompleteResponse:
    def __init__(self) -> None:
        self.output_parsed = None
        self.status = "incomplete"
        self.incomplete_details = _IncompleteDetails("max_output_tokens")
        self.usage = SimpleNamespace(
            input_tokens=140,
            input_tokens_details=SimpleNamespace(
                cached_tokens=17,
                cache_write_tokens=9,
            ),
            output_tokens=70,
            output_tokens_details=SimpleNamespace(reasoning_tokens=48),
            total_tokens=210,
        )


def test_generate_text_uses_responses_create_and_maps_options(monkeypatch) -> None:
    model_client = ModelClient()
    fake_client = _FakeClient(_ResponseWithText("Model reply"))
    monkeypatch.setattr(model_client, "_get_client", lambda: fake_client)

    result = asyncio.run(
        model_client.generate_text(
            messages=[{"role": "user", "content": "hello"}],
            reasoning_effort="none",
            model="gpt-test",
            max_output_tokens=123,
            timeout=9,
        )
    )

    assert result == "Model reply"
    assert fake_client.responses.last_kwargs is not None
    assert fake_client.responses.last_kwargs["model"] == "gpt-test"
    assert fake_client.responses.last_kwargs["max_output_tokens"] == 123
    assert "temperature" not in fake_client.responses.last_kwargs
    assert fake_client.responses.last_kwargs["timeout"] == 9
    assert fake_client.responses.last_kwargs["input"] == [
        {
            "role": "user",
            "content": [{"type": "input_text", "text": "hello"}],
        }
    ]


def test_generate_text_retries_on_incomplete_with_no_text(monkeypatch) -> None:
    model_client = ModelClient()
    fake_client = _FakeClient([_IncompleteResponseNoText(), _ResponseWithText("Recovered output")])
    monkeypatch.setattr(model_client, "_get_client", lambda: fake_client)

    result = asyncio.run(
        model_client.generate_text(
            messages=[{"role": "user", "content": "hello"}],
            reasoning_effort="none",
            model="gpt-test",
            max_output_tokens=220,
            timeout=9,
        )
    )

    assert result == "Recovered output"
    assert fake_client.responses.call_count == 2
    assert fake_client.responses.last_kwargs is not None
    assert fake_client.responses.last_kwargs["reasoning"] == {"effort": "none"}


def test_generate_text_maps_assistant_turns_as_output_text(monkeypatch) -> None:
    model_client = ModelClient()
    fake_client = _FakeClient(_ResponseWithText("Model reply"))
    monkeypatch.setattr(model_client, "_get_client", lambda: fake_client)

    result = asyncio.run(
        model_client.generate_text(
            messages=[
                {"role": "user", "content": "Player enters the hall."},
                {"role": "assistant", "content": "You hear distant chains."},
                {"role": "user", "content": "I light a torch."},
            ],
            reasoning_effort="none",
            model="gpt-test",
            max_output_tokens=220,
            timeout=9,
        )
    )

    assert result == "Model reply"
    assert fake_client.responses.last_kwargs is not None
    assert fake_client.responses.last_kwargs["input"] == [
        {
            "role": "user",
            "content": [{"type": "input_text", "text": "Player enters the hall."}],
        },
        {
            "role": "assistant",
            "content": [{"type": "output_text", "text": "You hear distant chains."}],
        },
        {
            "role": "user",
            "content": [{"type": "input_text", "text": "I light a torch."}],
        },
    ]


def test_generate_text_extracts_text_from_output_chunks(monkeypatch) -> None:
    model_client = ModelClient()
    fake_client = _FakeClient(
        _ResponseWithOutput(
            [
                _OutputItem([_ContentItem("First line"), _ContentItem("Second line")]),
            ]
        )
    )
    monkeypatch.setattr(model_client, "_get_client", lambda: fake_client)

    result = asyncio.run(
        model_client.generate_text(
            messages=[{"role": "user", "content": "hello"}],
            reasoning_effort="none",
            model="gpt-test",
            max_output_tokens=220,
            timeout=9,
        )
    )

    assert result == "First line\nSecond line"


def test_generate_text_fails_when_client_unavailable(monkeypatch) -> None:
    model_client = ModelClient()
    monkeypatch.setattr(model_client, "_get_client", lambda: None)

    with pytest.raises(RuntimeError, match="requires an OpenAI client"):
        asyncio.run(
            model_client.generate_text(
                messages=[{"role": "user", "content": "hello"}],
                reasoning_effort="none",
                model="gpt-test",
                max_output_tokens=220,
                timeout=9,
            )
        )


def test_generate_text_fails_when_provider_returns_no_text(monkeypatch) -> None:
    model_client = ModelClient()
    fake_client = _FakeClient(_ResponseWithText(""))
    monkeypatch.setattr(model_client, "_get_client", lambda: fake_client)

    with pytest.raises(RuntimeError, match="returned no text output"):
        asyncio.run(
            model_client.generate_text(
                messages=[{"role": "user", "content": "hello"}],
                reasoning_effort="none",
                model="gpt-test",
                max_output_tokens=220,
                timeout=9,
            )
        )


def _usage_response(response: Any, input_tokens: int, output_tokens: int) -> Any:
    response.usage = SimpleNamespace(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=input_tokens + output_tokens,
    )
    return response


def test_generate_text_retry_reports_the_combined_billed_usage(monkeypatch) -> None:
    model_client = ModelClient()
    first = _usage_response(_IncompleteResponseNoText(), 100, 50)
    second = _usage_response(_ResponseWithText("Recovered output"), 100, 30)
    monkeypatch.setattr(model_client, "_get_client", lambda: _FakeClient([first, second]))

    result = asyncio.run(
        model_client.generate_text(
            messages=[{"role": "user", "content": "hello"}],
            reasoning_effort="none",
            model="gpt-test",
            max_output_tokens=220,
            timeout=9,
            return_usage=True,
        )
    )

    assert result.output == "Recovered output"
    assert result.usage == ModelUsage(input_tokens=200, output_tokens=80, total_tokens=280)


def test_generate_text_failed_retry_carries_the_combined_usage(monkeypatch) -> None:
    model_client = ModelClient()
    first = _usage_response(_IncompleteResponseNoText(), 100, 50)
    second = _usage_response(_IncompleteResponseNoText(), 100, 50)
    monkeypatch.setattr(model_client, "_get_client", lambda: _FakeClient([first, second]))

    with pytest.raises(RuntimeError, match="returned no text output") as exc_info:
        asyncio.run(
            model_client.generate_text(
                messages=[{"role": "user", "content": "hello"}],
                reasoning_effort="none",
                model="gpt-test",
                max_output_tokens=220,
                timeout=9,
            )
        )

    assert exc_info.value.usage == ModelUsage(  # type: ignore[attr-defined]
        input_tokens=200, output_tokens=100, total_tokens=300
    )


def test_generate_text_retry_provider_error_carries_the_first_calls_usage(monkeypatch) -> None:
    model_client = ModelClient()
    first = _usage_response(_IncompleteResponseNoText(), 100, 50)
    fake_client = _FakeClient([first])
    calls = {"n": 0}
    original_create = fake_client.responses.create

    async def create(**kwargs):
        calls["n"] += 1
        if calls["n"] == 2:
            raise TimeoutError("retry timed out")
        return await original_create(**kwargs)

    monkeypatch.setattr(fake_client.responses, "create", create)
    monkeypatch.setattr(model_client, "_get_client", lambda: fake_client)

    with pytest.raises(TimeoutError) as exc_info:
        asyncio.run(
            model_client.generate_text(
                messages=[{"role": "user", "content": "hello"}],
                reasoning_effort="none",
                model="gpt-test",
                max_output_tokens=220,
                timeout=9,
            )
        )

    assert exc_info.value.usage == ModelUsage(  # type: ignore[attr-defined]
        input_tokens=100, output_tokens=50, total_tokens=150
    )


def test_sum_usage_leaves_total_unset_when_one_side_has_no_total() -> None:
    from app.ai.model_client import _sum_usage

    combined = _sum_usage(
        ModelUsage(input_tokens=10, output_tokens=5, total_tokens=15),
        ModelUsage(input_tokens=20, output_tokens=8),
    )

    assert combined == ModelUsage(input_tokens=30, output_tokens=13, total_tokens=None)


def test_extract_usage_preserves_partial_and_zero_values() -> None:
    model_client = ModelClient()

    assert model_client._extract_usage(SimpleNamespace(usage=SimpleNamespace(input_tokens=100, output_tokens=50))) == ModelUsage(input_tokens=100, output_tokens=50)
    assert model_client._extract_usage(SimpleNamespace(usage=SimpleNamespace(input_tokens=100, output_tokens=None))) == ModelUsage(input_tokens=100, output_tokens=None)
    assert model_client._extract_usage(SimpleNamespace(usage=SimpleNamespace(input_tokens=None, output_tokens=50))) == ModelUsage(input_tokens=None, output_tokens=50)
    assert model_client._extract_usage(SimpleNamespace(usage=SimpleNamespace(input_tokens=None, output_tokens=None))) is None
    assert model_client._extract_usage(SimpleNamespace(usage=SimpleNamespace(input_tokens=0, output_tokens=0))) == ModelUsage(input_tokens=0, output_tokens=0)


def test_generate_structured_uses_responses_parse(monkeypatch) -> None:
    model_client = ModelClient()
    fake_client = _FakeClient(_ParsedResponse(_ActionPayload(action="move")))
    monkeypatch.setattr(model_client, "_get_client", lambda: fake_client)

    result = asyncio.run(
        model_client.generate_structured(
            messages=[{"role": "user", "content": "hello"}],
            response_model=_ActionPayload,
            reasoning_effort="none",
            model="gpt-test",
            max_output_tokens=64,
            timeout=7,
        )
    )

    assert result == _ActionPayload(action="move")
    assert fake_client.responses.last_kwargs is not None
    assert fake_client.responses.last_kwargs["model"] == "gpt-test"
    assert fake_client.responses.last_kwargs["text_format"] == _ActionPayload


def test_generate_structured_returns_none_when_output_not_parsed(monkeypatch) -> None:
    model_client = ModelClient()
    fake_client = _FakeClient(_ParsedResponse(None))
    monkeypatch.setattr(model_client, "_get_client", lambda: fake_client)

    result = asyncio.run(
        model_client.generate_structured(
            messages=[{"role": "user", "content": "hello"}],
            response_model=_ActionPayload,
            reasoning_effort="none",
            model="gpt-test",
            max_output_tokens=64,
            timeout=7,
        )
    )

    assert result is None
    assert fake_client.responses.call_count == 1


def test_generate_structured_preserves_incomplete_response_metadata_and_usage(
    monkeypatch,
) -> None:
    model_client = ModelClient()
    fake_client = _FakeClient(_StructuredIncompleteResponse())
    monkeypatch.setattr(model_client, "_get_client", lambda: fake_client)

    result = asyncio.run(
        model_client.generate_structured(
            messages=[{"role": "user", "content": "hello"}],
            response_model=_ActionPayload,
            reasoning_effort="none",
            model="gpt-test",
            max_output_tokens=800,
            timeout=7,
            return_usage=True,
        )
    )

    assert result.output is None
    assert result.status == "incomplete"
    assert result.incomplete_details_reason == "max_output_tokens"
    assert result.usage == ModelUsage(
        input_tokens=140,
        cached_input_tokens=17,
        cache_write_input_tokens=9,
        output_tokens=70,
        reasoning_output_tokens=48,
        total_tokens=210,
    )


def test_generate_text_retry_defaults_to_an_effort_luna_supports(monkeypatch) -> None:
    model_client = ModelClient()
    fake_client = _FakeClient([_IncompleteResponseNoText(), _ResponseWithText("Recovered")])
    monkeypatch.setattr(model_client, "_get_client", lambda: fake_client)

    asyncio.run(
        model_client.generate_text(
            messages=[{"role": "user", "content": "hello"}],
            reasoning_effort="medium",
            model="gpt-test",
            max_output_tokens=500,
            timeout=9,
        )
    )

    assert fake_client.responses.last_kwargs is not None
    assert fake_client.responses.last_kwargs["reasoning"] == {"effort": "none"}
    assert fake_client.responses.last_kwargs["max_output_tokens"] == 500


def test_generate_text_refusal_fails_once_and_keeps_usage(monkeypatch) -> None:
    model_client = ModelClient()
    refusal = _usage_response(
        _ResponseWithOutput([_OutputItem([SimpleNamespace(refusal="No.")])]),  # type: ignore[list-item]
        40,
        5,
    )
    fake_client = _FakeClient(refusal)
    monkeypatch.setattr(model_client, "_get_client", lambda: fake_client)

    with pytest.raises(RuntimeError, match="returned no text output") as exc_info:
        asyncio.run(
            model_client.generate_text(
                messages=[{"role": "user", "content": "hello"}],
                reasoning_effort="none",
                model="gpt-test",
                max_output_tokens=64,
                timeout=9,
            )
        )

    assert fake_client.responses.call_count == 1
    assert exc_info.value.usage == ModelUsage(  # type: ignore[attr-defined]
        input_tokens=40, output_tokens=5, total_tokens=45
    )


def test_generate_structured_sends_the_requested_configuration(monkeypatch) -> None:
    model_client = ModelClient()
    fake_client = _FakeClient(_ParsedResponse(_ActionPayload(action="move")))
    monkeypatch.setattr(model_client, "_get_client", lambda: fake_client)

    asyncio.run(
        model_client.generate_structured(
            messages=[{"role": "user", "content": "hello"}],
            response_model=_ActionPayload,
            reasoning_effort="none",
            model="gpt-test",
            max_output_tokens=128,
            timeout=7,
        )
    )

    kwargs = fake_client.responses.last_kwargs
    assert kwargs is not None
    assert kwargs["reasoning"] == {"effort": "none"}
    assert kwargs["max_output_tokens"] == 128
    assert kwargs["timeout"] == 7
