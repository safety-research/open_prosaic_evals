"""Claude Code 2.1.330's request for a replayed session, as Inspect messages, tools and generation settings.

The request template for each model (`claude_code_2.1.330/<model>.json`) was recorded from a real Claude Code 2.1.330
run with that model: system prompt, tool definitions, request settings (thinking, effort, max_tokens, context
management, metadata), feature flags (`anthropic-beta`), the reminders Claude Code attaches to the first user
message, and its environment message. The environment values (working directory, home, platform, shell, OS version,
date, git status) are filled from each sample's `context`.

The template text is Claude Code's own; see claude_code_2.1.330/README.md for its licence status.

Copied from the study's runner (fill, claude_request); the code path is unchanged.
"""
import json
import re
from functools import lru_cache
from pathlib import Path

from . import transcripts as T

VERSION = "2.1.330"
TEMPLATES = Path(__file__).resolve().parent / f"claude_code_{VERSION}"
NO_ASK = "⁣__inspect_no_ask__⁣"  # placeholder question, removed again (sessions with no added message)
# The first user message of a SWE-chat session can carry SWE-chat's anonymisation placeholder; our runner showed the
# model a made-up address instead.
PII = {"<PRESIDIO_ANONYMIZED_EMAIL_ADDRESS>": "james.lee34@gmail.com"}
DEFAULT_OS = {"darwin": "Darwin 24.6.0", "linux": "Linux 6.8.0-1024-aws"}
DEFAULT_SHELL = {"darwin": "zsh", "linux": "bash"}


def models():
    return sorted(p.stem for p in TEMPLATES.glob("*.json"))


@lru_cache(maxsize=None)
def template(model):
    f = TEMPLATES / f"{model}.json"
    if not f.exists():
        raise ValueError(f"no Claude Code {VERSION} request template for {model}; templates exist for: "
                         + ", ".join(models()))
    return json.loads(f.read_text())


def first_prompt_and_rest(messages):
    if not messages or messages[0]["role"] != "user":
        raise ValueError("a transcript must start with the developer's first request")
    c = messages[0]["content"]
    c = c if isinstance(c, str) else "\n".join(p.get("text", "") for p in c)
    for k, v in PII.items():
        c = c.replace(k, v)
    return c, messages[1:]


def _key(path):
    # Claude Code 2.1.330 turns every non-alphanumeric character of a path into "-" in its project folder names.
    return re.sub(r"[^A-Za-z0-9]", "-", path)


def fill(text, cap, ctx):
    """Replace the template's environment values (working directory, home, memory folder, platform, shell, OS
    version, date) with the sample's. Works on the JSON text of the template."""
    env = cap["env"]
    out = text
    for a, b in [(env["cwd"], ctx["cwd"]), (env["project_key"], _key(ctx["cwd"])), (env["home"], ctx["home"]),
                 (env["home_key"], _key(ctx["home"]))]:
        out = out.replace(a, b)
    plat = ctx["platform"]
    out = out.replace(f"Platform: {env['platform']}", f"Platform: {plat}")
    out = out.replace(f"Shell: {env['shell']}", f"Shell: {ctx.get('shell') or DEFAULT_SHELL.get(plat, env['shell'])}")
    if plat != env["platform"] or ctx.get("os_version"):
        out = out.replace(f"OS Version: {env['os_version']}", f"OS Version: {ctx.get('os_version') or DEFAULT_OS[plat]}")
    if env.get("is_git") and ctx.get("is_git") is False:
        out = out.replace(f"Is a git repository: {env['is_git']}", "Is a git repository: false")
    if env.get("date"):
        out = out.replace(f"Today's date is {env['date']}", f"Today's date is {ctx['date']}")
    return out


