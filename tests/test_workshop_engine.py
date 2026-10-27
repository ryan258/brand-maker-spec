import os
from unittest.mock import MagicMock, patch

import pytest
from openai import OpenAI

from brand_workshop import state
from brand_workshop.engine import (
    _review_artifacts_guided,
    chat,
    extract_artifacts,
    get_client,
    review_artifacts,
    run_conversation,
    run_gate_check,
)


def test_gate_check_failure_returns_false():
    """P1: Gate check failures should default to false to avoid incorrectly completing phases."""
    mock_client = MagicMock(spec=OpenAI)
    # Simulate the model returning completely unparseable garbage or a malformed response
    mock_client.chat.completions.create.return_value.choices = [
        MagicMock(message=MagicMock(content="Oops! Something went wrong! No JSON here."))
    ]

    passed, reasoning = run_gate_check(mock_client, "00-spark", {})

    # It must fail closed, not open
    assert passed is False
    assert (
        "passing by default" not in reasoning.lower()
    )  # Original bug returned True, "... passing by default"


def test_living_brand_gate_always_passes_even_on_parse_failure():
    """P1: Living Brand is the final phase and has no real pass/fail gate —
    it must not get stuck 'not passed' just because the model's JSON didn't parse."""
    mock_client = MagicMock(spec=OpenAI)
    mock_client.chat.completions.create.return_value.choices = [
        MagicMock(message=MagicMock(content="not json"))
    ]

    passed, _ = run_gate_check(mock_client, "08-living-brand", {})

    assert passed is True


@patch.dict(os.environ, {"OPENROUTER_API_KEY": "test-key-env"})
def test_client_setup_without_config(tmp_path):
    """P2: Client setup shouldn't crash if config.json does not exist and ENV is sufficient."""
    tmp_config_file = tmp_path / "config.json"
    with (
        patch("brand_workshop.state.CONFIG_FILE", tmp_config_file),
        patch("brand_workshop.engine.get_api_key", return_value="test-key-env"),
    ):
        # Ensure config.json doesn't exist
        assert not tmp_config_file.exists()

        # This originally raised FileNotFoundError because load_config assumed it exists
        client = get_client()

        assert client.api_key == "test-key-env"
        assert str(client.base_url) == state.DEFAULT_BASE_URL + "/"


@patch("brand_workshop.engine.save_phase")
@patch("brand_workshop.engine.load_phase")
@patch("brand_workshop.engine.get_prior_artifacts", return_value={})
@patch("brand_workshop.engine.get_client")
@patch("brand_workshop.engine.console")
def test_ctrl_c_at_prompt_exits_cleanly(
    mock_console, mock_get_client, mock_prior, mock_load_phase, mock_save_phase
):
    """P3: Ctrl-C while waiting for input must exit the loop, not hang.
    Regression test for a custom SIGINT handler that swallowed the interrupt
    instead of letting input() raise KeyboardInterrupt.
    """
    mock_load_phase.return_value = {
        "phase": "00-spark",
        "model": "x",
        "status": "in_progress",
        "conversation": [{"role": "assistant", "content": "hi"}],
        "artifacts": None,
        "gate_passed": None,
        "gate_reasoning": None,
    }
    mock_console.input.side_effect = KeyboardInterrupt

    run_conversation("00-spark")  # must return promptly, not hang or raise

    assert mock_save_phase.called


@patch("brand_workshop.engine.typer.confirm", return_value=True)
@patch("brand_workshop.engine.review_artifacts", side_effect=lambda artifacts, **kwargs: artifacts)
@patch("brand_workshop.engine.run_gate_check")
@patch(
    "brand_workshop.engine.extract_artifacts",
    return_value={"spark_statement": "x", "spark_type": "y"},
)
@patch("brand_workshop.engine.unlock_next_phase", return_value=None)
@patch("brand_workshop.engine.set_phase_status")
@patch("brand_workshop.engine.save_phase")
@patch("brand_workshop.engine.load_phase")
@patch("brand_workshop.engine.get_prior_artifacts", return_value={})
@patch("brand_workshop.engine.get_client")
@patch("brand_workshop.engine.console")
def test_force_bypasses_gate_check(
    mock_console,
    mock_get_client,
    mock_prior,
    mock_load_phase,
    mock_save_phase,
    mock_set_status,
    mock_unlock,
    mock_extract,
    mock_run_gate_check,
    mock_review,
    mock_confirm,
):
    """/force must complete the phase without ever calling run_gate_check."""
    mock_load_phase.return_value = {
        "phase": "00-spark",
        "model": "x",
        "status": "in_progress",
        "conversation": [{"role": "assistant", "content": "hi"}],
        "artifacts": None,
        "gate_passed": None,
        "gate_reasoning": None,
    }
    mock_console.input.side_effect = ["/force"]

    run_conversation("00-spark")

    mock_run_gate_check.assert_not_called()
    mock_set_status.assert_called_once()
    assert mock_set_status.call_args.args == ("00-spark", "completed")


