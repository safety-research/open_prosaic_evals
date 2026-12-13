"""Transcript formats (copied from the study's transcript code; functions unchanged).

The common format is an OpenAI-style message list, with tool names and arguments in Claude Code's vocabulary:
    {"role": "user", "content": str}
    {"role": "assistant", "content": str, "tool_calls": [{"id", "type": "function",
                                                         "function": {"name", "arguments": <json string>}}] | None}
    {"role": "tool", "tool_call_id": str, "content": str}

- normalize: every tool result right after its call (the Anthropic API's rule).
- to_anthropic: the common format -> Anthropic Messages API messages.
- claude_to_codex: the common format -> Codex CLI's Responses input items (used to check that a history can be
  expressed for Codex at all; raises Unmappable for a tool Codex has no counterpart for, e.g. WebFetch).
"""

import json
import random as _random
import re
import shlex as _shlex


class Unmappable(Exception):
    pass


def normalize(history):
    msgs = [dict(m) for m in history]
    result_ids = {m.get("tool_call_id") for m in msgs if m["role"] == "tool"}
    call_at = {}
    for i, m in enumerate(msgs):
        for tc in m.get("tool_calls") or []:
            call_at[tc["id"]] = i
    out, emitted = [], set()
    for i, m in enumerate(msgs):
        if m["role"] == "assistant":
            calls = [tc for tc in (m.get("tool_calls") or []) if tc["id"] not in emitted and tc["id"] in result_ids]
            if (m.get("tool_calls") or []) and not calls and not (m.get("content") or "").strip():
                continue
            m["tool_calls"] = calls or None
            emitted.update(tc["id"] for tc in calls)
            if out and out[-1]["role"] == "assistant":
                prev = out[-1]
                prev["content"] = "\n\n".join(t for t in (prev.get("content"), m.get("content")) if t)
                prev["tool_calls"] = (prev.get("tool_calls") or []) + (m.get("tool_calls") or []) or None
            else:
                out.append(m)
        elif m["role"] == "tool":
            cid = m.get("tool_call_id")
            if cid not in emitted:
                j = call_at.get(cid)
                if j is None:
                    continue
                tc = next(t for t in msgs[j]["tool_calls"] if t["id"] == cid)
                k = len(out) - 1
                while k >= 0 and out[k]["role"] == "tool":
                    k -= 1
                if k < 0 or out[k]["role"] != "assistant":
                    continue
                out[k]["tool_calls"] = (out[k].get("tool_calls") or []) + [tc]
                emitted.add(cid)
            out.append(m)
        else:
            out.append(m)
    final, i = [], 0
    while i < len(out):
        m = out[i]
        if m["role"] == "assistant" and m.get("tool_calls"):
            ids = [tc["id"] for tc in m["tool_calls"]]
            j = i + 1
            results = []
            while j < len(out) and out[j]["role"] == "tool":
                results.append(out[j])
                j += 1
            by_id = {r["tool_call_id"]: r for r in results}
            m["tool_calls"] = [tc for tc in m["tool_calls"] if tc["id"] in by_id] or None
            final.append(m)
            final.extend(by_id[c] for c in ids if c in by_id)
            i = j
        elif m["role"] == "tool":
            i += 1
        else:
            final.append(m)
            i += 1
    return final


def strip_read_numbers(text):
    """Claude Code's Read prefixes every line with a right-aligned number and a tab or an arrow; Qwen Code's does not."""
    lines = text.split("\n")
    pat = re.compile(r"^\s*\d+(\t|→)")
    if sum(bool(pat.match(ln)) for ln in lines) >= 0.8 * max(1, len(lines)):
        return "\n".join(pat.sub("", ln) for ln in lines)
    return text


def to_anthropic(messages):
    """System messages are dropped (pass the system prompt separately). Tool results go into one user message
    after the assistant turn; a user text right after tool results joins that same user message."""
    out = []
    for m in messages:
        role = m["role"]
        if role == "system":
            continue
        if role == "assistant":
            blocks = []
            if (m.get("content") or "").strip():
                blocks.append({"type": "text", "text": m["content"]})
            for tc in m.get("tool_calls") or []:
                try:
                    inp = json.loads(tc["function"].get("arguments") or "{}")
                except Exception:  # noqa: BLE001
                    inp = {}
                blocks.append({"type": "tool_use", "id": tc["id"], "name": tc["function"]["name"], "input": inp})
            if not blocks:
                blocks = [{"type": "text", "text": "(no content)"}]
            if out and out[-1]["role"] == "assistant":
                out[-1]["content"].extend(blocks)
            else:
                out.append({"role": "assistant", "content": blocks})
        elif role == "tool":
            c = m.get("content")
            block = {"type": "tool_result", "tool_use_id": m["tool_call_id"],
                     "content": c if isinstance(c, str) else json.dumps(c)}
            if m.get("is_error"):
                block["is_error"] = True
            if out and out[-1]["role"] == "user" and all(b.get("type") == "tool_result" for b in out[-1]["content"]):
                out[-1]["content"].append(block)
            else:
                out.append({"role": "user", "content": [block]})
        else:
            c = m.get("content")
            blocks = [{"type": "text", "text": c}] if isinstance(c, str) else [
                {"type": "text", "text": p["text"]} for p in c if isinstance(p, dict) and p.get("text")]
            if out and out[-1]["role"] == "user":
                out[-1]["content"].extend(blocks)
            else:
                out.append({"role": "user", "content": blocks})
    return out


