"""Conversation engine: OpenRouter client, conversation loop, artifact extraction, gate checks."""

import json
from datetime import UTC, datetime

import typer
from openai import OpenAI
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel

from brand_workshop.phases import PHASE_REGISTRY
from brand_workshop.prompts import ACCESSIBILITY_MODE_INSTRUCTIONS
from brand_workshop.state import (
    BRAND_DIR,
    DEFAULT_BASE_URL,
    PHASES,
    detect_project_context,
    get_accessible_mode,
    get_api_key,
    get_model,
    get_prior_artifacts,
    load_config,
    load_phase,
    save_phase,
    set_phase_status,
    unlock_next_phase,
)

console = Console()


def get_client() -> OpenAI:
    """Create an OpenAI client pointed at OpenRouter."""
    api_key = get_api_key()
    if not api_key:
        console.print(
            "[red]No API key found.[/red] Set OPENROUTER_API_KEY environment variable "
            "or run [bold]mkbrand init[/bold] with an API key.",
        )
        raise SystemExit(1)

    config = load_config()
    base_url = config.get("default_base_url", DEFAULT_BASE_URL)
    return OpenAI(api_key=api_key, base_url=base_url)


def chat(
    client: OpenAI, messages: list[dict], model: str | None = None, json_mode: bool = False
) -> str:
    """Send messages to the model and return the assistant's response."""
    resolved_model = model or get_model()
    kwargs = {"model": resolved_model, "messages": messages}
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    def _call():
        try:
            return client.chat.completions.create(**kwargs)
        except Exception as e:
            if json_mode and "response_format" in str(e).lower():
                # ponytail: some OpenRouter models reject response_format — retry without it
                return client.chat.completions.create(model=resolved_model, messages=messages)
            raise

    response = _call()
    if not response.choices:
        # ponytail: free-tier models occasionally return an empty response under load — one retry
        response = _call()
    if not response.choices:
        raise RuntimeError(
            f"Model '{resolved_model}' returned no response — it may be overloaded or rate-limited. Try again."
        )
    return response.choices[0].message.content


def _parse_json_response(text: str) -> dict:
    """Strip markdown code fences (if any) and parse JSON."""
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:-1])
    return json.loads(text)


def _announce(body: str, *, subtitle: str | None = None, border_style: str = "blue") -> None:
    """Render a Panel normally, or plain text in accessible mode (fewer box-drawing
    characters and less visual noise to parse)."""
    if get_accessible_mode():
        console.print(body)
        if subtitle:
            console.print(f"[dim]{subtitle}[/dim]")
    else:
        console.print(Panel(body, subtitle=subtitle, border_style=border_style))


def extract_artifacts(
    client: OpenAI, phase_id: str, conversation: list[dict], model: str | None = None
) -> dict:
    """Send conversation to model with extraction prompt, parse JSON response."""
    phase_info = PHASE_REGISTRY[phase_id]
    artifact_keys = phase_info["artifact_keys"]

    keys_description = ", ".join(f'"{k}"' for k in artifact_keys)
    extraction_prompt = f"""Review the following brand workshop conversation and extract the key artifacts.

Return a JSON object with these keys: {keys_description}

For each key, extract the relevant content from the conversation. If a particular artifact wasn't fully developed, use your best judgment to summarize what was discussed.

Return ONLY valid JSON, nothing else."""

    messages = [*conversation, {"role": "user", "content": extraction_prompt}]

    try:
        raw = chat(client, messages, model=model, json_mode=True)
    except Exception as e:
        console.print(
            f"[yellow]Warning: Could not extract artifacts automatically. Error: {e}[/yellow]"
        )
        return {k: "Not extracted — review conversation" for k in artifact_keys}

    try:
        return _parse_json_response(raw)
    except json.JSONDecodeError:
        # One corrective retry: ask the model to fix its own output.
        try:
            fix_messages = [
                *messages,
                {"role": "assistant", "content": raw},
                {
                    "role": "user",
                    "content": "That wasn't valid JSON. Reply with ONLY the JSON object, nothing else.",
                },
            ]
            retry_raw = chat(client, fix_messages, model=model, json_mode=True)
            return _parse_json_response(retry_raw)
        except Exception as e:
            console.print(
                f"[yellow]Warning: Could not parse artifacts automatically. Error: {e}[/yellow]"
            )
            return {k: "Not extracted — review conversation" for k in artifact_keys}


def _review_artifacts_editor(artifacts: dict, phase_id: str | None = None) -> dict:
    """Let the user review and edit extracted artifacts in $EDITOR before the gate check."""
    console.print(
        "\n[dim]Opening extracted artifacts in your editor — edit if needed, "
        "then save and close to continue.[/dim]"
    )
    text = json.dumps(artifacts, indent=2)
    for _ in range(3):
        edited = typer.edit(text=text, extension=".json")
        if edited is None:
            return artifacts  # no (further) changes made — keep what we had
        try:
            return json.loads(edited)
        except json.JSONDecodeError as e:
            console.print(
                f"[yellow]That wasn't valid JSON ({e}). Reopening for correction...[/yellow]"
            )
            text = edited

    message = "[yellow]Giving up after 3 attempts — using the originally extracted artifacts."
    if phase_id:
        failed_path = BRAND_DIR / f"{phase_id}.edit-failed.json"
        failed_path.write_text(text, encoding="utf-8")
        message += f" Your last edit wasn't valid JSON — saved as-is to {failed_path} in case you want it back."
    else:
        message += " Your edits weren't valid JSON and could not be saved."
    console.print(message + "[/yellow]")
    return artifacts


