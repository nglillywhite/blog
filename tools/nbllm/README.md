# nbllm

A small "Solve It in plain Jupyter" helper. `ask()` sends Claude the notebook cells above the current one (markdown, code, text outputs) and shows the reply as Markdown in the cell output. Built on Answer.AI's [claudette](https://claudette.answer.ai/). Notebooks stay ordinary `.ipynb` files, so they can become blog posts unchanged.

## Install (once)

```bash
pip install -e tools/nbllm
```

It is already installed (editable) in the conda base env, so `import nbllm` works from any notebook, and edits to `nbllm.py` take effect after a kernel restart.

## Start a new post

```bash
new-post "The 3-Pixel Spore Problem"
new-post "Attention, from scratch" --learning -c fastai --open
```

Creates a dated draft in `posts/` with front matter, the `ask()` setup (hidden from the published post), and sections for your question, notes and draft. `--learning` puts it on the Learning page, `-c` adds categories, `-d` sets the description, `--open` opens it in VS Code.

## Start a session

In VS Code, open the notebook and pick the **base** (mambaforge) kernel. For JupyterLab, run this from the repo root in PowerShell (it loads your saved `ANTHROPIC_API_KEY` even in a terminal opened before you set it):

```powershell
.\tools\nbllm\start-jupyter.ps1 "posts\2026-12-07-The 3-Pixel Spore Problem.ipynb"
```

## Use

```python
from nbllm import ask, usage, reset, mode, set_model, context

ask("Why does my loss go up after epoch 3?")   # hints first (tutor mode)
mode("answer")                                  # just answer; mode("tutor") to go back
set_model("haiku")                              # cheap; "sonnet" (default) or "opus"
usage()                                         # tokens and estimated US$ for this chat
reset()                                         # forget the conversation
print(context()[0])                             # see exactly what Claude would see
```

For longer prompts, make the whole cell the question. `%%ask` must be the cell's first line, and no quotes are needed:

```
%%ask
Here's my plan for the experiment.
What am I missing? One hint, not the answer.
```

`%ask your question` does the same on one line. Both work like `ask()`: Claude sees the cells above, not below.

Leave a cell out of the context by starting it with `#| ai: skip` or `# noai` (code), or `<!-- noai -->` (markdown). Cells that call `ask()` are left out automatically, because the question and reply are already in the chat history.

## How the notebook is read, and its limits

1. **The saved `.ipynb`.** JupyterLab starts each kernel with `JPY_SESSION_NAME` set to the notebook's absolute path (ipykernel exposes it as `__session__`); VS Code sets `__vsc_ipynb_file__`. Elsewhere, call `set_notebook("file.ipynb")` or set `NBLLM_NOTEBOOK`.
2. **Kernel history (`In` / `Out`).** Code run since the last save is added from here, so unsaved code still reaches Claude.

Limits:
- **Unsaved markdown is invisible.** Save (Ctrl+S) after writing a note and before asking. `ask()` prints a reminder if the file is more than 2 minutes old.
- If you rename the notebook, restart the kernel so the path updates.
- Outputs are text only: images are replaced by `[image output omitted]`, long outputs keep their head and tail, and the oldest cells are dropped past about 60k characters (about 15k tokens).
- Only new or changed cells are sent on each `ask()`; earlier ones are already in the conversation. After `reset()`, the next ask re-sends everything.

## Compatibility patches

claudette 0.3.15 predates the Claude 5.5 models and always sends `temperature`, which API version `2026-10-21` (anthropic SDK 2.x) rejects. `nbllm` registers 5.5 pricing with claudette and drops `temperature` from requests. If a newer claudette fixes both, the patches are harmless.

## Cost

Defaults: Claude Sonnet 5.5 ($2 in / $10 out per million tokens), low thinking effort, prompt caching on. A typical ask with a medium notebook is roughly 3–10k input tokens and 300–800 output tokens: about 1–2 US cents, less once the cache warms. Haiku 5.5 is about 20× cheaper. Set a monthly spend limit at console.anthropic.com.