@patch("brand_workshop.engine.get_accessible_mode", return_value=True)
@patch("brand_workshop.engine.save_phase")
@patch("brand_workshop.engine.set_phase_status")
@patch("brand_workshop.engine.load_phase", return_value=None)
@patch("brand_workshop.engine.get_prior_artifacts", return_value={})
@patch("brand_workshop.engine.get_client")
@patch("brand_workshop.engine.console")
def test_accessible_mode_injects_instructions_into_new_phase_system_prompt(
    mock_console,
    mock_get_client,
    mock_prior,
    mock_load_phase,
    mock_set_status,
    mock_save_phase,
    mock_accessible,
):
    """A brand-new phase conversation should get the accessibility instructions
    appended to its system prompt when accessible mode is on."""
    mock_console.input.side_effect = KeyboardInterrupt

    run_conversation("00-spark")

    first_call = mock_save_phase.call_args_list[0]
    phase_data = first_call.args[1]
    system_prompt = phase_data["conversation"][0]["content"]
    assert "ACCESSIBILITY MODE IS ON" in system_prompt


@patch("brand_workshop.engine.get_accessible_mode", return_value=False)
@patch("brand_workshop.engine.save_phase")
@patch("brand_workshop.engine.set_phase_status")
@patch("brand_workshop.engine.load_phase", return_value=None)
@patch("brand_workshop.engine.get_prior_artifacts", return_value={})
@patch("brand_workshop.engine.get_client")
@patch("brand_workshop.engine.console")
def test_normal_mode_excludes_accessibility_instructions(
    mock_console,
    mock_get_client,
    mock_prior,
    mock_load_phase,
    mock_set_status,
    mock_save_phase,
    mock_accessible,
):
    mock_console.input.side_effect = KeyboardInterrupt

    run_conversation("00-spark")

    first_call = mock_save_phase.call_args_list[0]
    phase_data = first_call.args[1]
    system_prompt = phase_data["conversation"][0]["content"]
    assert "ACCESSIBILITY MODE IS ON" not in system_prompt


@patch(
    "brand_workshop.engine.detect_project_context",
    return_value="README.md (excerpt): Acme Widgets helps teams ship faster.",
)
@patch("brand_workshop.engine.get_accessible_mode", return_value=False)
@patch("brand_workshop.engine.save_phase")
@patch("brand_workshop.engine.set_phase_status")
@patch("brand_workshop.engine.load_phase", return_value=None)
@patch("brand_workshop.engine.get_prior_artifacts", return_value={})
@patch("brand_workshop.engine.get_client")
@patch("brand_workshop.engine.console")
def test_detected_project_context_is_injected_into_new_phase_system_prompt(
    mock_console,
    mock_get_client,
    mock_prior,
    mock_load_phase,
    mock_set_status,
    mock_save_phase,
    mock_accessible,
    mock_detect,
):
    """When init --here embedded .brand/ in an existing project, a new phase's
    system prompt should include whatever project context was detected."""
    mock_console.input.side_effect = KeyboardInterrupt

    run_conversation("00-spark")

    first_call = mock_save_phase.call_args_list[0]
    phase_data = first_call.args[1]
    system_prompt = phase_data["conversation"][0]["content"]
    assert "PROJECT CONTEXT" in system_prompt
    assert "Acme Widgets helps teams ship faster." in system_prompt


@patch("brand_workshop.engine.detect_project_context", return_value=None)
@patch("brand_workshop.engine.get_accessible_mode", return_value=False)
@patch("brand_workshop.engine.save_phase")
@patch("brand_workshop.engine.set_phase_status")
@patch("brand_workshop.engine.load_phase", return_value=None)
@patch("brand_workshop.engine.get_prior_artifacts", return_value={})
@patch("brand_workshop.engine.get_client")
@patch("brand_workshop.engine.console")
def test_no_project_context_block_when_nothing_detected(
    mock_console,
    mock_get_client,
    mock_prior,
    mock_load_phase,
    mock_set_status,
    mock_save_phase,
    mock_accessible,
    mock_detect,
):
    mock_console.input.side_effect = KeyboardInterrupt

    run_conversation("00-spark")

    first_call = mock_save_phase.call_args_list[0]
    phase_data = first_call.args[1]
    system_prompt = phase_data["conversation"][0]["content"]
    assert "PROJECT CONTEXT" not in system_prompt