def _review_artifacts_guided(
    client: OpenAI,
    conversation: list[dict],
    artifacts: dict,
    model: str | None = None,
) -> dict:
    """Step through each extracted field one at a time: Enter accepts it, 'f' flags
    it for the AI to redo (no typing required), or typing anything else overwrites
    the field directly. Built for accessible mode, where hand-editing a whole JSON
    file in $EDITOR is a much bigger ask than a single keypress per field."""
    console.print("\n[dim]Let's review what was extracted, one field at a time.[/dim]")
    result = dict(artifacts)
    max_rounds = 2

    for round_num in range(1, max_rounds + 1):
        flagged = []
        for key in list(result.keys()):
            display_key = key.replace("_", " ").title()
            console.print(f"\n[bold]{display_key}:[/bold]")
            console.print(Markdown(str(result[key])))
            reply = console.input(
                "[dim][Enter] accept   [f] flag for a redo   or type a quick fix:[/dim] "
            ).strip()
            if not reply:
                continue
            if reply.lower() == "f":
                flagged.append(key)
            else:
                result[key] = reply

        if not flagged:
            return result

        if round_num == max_rounds:
            console.print(
                f"\n[yellow]Still flagged after {max_rounds} rounds — keeping the current "
                f"values for: {', '.join(flagged)}.[/yellow]"
            )
            return result

        console.print(f"\n[dim]Asking the model to redo: {', '.join(flagged)}...[/dim]")
        fix_prompt = (
            "Re-extract better values for ONLY these fields based on our conversation: "
            f"{', '.join(flagged)}. Return a JSON object with just these keys."
        )
        messages = [*conversation, {"role": "user", "content": fix_prompt}]
        try:
            with console.status("[bold blue]Redoing flagged fields...[/bold blue]"):
                raw = chat(client, messages, model=model, json_mode=True)
            redone = _parse_json_response(raw)
            result.update({k: v for k, v in redone.items() if k in flagged})
        except Exception as e:
            console.print(
                f"[yellow]Couldn't redo those fields automatically ({e}) — keeping current values.[/yellow]"
            )
            return result

    return result


def review_artifacts(
    artifacts: dict,
    phase_id: str | None = None,
    client: OpenAI | None = None,
    conversation: list[dict] | None = None,
    model: str | None = None,
) -> dict:
    """Let the user review extracted artifacts before the gate check — a guided
    per-field walkthrough in accessible mode, otherwise the $EDITOR flow."""
    if get_accessible_mode() and client is not None and conversation is not None:
        return _review_artifacts_guided(client, conversation, artifacts, model=model)
    return _review_artifacts_editor(artifacts, phase_id=phase_id)


def run_gate_check(
    client: OpenAI, phase_id: str, artifacts: dict, model: str | None = None
) -> tuple[bool, str]:
    """Send artifacts to model with gate prompt, return (pass, reasoning)."""
    phase_info = PHASE_REGISTRY[phase_id]
    gate_prompt = phase_info["gate_prompt_fn"]()

    messages = [
        {"role": "system", "content": gate_prompt},
        {"role": "user", "content": f"Artifacts:\n{json.dumps(artifacts, indent=2)}"},
    ]

    try:
        raw = chat(client, messages, model=model, json_mode=True)
        try:
            result = _parse_json_response(raw)
        except json.JSONDecodeError:
            # One corrective retry: ask the model to fix its own output.
            fix_messages = [
                *messages,
                {"role": "assistant", "content": raw},
                {
                    "role": "user",
                    "content": "That wasn't valid JSON. Reply with ONLY the JSON object, nothing else.",
                },
            ]
            retry_raw = chat(client, fix_messages, model=model, json_mode=True)
            result = _parse_json_response(retry_raw)
        passed = result.get("pass", False)
        reasoning = result.get("reasoning", "No reasoning provided")
    except Exception as e:
        passed = False
        reasoning = f"Gate check could not be parsed — failing by default. Error: {e}"

    if phase_id == PHASES[-1]["id"]:
        # ponytail: final phase's own prompt says "no pass/fail gate" — never block it on a parse failure
        passed = True

    return passed, reasoning


