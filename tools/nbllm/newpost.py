"""new-post: start a blog post notebook, set up for a Solve It-style study session.

    new-post "The 3-Pixel Spore Problem"
    new-post "Attention, from scratch" --learning --category fastai
    new-post "Coogee mornings" --category writing --open

Creates posts/YYYY-MM-DD-<Title>.ipynb with front matter (draft: true), the ask() setup,
and sections to think and draft in. The study cells are hidden from the published post.
"""
from __future__ import annotations

import argparse, datetime as dt, json, re, shutil, subprocess, sys
from pathlib import Path

POSTS = Path(__file__).resolve().parents[2] / "posts"


def slugify(title: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return s or "post"


def safe_filename(title: str) -> str:
    "Keep the title readable in the file name, minus characters that break URLs or Windows paths."
    name = re.sub(r'[<>:"/\\|?*&#%]+', "", title)
    return re.sub(r"\s+", " ", name).strip() or "Post"


def md(src): return {"cell_type": "markdown", "metadata": {}, "source": src}
def code(src): return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": src}


def build(title, date, categories, description):
    cats = "".join(f"- {c}\n" for c in categories) if categories else "[]\n"
    front = (
        "---\n"
        f'title: "{title}"\n'
        f'description: "{description}"\n'
        "author: Nicholas Lillywhite\n"
        f"date: '{date}'\n"
        f"categories: {'' if categories else '[]'}\n" + ("" if not categories else cats) +
        "toc: true\n"
        "draft: true\n"
        '# image: "images/your-image.jpg"   # preview picture, relative to posts/\n'
        f"output-file: {slugify(title)}.html\n"
        "---"
    ).replace("categories: \n", "categories:\n")
    guide = (
        "<!-- noai -->\n"
        "**Study mode** (delete this cell before publishing). Small steps, you write the code, Claude is a tutor.\n\n"
        "- `%%ask` on a cell's first line makes the whole cell your question; `ask(\"...\")` works too. "
        "Claude sees the cells above, not below.\n"
        "- Save (Ctrl+S) before asking if you've just written markdown.\n"
        "- `mode(\"answer\")` / `mode(\"tutor\")`, `set_model(\"haiku\")` to save money, `usage()` for cost, "
        "`# noai` keeps a cell from Claude.\n"
        "- Cells marked `#| include: false` stay out of the post. `%%ask` cells can't be hidden that way: "
        "delete them before publishing.\n"
        "- To publish: add an image, fill in the description, delete the study cells, set `draft: false`, commit and push."
    )
    return {
        "cells": [
            {"cell_type": "raw", "metadata": {}, "source": front},
            md(guide),
            code("#| include: false\n# noai\nfrom nbllm import ask, usage, reset, mode, set_model, context, config\n"
                 "print(\"Model:\", config[\"model\"], \"| mode:\", config[\"mode\"])"),
            md("## What I want to figure out\n\n*The question this post answers, and what I expect the answer to be "
               "before I start.*"),
            md("## Notes\n"),
            code(""),
            code("#| include: false\nask(\"Here's what I want to figure out. Before we start, ask me a couple of "
                 "questions to sharpen the scope.\")"),
            md("## Draft\n\n*The post itself, as it takes shape.*"),
            code("#| include: false\n# noai\nusage()"),
        ],
        "metadata": {"kernelspec": {"display_name": "Python 3 (ipykernel)", "language": "python", "name": "python3"},
                     "language_info": {"name": "python"}},
        "nbformat": 4, "nbformat_minor": 5,
    }


def main(argv=None):
    p = argparse.ArgumentParser(prog="new-post", description="Start a draft blog post notebook in posts/.")
    p.add_argument("title", help='post title, e.g. "The 3-Pixel Spore Problem"')
    p.add_argument("--learning", action="store_true", help="put it on the Learning page (adds the Learning category)")
    p.add_argument("--category", "-c", action="append", default=[], help="add a category (repeatable)")
    p.add_argument("--description", "-d", default="One line that makes someone want to read it")
    p.add_argument("--date", default=dt.date.today().isoformat(), help="YYYY-MM-DD (default: today)")
    p.add_argument("--dir", type=Path, default=POSTS, help=argparse.SUPPRESS)
    p.add_argument("--open", action="store_true", help="open it in VS Code")
    a = p.parse_args(argv)

    cats = (["Learning"] if a.learning else []) + a.category
    path = a.dir / f"{a.date}-{safe_filename(a.title)}.ipynb"
    if path.exists(): sys.exit(f"new-post: {path} already exists")
    a.dir.mkdir(parents=True, exist_ok=True)
    nb = build(a.title.replace('"', "'"), a.date, cats, a.description.replace('"', "'"))
    path.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Created {path}")
    print(f"It will publish at /posts/{slugify(a.title)}.html once you set draft: false.")
    if a.open:
        code_cmd = shutil.which("code")
        if code_cmd: subprocess.Popen([code_cmd, str(path)])
        else: print("new-post: VS Code's `code` command isn't on PATH; open the file yourself.")


if __name__ == "__main__":
    main()