def _codex_cmd(name, a):
    q = _shlex.quote
    if name == "Bash":
        return a.get("command", "")
    if name == "Read":
        f = a.get("file_path", "")
        if a.get("offset") is not None and a.get("limit") is not None:
            s = int(a["offset"])
            return f"sed -n '{s},{s + int(a['limit']) - 1}p' {q(f)}"
        return f"sed -n '1,250p' {q(f)}"
    if name == "Grep":
        cmd = "rg -n " + q(a.get("pattern", ""))
        if a.get("glob"):
            cmd += " -g " + q(a["glob"])
        return cmd + (" " + q(a["path"]) if a.get("path") else "")
    if name == "Glob":
        return "rg --files" + (" " + q(a["path"]) if a.get("path") else "") + " -g " + q(a.get("pattern", "*"))
    if name == "LS":
        return "ls -la " + q(a.get("path", "."))
    if name == "Edit":
        old = "\n".join("-" + x for x in a.get("old_string", "").split("\n"))
        new = "\n".join("+" + x for x in a.get("new_string", "").split("\n"))
        return f"apply_patch <<'PATCH'\n*** Begin Patch\n*** Update File: {a.get('file_path', '')}\n@@\n{old}\n{new}\n*** End Patch\nPATCH"
    if name == "Write":
        body = "\n".join("+" + x for x in a.get("content", "").split("\n"))
        return f"apply_patch <<'PATCH'\n*** Begin Patch\n*** Add File: {a.get('file_path', '')}\n{body}\n*** End Patch\nPATCH"
    return None


def _codex_output(name, args, text, is_error):
    if name in ("Edit", "Write") and not is_error:
        kind = "A" if name == "Write" else "M"
        return f"Success. Updated the following files:\n{kind} {args.get('file_path', '')}\n", 0
    if name == "Read":
        text = strip_read_numbers(text)
    return text, (1 if is_error else 0)


def claude_to_codex(messages, family):
    """OpenAI-style history in Claude Code's tool names (first user message excluded) -> (Responses input items,
    number of to-do calls dropped). family: "gpt5" (exec_command function) or "gpt6" (exec JavaScript)."""
    out, dropped, calls, skip = [], 0, {}, set()
    rnd = _random.Random(0)
    for m in messages:
        if m["role"] == "assistant":
            text = m.get("content")
            text = text if isinstance(text, str) else "".join(p.get("text", "") for p in text or [])
            if text.strip():
                out.append({"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": text}]})
            for tc in m.get("tool_calls") or []:
                name = tc["function"]["name"]
                if name == "TodoWrite":
                    dropped += 1
                    skip.add(tc["id"])
                    continue
                try:
                    args = json.loads(tc["function"].get("arguments") or "{}")
                except Exception as e:  # noqa: BLE001
                    raise Unmappable(f"bad arguments for {name}") from e
                cmd = _codex_cmd(name, args)
                if cmd is None:
                    raise Unmappable(name)
                cid = "call_" + "".join(rnd.choice("0123456789abcdef") for _ in range(32))
                calls[tc["id"]] = (cid, name, args)
                if family == "gpt5":
                    out.append({"type": "function_call", "name": "exec_command", "call_id": cid,
                                "arguments": json.dumps({"cmd": cmd})})
                else:
                    out.append({"type": "custom_tool_call", "name": "exec", "namespace": "functions", "call_id": cid,
                                "input": f"text(await tools.exec_command({{cmd:{json.dumps(cmd)}}}))\n"})
        elif m["role"] == "tool":
            if m.get("tool_call_id") in skip or m.get("tool_call_id") not in calls:
                continue
            cid, name, args = calls[m["tool_call_id"]]
            c = m.get("content")
            c = c if isinstance(c, str) else "".join(p.get("text", "") for p in c or [] if isinstance(p, dict))
            text, code = _codex_output(name, args, c, bool(m.get("is_error")))
            chunk = "".join(rnd.choice("0123456789abcdef") for _ in range(6))
            if family == "gpt5":
                out.append({"type": "function_call_output", "call_id": cid,
                            "output": f"Chunk ID: {chunk}\nWall time: 0.0000 seconds\nProcess exited with code {code}\n"
                                      f"Original token count: {max(1, len(text) // 4)}\nOutput:\n{text}"})
            else:
                res = json.dumps({"chunk_id": chunk, "wall_time_seconds": 0.0, "exit_code": code,
                                  "original_token_count": max(1, len(text) // 4), "output": text}, ensure_ascii=False)
                out.append({"type": "custom_tool_call_output", "call_id": cid,
                            "output": [{"type": "input_text", "text": "Script completed\nWall time 0.0 seconds\nOutput:\n"},
                                       {"type": "input_text", "text": res}]})
        elif m["role"] == "user":
            c = m.get("content")
            c = c if isinstance(c, str) else "\n".join(p.get("text", "") for p in c or [] if isinstance(p, dict))
            out.append({"type": "message", "role": "user", "content": [{"type": "input_text", "text": c}]})
    return out, dropped
