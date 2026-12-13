"""Request building for replayed sessions: Claude Code 2.1.330 for Claude models, Codex CLI 0.172.0 for GPT models."""
from . import claude_code, codex_cli, transcripts  # noqa: F401


def model_family(model_name):
    """'claude' or 'gpt' from an Inspect model name such as anthropic/claude-opus-5-5 or openai/gpt-6.2-sol."""
    name = model_name.split("/")[-1]
    if name in claude_code.models() or name.startswith("claude"):
        return "claude", name
    if name in codex_cli.models() or name.startswith("gpt"):
        return "gpt", name
    raise ValueError(f"{model_name}: only Claude models (Claude Code template) and GPT models (Codex CLI template) "
                     "are supported")


def inspect_inputs(model_name, sample):
    """-> (messages, tools, GenerateConfig, tool_choice) for one data row and model."""
    fam, name = model_family(model_name)
    mod = claude_code if fam == "claude" else codex_cli
    tools_on = bool(sample.get("tools"))
    msgs, tools, cfg = mod.inspect_inputs(name, sample["history"], sample["ask"], sample["context"], tools_on)
    tool_choice = ("auto" if tools_on else "none") if tools else None
    return msgs, tools, cfg, tool_choice