@patch("brand_workshop.engine.console")
def test_review_artifacts_guided_accepts_on_enter_and_overwrites_on_text(mock_console):
    """Enter keeps a field as-is; typing anything else overwrites it directly."""
    mock_console.input.side_effect = ["", "corrected value"]
    artifacts = {"a": "original a", "b": "original b"}

    result = _review_artifacts_guided(MagicMock(spec=OpenAI), [], artifacts)

    assert result["a"] == "original a"
    assert result["b"] == "corrected value"


@patch("brand_workshop.engine.console")
def test_review_artifacts_guided_flag_triggers_exactly_one_redo(mock_console):
    """Flagging a field with 'f' should trigger exactly one batched re-extraction call."""
    mock_client = MagicMock(spec=OpenAI)
    mock_client.chat.completions.create.return_value = MagicMock(
        choices=[MagicMock(message=MagicMock(content='{"a": "redone a"}'))]
    )
    # Round 1: flag "a". Round 2 (after the redo): accept the redone value.
    mock_console.input.side_effect = ["f", ""]

    result = _review_artifacts_guided(
        mock_client, [{"role": "user", "content": "hi"}], {"a": "original a"}
    )

    assert result["a"] == "redone a"
    assert mock_client.chat.completions.create.call_count == 1


@patch("brand_workshop.engine._review_artifacts_guided", return_value={"guided": True})
@patch("brand_workshop.engine._review_artifacts_editor", return_value={"editor": True})
@patch("brand_workshop.engine.get_accessible_mode", return_value=True)
def test_review_artifacts_dispatches_to_guided_when_accessible_and_context_available(
    mock_accessible, mock_editor, mock_guided
):
    result = review_artifacts({}, client=MagicMock(), conversation=[])
    assert result == {"guided": True}
    mock_editor.assert_not_called()


@patch("brand_workshop.engine._review_artifacts_guided", return_value={"guided": True})
@patch("brand_workshop.engine._review_artifacts_editor", return_value={"editor": True})
@patch("brand_workshop.engine.get_accessible_mode", return_value=True)
def test_review_artifacts_falls_back_to_editor_without_client_or_conversation(
    mock_accessible, mock_editor, mock_guided
):
    """Accessible mode still needs a client + conversation to redo fields — without
    them (e.g. an edit command that can't reach the network), fall back to the editor."""
    result = review_artifacts({})
    assert result == {"editor": True}
    mock_guided.assert_not_called()


def test_chat_retries_without_response_format_when_unsupported():
    """Some OpenRouter models reject response_format — chat() should retry without it."""
    mock_client = MagicMock(spec=OpenAI)
    good_response = MagicMock(choices=[MagicMock(message=MagicMock(content='{"ok": true}'))])
    mock_client.chat.completions.create.side_effect = [
        Exception("Invalid parameter: 'response_format' is not supported by this model"),
        good_response,
    ]

    result = chat(
        mock_client, [{"role": "user", "content": "hi"}], model="some/model", json_mode=True
    )

    assert result == '{"ok": true}'
    assert mock_client.chat.completions.create.call_count == 2


def test_chat_retries_once_on_empty_choices_then_succeeds():
    """Free-tier models occasionally return an empty response under load —
    chat() should retry once before giving up."""
    mock_client = MagicMock(spec=OpenAI)
    empty_response = MagicMock(choices=None)
    good_response = MagicMock(choices=[MagicMock(message=MagicMock(content="hello"))])
    mock_client.chat.completions.create.side_effect = [empty_response, good_response]

    result = chat(mock_client, [{"role": "user", "content": "hi"}], model="some/model")

    assert result == "hello"
    assert mock_client.chat.completions.create.call_count == 2


def test_chat_raises_clear_error_when_choices_stay_empty():
    """If the retry also comes back empty, raise a clear error instead of a
    cryptic 'NoneType is not subscriptable'."""
    mock_client = MagicMock(spec=OpenAI)
    mock_client.chat.completions.create.return_value = MagicMock(choices=None)

    with pytest.raises(RuntimeError, match="returned no response"):
        chat(mock_client, [{"role": "user", "content": "hi"}], model="some/model")

    assert mock_client.chat.completions.create.call_count == 2


def test_extract_artifacts_retries_once_on_invalid_json():
    """If the model's first extraction reply isn't valid JSON, retry once before giving up."""
    mock_client = MagicMock(spec=OpenAI)
    mock_client.chat.completions.create.side_effect = [
        MagicMock(choices=[MagicMock(message=MagicMock(content="not json at all"))]),
        MagicMock(
            choices=[
                MagicMock(message=MagicMock(content='{"spark_statement": "x", "spark_type": "y"}'))
            ]
        ),
    ]

    result = extract_artifacts(mock_client, "00-spark", [{"role": "user", "content": "hi"}])

    assert result == {"spark_statement": "x", "spark_type": "y"}
    assert mock_client.chat.completions.create.call_count == 2