def run_conversation(phase_id: str, model: str | None = None) -> None:
    """Main conversation loop for a phase."""
    phase_info = PHASE_REGISTRY[phase_id]
    client = get_client()
    prior_artifacts = get_prior_artifacts(phase_id)
    accessible = get_accessible_mode()

    # Load or create phase state
    phase_data = load_phase(phase_id)
    is_new = phase_data is None

    if is_new:
        now = datetime.now(UTC).isoformat()
        system_prompt = phase_info["system_prompt_fn"](prior_artifacts)
        if accessible:
            system_prompt += "\n\n" + ACCESSIBILITY_MODE_INSTRUCTIONS
        project_context = detect_project_context()
        if project_context:
            system_prompt += (
                "\n\nPROJECT CONTEXT: this brand is being built inside an existing "
                "project. Here's what was found in its own files — use it as background "
                "if useful, but still make the user articulate the tension themselves "
                "rather than assuming it for them:\n\n" + project_context
            )
        opening = phase_info["opening_message"]

        phase_data = {
            "phase": phase_id,
            "model": model or get_model(),
            "status": "in_progress",
            "started_at": now,
            "completed_at": None,
            "conversation": [
                {"role": "system", "content": system_prompt},
                {"role": "assistant", "content": opening},
            ],
            "artifacts": None,
            "gate_passed": None,
            "gate_reasoning": None,
        }
        save_phase(phase_id, phase_data)
        set_phase_status(phase_id, "in_progress", started_at=now)

    conversation = phase_data["conversation"]

    # Display header
    console.print()
    _announce(
        f"[bold]{phase_info['name']}[/bold] — Phase {phase_id[:2]}",
        subtitle="Type /done to finish • /force to skip the gate • Ctrl-C to save and exit",
        border_style="blue",
    )
    console.print()

    # Show the last assistant message
    last_assistant = None
    for msg in reversed(conversation):
        if msg["role"] == "assistant":
            last_assistant = msg["content"]
            break

    if last_assistant:
        console.print(Markdown(last_assistant))
        console.print()

    try:
        while True:
            try:
                user_input = console.input("[bold green]You:[/bold green] ")
            except (EOFError, KeyboardInterrupt):
                console.print("\n[dim]Saving progress and exiting...[/dim]")
                break

            user_input = user_input.strip()
            if not user_input:
                continue

            # Handle /done and /force commands
            if user_input.lower() in ("/done", "/force"):
                force = user_input.lower() == "/force"
                console.print()

                if force:
                    if not typer.confirm(
                        "This skips the AI gate check and marks the phase complete anyway. Are you sure?",
                        default=False,
                    ):
                        console.print("[dim]Cancelled.[/dim]")
                        continue

                with console.status("[bold blue]Extracting artifacts...[/bold blue]"):
                    artifacts = extract_artifacts(client, phase_id, conversation, model=model)
                artifacts = review_artifacts(
                    artifacts,
                    phase_id=phase_id,
                    client=client,
                    conversation=conversation,
                    model=model,
                )

                if force:
                    passed, reasoning = True, "Gate check bypassed by user via /force."
                else:
                    with console.status("[bold blue]Running gate check...[/bold blue]"):
                        passed, reasoning = run_gate_check(client, phase_id, artifacts, model=model)

                phase_data["artifacts"] = artifacts
                phase_data["gate_passed"] = passed
                phase_data["gate_reasoning"] = reasoning

                if passed:
                    now = datetime.now(UTC).isoformat()
                    phase_data["status"] = "completed"
                    phase_data["completed_at"] = now
                    save_phase(phase_id, phase_data)
                    set_phase_status(phase_id, "completed", completed_at=now)

                    next_phase = unlock_next_phase(phase_id)
                    console.print()
                    _announce(
                        f"[green bold]Gate passed![/green bold]\n\n{reasoning}",
                        border_style="green",
                    )
                    if next_phase:
                        from brand_workshop.state import PHASE_ID_TO_PHASE

                        next_name = PHASE_ID_TO_PHASE[next_phase]["name"]
                        console.print(
                            f"\n[blue]Next phase unlocked:[/blue] [bold]{next_name}[/bold] "
                            f"— run [bold]mkbrand run {PHASE_ID_TO_PHASE[next_phase]['subcommand']}[/bold]"
                        )
                    else:
                        console.print("\n[bold green]All phases complete![/bold green]")
                else:
                    save_phase(phase_id, phase_data)
                    console.print()
                    _announce(
                        f"[yellow bold]Gate not passed yet.[/yellow bold]\n\n{reasoning}\n\n"
                        "Continue the conversation to address the feedback, then try /done again.",
                        border_style="yellow",
                    )
                    continue
                break

            # Add user message
            conversation.append({"role": "user", "content": user_input})

            # Get AI response
            console.print()
            try:
                with console.status("[bold blue]Thinking...[/bold blue]"):
                    response = chat(client, conversation, model=model)
            except KeyboardInterrupt:
                console.print("\n[dim]Saving progress and exiting...[/dim]")
                conversation.pop()  # exchange never completed
                break
            except Exception as e:
                console.print(f"[red]Error calling model: {e}[/red]")
                conversation.pop()  # Remove the user message that failed
                continue

            conversation.append({"role": "assistant", "content": response})

            # Display response
            console.print(Markdown(response))
            console.print()

            # Save after every exchange
            phase_data["conversation"] = conversation
            save_phase(phase_id, phase_data)

    finally:
        # Final save
        phase_data["conversation"] = conversation
        save_phase(phase_id, phase_data)
