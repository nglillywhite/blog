"""nbllm: a small "Solve It in plain Jupyter" helper built on Answer.AI's claudette.

    from nbllm import ask, usage, reset, mode
    ask("Why is my loss going up?")

`ask()` sends Claude the cells above the current one (markdown, code, and text
outputs), then shows the reply as Markdown in the cell output. Replies are saved
in the .ipynb like any other output, so the notebook stays an ordinary notebook.

How the notebook's cells are found (most reliable first):
  1. The saved .ipynb. JupyterLab/Notebook start the kernel with JPY_SESSION_NAME
     set to the notebook's absolute path, and ipykernel exposes it as `__session__`.
     VS Code exposes `__vsc_ipynb_file__`. You can override with `set_notebook(path)`
     or the NBLLM_NOTEBOOK environment variable.
  2. The kernel's own history (`In` / `Out`). Code you ran since the last save is
     added from here, so unsaved *code* still reaches Claude. Unsaved *markdown*
     does not: save (Ctrl+S) before asking if you just wrote a note.
"""
from __future__ import annotations

import hashlib, json, os, re, time
from pathlib import Path

import claudette.core as _cc
from claudette import Chat, contents

__all__ = ["ask", "reset", "usage", "mode", "set_model", "set_notebook", "context", "config", "MODELS"]

# ---------------------------------------------------------------- models & prices
# $ per million tokens: (input, output, cache write, cache read). Anthropic list prices, Nov 2026.
MODELS = {
    "sonnet": "claude-sonnet-5-5",   # default: strong tutor, $2 / $10
    "haiku":  "claude-haiku-5-5",    # cheap: $0.10 / $0.50
    "opus":   "claude-opus-5-5",     # best, $4 / $20; rarely needed for tutoring
}
PRICES = {
    "claude-sonnet-5-5": (2.00, 10.00, 2.50, 0.20),
    "claude-haiku-5-5":  (0.10, 0.50, 0.125, 0.01),
    "claude-opus-5-5":   (4.00, 20.00, 5.00, 0.20),
}
# Teach claudette (0.3.15 predates the 5.5 models) about them, so its own cost tracking works too.
for _m, _p in PRICES.items():
    _cc.model_types.setdefault(_m, _m)
    _cc.pricing.setdefault(_m, _p)


# claudette always sends `temperature`; API version 2026-10-21 (anthropic SDK >= 2.x) rejects it
# on every model. Drop it here so claudette keeps working with the current SDK.
_orig_precall = _cc.Client._precall
def _precall_no_temp(self, *args, **kw):
    msgs, kwargs = _orig_precall(self, *args, **kw)
    kwargs.pop("temperature", None)
    return msgs, kwargs
_cc.Client._precall = _precall_no_temp

# ---------------------------------------------------------------- system prompts
TUTOR = """You are a patient tutor working alongside the user in a Jupyter notebook.
You can see the notebook cells above their question (markdown notes, code, and outputs).

How to help:
- Work in small steps. Give a hint, a pointer, or one guiding question before a full answer.
- Keep replies short: a few sentences, or a few lines of code at most.
- After a hint, stop and let the user try. Don't solve the next three steps for them.
- If they are stuck after trying, or explicitly ask for the answer, give it plainly.
- Refer to their actual cells, variable names and outputs. Point out bugs you can see.
- Use Markdown. Put code in fenced blocks."""

ANSWER = """You are an expert assistant working alongside the user in a Jupyter notebook.
You can see the notebook cells above their question (markdown notes, code, and outputs).
Answer directly and concisely. Give complete code when it helps. Use Markdown, with code in fenced blocks.
Refer to their actual cells, variable names and outputs."""

PROMPTS = {"tutor": TUTOR, "answer": ANSWER}

# ---------------------------------------------------------------- config
config = dict(
    model=MODELS["sonnet"],
    mode="tutor",
    effort="low",           # thinking effort: low | medium | high. low suits chatty tutoring and keeps cost down
    max_tokens=8000,
    max_cell_chars=4000,    # per cell source
    max_output_chars=1500,  # per cell output (head + tail kept)
    max_context_chars=60_000,  # whole context per ask; oldest cells dropped first
    skip_markers=("#| ai: skip", "# noai", "<!-- noai -->"),
)

_state = dict(chat=None, sent=set(), nb_path=None, calls=0)


def _new_chat():
    return Chat(model=config["model"], sp=PROMPTS[config["mode"]], cache=True)


def _chat():
    if _state["chat"] is None: _state["chat"] = _new_chat()
    return _state["chat"]


def reset():
    "Forget the conversation. The next `ask()` re-sends the whole notebook."
    _state.update(chat=None, sent=set(), calls=0)
    print(f"nbllm: new chat ({config['model']}, {config['mode']} mode)")


def mode(name: str = None):
    "Switch between 'tutor' (hints first, the default) and 'answer' (just answer). Keeps the chat history."
    if name is None: return config["mode"]
    if name not in PROMPTS: raise ValueError(f"mode must be one of {list(PROMPTS)}")
    config["mode"] = name
    if _state["chat"] is not None: _state["chat"].sp = PROMPTS[name]
    print(f"nbllm: {name} mode")


