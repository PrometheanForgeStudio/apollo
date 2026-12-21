# Apollo website

Static site (plain HTML and CSS, no build step, no dependencies). Open `index.html`, or serve the folder:

```bash
cd site && python3 -m http.server 8421
```

Styled like the shared Promethean Works sites (Libre Baskerville headings, Greek meander dividers), in Apollo's blue.

| File | Purpose |
| --- | --- |
| `index.html` | Landing page: what it does, how it works, get started, stack, FAQ, support |
| `style.css` | Shared styles |
| `copy.js` | Adds copy buttons to install commands (`.cmd`) |
| `star.js` | Fills GitHub star counts |
| `assets/` | Font |

Preview it with `python3 -m http.server 8421` in this folder, then open <http://localhost:8421>.

The site is published to GitHub Pages by `.github/workflows/pages.yml` when `site/**` changes on `main`.
