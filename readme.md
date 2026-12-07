# Paddle Out the Back

Source for my blog. Every post is a Jupyter notebook in `posts/`, rendered with [Quarto](https://quarto.org) from its saved outputs, so plots and Altair charts stay interactive.

## Writing a post

1. Start a draft with the `new-post` command (installed with `pip install -e tools/nbllm`):

   ```bash
   new-post "The 3-Pixel Spore Problem"
   new-post "Attention, from scratch" --learning -c fastai --open
   ```

   That creates `posts/YYYY-MM-DD-<Title>.ipynb` (today's date) with front matter, `draft: true`, a clean URL, and a study-session setup for asking Claude with `ask()` / `%%ask` (see `tools/nbllm/README.md`). Options: `--learning` puts it on the Learning page, `-c <category>` adds a category (repeatable), `-d "..."` sets the description, `--open` opens it in VS Code.

   Prefer copying a file? `posts/_template.ipynb` works too. Either way, the first cell is a raw cell with the front matter (title, date, description, categories, image), `draft: true` keeps the post off the site, and files starting with `_` are never published.
2. Write and run it in Jupyter as normal: markdown, LaTeX (`$...$` and `$$...$$`), code and interactive charts all work. Run all cells and save, because Quarto publishes the saved outputs and doesn't rerun your code.
3. Preview locally with `quarto preview`, which re-renders each time you save the notebook.
4. To publish: add an image and description, delete the study cells (the study-mode note and any `%%ask` cells), and set `draft: false`.
5. Push to `main`. The GitHub Actions workflow in `.github/workflows/publish.yml` renders the site and deploys it to GitHub Pages.

## Hosting

- Site: https://nlillywhite.com, on GitHub Pages, deployed by GitHub Actions (repo Settings → Pages → Source: GitHub Actions; custom domain `nlillywhite.com`). No `CNAME` file is needed when deploying from Actions.
- Domain and DNS: Cloudflare. The GitHub Pages records (apex A/AAAA, `www` CNAME) must stay "DNS only" (grey cloud), or GitHub can't issue the HTTPS certificate.
- Email: Purelymail on the same domain.

Thanks to fast.ai and Quarto, who built the wiring that makes notebook blogging this easy.