def set_model(name: str):
    "Use 'sonnet', 'haiku', 'opus', or a full model id. Starts a new chat."
    config["model"] = MODELS.get(name, name)
    reset()


def set_notebook(path):
    "Point nbllm at a notebook file explicitly (only needed outside JupyterLab/VS Code)."
    _state["nb_path"] = Path(path).resolve()

# ---------------------------------------------------------------- notebook reading
def _ip():
    try:
        from IPython import get_ipython
        return get_ipython()
    except ImportError:
        return None


def _notebook_path():
    if _state["nb_path"]: return _state["nb_path"]
    ip = _ip()
    ns = ip.user_ns if ip else {}
    for cand in (ns.get("__session__"), ns.get("__vsc_ipynb_file__"),
                 os.environ.get("NBLLM_NOTEBOOK"), os.environ.get("JPY_SESSION_NAME")):
        if cand and str(cand).endswith(".ipynb") and Path(cand).exists(): return Path(cand)
    return None


def _src(cell):
    s = cell.get("source", "")
    return "".join(s) if isinstance(s, list) else s


_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")

def _clip(s, n):
    if len(s) <= n: return s
    h = n * 2 // 3
    return f"{s[:h]}\n... [{len(s) - n} chars truncated] ...\n{s[-(n - h):]}"


def _outputs_text(outputs):
    parts = []
    for o in outputs or []:
        t = o.get("output_type")
        if t == "stream":
            parts.append(_src({"source": o.get("text", "")}))
        elif t == "error":
            tb = "\n".join(o.get("traceback", [])) or f"{o.get('ename')}: {o.get('evalue')}"
            parts.append(_ANSI.sub("", tb))
        elif t in ("execute_result", "display_data"):
            d = o.get("data", {})
            if "text/markdown" in d: parts.append(_src({"source": d["text/markdown"]}))
            elif "text/plain" in d: parts.append(_src({"source": d["text/plain"]}))
            if any(k.startswith("image/") for k in d): parts.append("[image output omitted]")
    return _clip("\n".join(p.rstrip() for p in parts if p.strip()), config["max_output_chars"])


def _is_ask_cell(src):
    "Cells that call ask() or %%ask are already in the chat history, so leave them out of the context."
    first = next((l for l in src.strip().splitlines() if l.strip() and not l.lstrip().startswith("#")), "")
    return bool(re.match(r"\s*((nbllm\.)?ask\s*\(|%%?ask\b)", first))


def _skipped(src):
    "A skip marker on any of the first few lines (so it can sit under Quarto options like `#| include: false`)."
    heads = [l.strip().lower() for l in src.lstrip().splitlines()[:3]]
    return any(h.startswith(m.lower()) for h in heads for m in config["skip_markers"])


def _cells_from_file(path, current_src):
    nb = json.loads(Path(path).read_text(encoding="utf-8"))
    cells = nb.get("cells", [])
    # Stop at the cell we are running in (the last saved cell whose source matches).
    cut = len(cells)
    if current_src is not None:
        cur = current_src.strip()
        for i in range(len(cells) - 1, -1, -1):
            if _src(cells[i]).strip() == cur: cut = i; break
    out = []
    for c in cells[:cut]:
        kind = c.get("cell_type")
        if kind not in ("markdown", "code"): continue
        out.append(dict(kind=kind, src=_src(c), out=_outputs_text(c.get("outputs")) if kind == "code" else ""))
    return out


def _cells_from_history(saved_srcs):
    "Code run in this kernel that is not in the saved file (i.e. run since the last save)."
    ip = _ip()
    if ip is None: return []
    In, Out = ip.user_ns.get("In", []), ip.user_ns.get("Out", {})
    out, seen = [], set(saved_srcs)
    for i, src in enumerate(In[1:-1], start=1):  # In[-1] is the cell running ask()
        s = src.strip()
        if not s or s in seen or s.startswith("get_ipython()."): continue  # magics, incl. %%ask
        seen.add(s)
        o = Out.get(i)
        out.append(dict(kind="code", src=src, out=_clip(repr(o), config["max_output_chars"]) if o is not None else "",
                        unsaved=True))
    return out


def _fill_outputs_from_kernel(cells):
    "Cells run since the last save have no outputs in the file; use the kernel's Out values instead."
    ip = _ip()
    if ip is None: return
    In, Out = ip.user_ns.get("In", []), ip.user_ns.get("Out", {})
    last = {src.strip(): i for i, src in enumerate(In[1:-1], start=1)}
    for c in cells:
        if c["kind"] == "code" and not c["out"]:
            i = last.get(c["src"].strip())
            if i is not None and Out.get(i) is not None:
                c["out"] = _clip(repr(Out[i]), config["max_output_chars"])


