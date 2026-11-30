# Paddle Out the Back

Source for my blog. Every post is a Jupyter notebook in `posts/`, rendered with [Quarto](https://quarto.org) from its saved outputs, so plots and Altair charts stay interactive.

## Writing a post

1. Copy `posts/_template.ipynb` to `posts/YYYY-MM-DD-Your Title.ipynb`. Its first cell is a raw cell with the front matter (title, date, description, categories, image). `draft: true` keeps it off the site until you remove it. Files starting with `_` are never published. Add the `Learning` category to put a post on the Learning page (course notes and the like) instead of the home page, plus a category naming the course or topic, e.g. `[Learning, fastai]`.
2. Write and run it in Jupyter as normal: markdown, LaTeX (`$...$` and `$$...$$`), code and interactive charts all work. Run all cells and save, because Quarto publishes the saved outputs and doesn't rerun your code.
3. Preview locally with `quarto preview`, which re-renders each time you save the notebook.
4. Push to `main`. The GitHub Actions workflow in `.github/workflows/publish.yml` renders the site and deploys it to GitHub Pages.

## Hosting

- Site: https://nlillywhite.com, on GitHub Pages, deployed by GitHub Actions (repo Settings → Pages → Source: GitHub Actions; custom domain `nlillywhite.com`). No `CNAME` file is needed when deploying from Actions.
- Domain and DNS: Cloudflare. The GitHub Pages records (apex A/AAAA, `www` CNAME) must stay "DNS only" (grey cloud), or GitHub can't issue the HTTPS certificate.
- Email: Purelymail on the same domain.

Thanks to fast.ai and Quarto, who built the wiring that makes notebook blogging this easy.