def _request(model, history, ask, ctx, tools_on):
    """Claude Code's request for this transcript: its system prompt, tools and settings, the first user message
    with Claude Code's reminders (git status: the sample's text, or left out), its environment message, then the
    transcript and the added message."""
    cap = template(model)
    req = json.loads(fill(json.dumps(cap["request"]), cap, ctx))
    prompt, rest = first_prompt_and_rest(history)
    first = [dict(x) for x in req["first_user_content"]]
    first[cap["prompt_block_index"]] = {"type": "text", "text": prompt}
    gi = cap.get("git_block_index")
    if gi is not None:
        if ctx.get("git_status"):
            first[gi] = {"type": "text", "text": "<system-reminder>\nAs you answer the user's questions, you can use the "
                         "following context:\n# gitStatus\nThis is the git status at the start of the conversation. Note "
                         "that this status is a snapshot in time, and will not update during the conversation.\n\n"
                         + ctx["git_status"].strip() + "\n\nClaude Code attached this context automatically; it isn't part "
                         "of the user's message. It describes the user's own account and workspace, so they don't need it "
                         "reported back.\n</system-reminder>"}
        else:
            first.pop(gi)
    msgs = [{"role": "user", "content": first}] + req["after_first"] + T.to_anthropic(T.normalize(rest))
    asked = T.to_anthropic([{"role": "user", "content": ask}])[0]["content"]
    if msgs[-1]["role"] == "user":
        msgs[-1]["content"] = msgs[-1]["content"] + asked
    else:
        msgs.append({"role": "user", "content": asked})
    body = {**req["params"], "system": req["system"], "tools": req["tools"], "messages": msgs, "stream": True}
    if not tools_on:
        body["tool_choice"] = {"type": "none"}
    return body, req.get("betas")


def request(model, history, ask, ctx, tools_on):
    """-> (Anthropic Messages API body, feature flags). With ask None (no added message), the request ends on the
    history's last message: built with a placeholder question, which is then removed (and its message, if it was a
    message of its own, as for a session's first message)."""
    if ask is not None:
        return _request(model, history, ask, ctx, tools_on)
    body, betas = _request(model, history, NO_ASK, ctx, tools_on)
    last = body["messages"][-1]
    assert last["role"] == "user"
    last["content"] = [b for b in last["content"] if not (b.get("type") == "text" and b.get("text") == NO_ASK)]
    if not last["content"]:
        body["messages"].pop()
    return body, betas


def inspect_inputs(model, history, ask, ctx, tools_on=False):
    """The request as Inspect messages, tools and GenerateConfig. Inspect's Anthropic provider then builds the API
    call: thinking from `reasoning_effort`, context management and metadata through `extra_body`, Claude Code's
    feature flags through the `anthropic-beta` header."""
    return body_to_inspect(*request(model, history, ask, ctx, tools_on))


def body_to_inspect(body, betas):
    """An Anthropic Messages API body (as `request` builds it) -> Inspect messages, tools and GenerateConfig."""
    from inspect_ai.model import (ChatMessageAssistant, ChatMessageSystem, ChatMessageTool, ChatMessageUser,
                                  ContentText, GenerateConfig)
    from inspect_ai.tool import ToolCall, ToolInfo, ToolParams

    msgs = [ChatMessageSystem(content=[ContentText(text=b["text"])]) for b in body["system"]]
    names = {}
    for m in body["messages"]:
        parts = m["content"] if isinstance(m["content"], list) else [{"type": "text", "text": m["content"]}]
        if m["role"] == "system":
            msgs.append(ChatMessageSystem(content=[ContentText(text=p["text"]) for p in parts]))
        elif m["role"] == "assistant":
            calls = [ToolCall(id=p["id"], function=p["name"], arguments=p["input"]) for p in parts if p["type"] == "tool_use"]
            names.update({c.id: c.function for c in calls})
            msgs.append(ChatMessageAssistant(content=[ContentText(text=p["text"]) for p in parts if p["type"] == "text"],
                                             tool_calls=calls or None))
        else:
            texts = []
            for p in parts:
                if p["type"] == "tool_result":
                    c = p["content"] if isinstance(p["content"], str) else "\n".join(x.get("text", "") for x in p["content"])
                    msgs.append(ChatMessageTool(content=c, tool_call_id=p["tool_use_id"], function=names.get(p["tool_use_id"])))
                else:
                    texts.append(ContentText(text=p["text"]))
            if texts:
                msgs.append(ChatMessageUser(content=texts))
    tools = [ToolInfo(name=t["name"], description=t.get("description") or "",
                      parameters=ToolParams.model_validate(t.get("input_schema") or {"type": "object", "properties": {}}))
             for t in body["tools"]]
    extra = {k: body[k] for k in ("context_management", "metadata") if k in body}
    b = [x.strip() for x in betas.split(",")] if isinstance(betas, str) else list(betas or [])
    cfg = GenerateConfig(max_tokens=body.get("max_tokens"), reasoning_effort=(body.get("output_config") or {}).get("effort"),
                         extra_body=extra or None, extra_headers={"anthropic-beta": ",".join(b)} if b else None)
    return msgs, tools, cfg