def _gather():
    ip = _ip()
    current = _state.get("current") or (ip.user_ns["In"][-1] if ip and ip.user_ns.get("In") else None)
    path, note = _notebook_path(), ""
    cells = []
    if path:
        cells = _cells_from_file(path, current)
        age = time.time() - path.stat().st_mtime
        if age > 120: note = f"(notebook last saved {age / 60:.0f} min ago; save with Ctrl+S to include recent markdown)"
    else:
        note = "(couldn't find the .ipynb file; using code from kernel history only. Call set_notebook('file.ipynb') to fix)"
    saved = {c["src"].strip() for c in cells if c["kind"] == "code"}
    _fill_outputs_from_kernel(cells)
    cells += _cells_from_history(saved)
    cells = [c for c in cells if c["src"].strip() and not _skipped(c["src"]) and not _is_ask_cell(c["src"])]
    return cells, path, note


def _fmt(c):
    src = _clip(c["src"].strip(), config["max_cell_chars"])
    if c["kind"] == "markdown": return f"<markdown>\n{src}\n</markdown>"
    tag = "code unsaved=\"true\"" if c.get("unsaved") else "code"
    s = f"<{tag}>\n{src}\n</code>"
    if c["out"]: s += f"\n<output>\n{c['out']}\n</output>"
    return s


def _key(c): return hashlib.sha1((c["kind"] + c["src"] + c["out"]).encode()).hexdigest()


def context(new_only=False):
    "Return the notebook context text that ask() would send (handy for checking what Claude sees)."
    cells, path, note = _gather()
    if new_only: cells = [c for c in cells if _key(c) not in _state["sent"]]
    blocks, total = [], 0
    for c in reversed(cells):  # keep the most recent cells when over budget
        b = _fmt(c)
        if total + len(b) > config["max_context_chars"]:
            blocks.append("[... earlier cells omitted to save tokens ...]"); break
        blocks.append(b); total += len(b)
    return "\n\n".join(reversed(blocks)), cells, path, note

# ---------------------------------------------------------------- ask
def ask(prompt: str, show_context: bool = False):
    """Ask Claude about the notebook so far. Only cells that are new or changed since the
    last ask() are sent; earlier ones are already in the conversation."""
    from IPython.display import Markdown, display
    first = not _state["sent"]
    ctx, cells, path, note = context(new_only=True)
    header = ("Here are the notebook cells so far" if first else "Notebook cells added or changed since my last question")
    msg = f"{header}:\n\n{ctx}\n\n---\n\nMy question: {prompt}" if ctx.strip() else prompt
    if show_context: print(msg)
    if not (os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")):
        raise RuntimeError("nbllm: ANTHROPIC_API_KEY isn't set in this Jupyter session. Set it "
                           "(see tools/nbllm/README.md), then restart Jupyter.")
    r = _chat()(msg, maxtok=config["max_tokens"], output_config={"effort": config["effort"]})
    if getattr(r, "stop_reason", None) == "refusal":
        display(Markdown("*Claude declined to answer this one.*")); return
    text = contents(r)
    _state["sent"].update(_key(c) for c in cells)
    _state["calls"] += 1
    if note: print(note)
    display(Markdown(text or "*(empty reply)*"))


def usage():
    "Print tokens used and estimated cost for this chat (since the last reset)."
    chat = _state["chat"]
    if chat is None: print("nbllm: no calls yet"); return
    u = chat.use
    pin, pout, pcw, pcr = PRICES.get(config["model"], _cc.pricing.get(_cc.model_types.get(config["model"], ""), (0, 0, 0, 0)))
    cw, cr = (u.cache_creation_input_tokens or 0), (u.cache_read_input_tokens or 0)
    cost = (u.input_tokens * pin + u.output_tokens * pout + cw * pcw + cr * pcr) / 1e6
    print(f"nbllm: {_state['calls']} asks on {config['model']}\n"
          f"  input {u.input_tokens:,} | output {u.output_tokens:,} | cache write {cw:,} | cache read {cr:,}\n"
          f"  estimated cost: US${cost:.4f}")


# ---------------------------------------------------------------- %%ask / %ask magics
def _register_magics():
    """`%%ask` makes the whole cell your prompt, so you can write several lines without quotes.
    `%ask question` does the same on one line. (The magic must be the cell's first line.)"""
    ip = _ip()
    if ip is None or not hasattr(ip, "register_magic_function"): return

    def _run(saved_src, prompt):
        _state["current"] = saved_src  # how the cell looks in the .ipynb, so context stops above it
        try: ask(prompt)
        finally: _state.pop("current", None)

    def ask_cell(line, cell):
        if not cell.strip(): print("nbllm: write your question below the %%ask line"); return
        _run(("%%ask " + line).rstrip() + "\n" + cell, cell.strip())

    def ask_line(line):
        if not line.strip(): print("nbllm: usage: %ask your question"); return
        _run("%ask " + line, line.strip())

    ip.register_magic_function(ask_cell, magic_kind="cell", magic_name="ask")
    ip.register_magic_function(ask_line, magic_kind="line", magic_name="ask")


_register_magics()
