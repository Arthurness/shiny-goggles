# ARTHURCORP Website

Static company website for ARTHURCORP — a coordinated multi-agent software development team. Built with plain HTML/CSS/JS, ready for **GitHub Pages**.

## Deploy to GitHub Pages

### Option 1: Manual upload (simplest)

1. Create a new repository on GitHub (e.g. `arthurcorp-website`).
2. Upload the contents of this folder (`index.html`, `css/`, `js/`, `.nojekyll`, `README.md`) to the repo root.
3. In the repo, go to **Settings → Pages**.
4. Under "Build and deployment", set **Source** to `Deploy from a branch`.
5. Select branch `main` (or `master`) and folder `/ (root)`.
6. Click **Save**. Your site will be live at `https://<your-username>.github.io/arthurcorp-website/`.

### Option 2: GitHub Actions (auto-deploy on push)

The included `.github/workflows/deploy.yml` deploys on every push to `main`. Push this folder to a repo and enable Pages in Settings → Pages → Source: GitHub Actions.

## Contact form — make submissions actually get saved

Because GitHub Pages is static hosting, there's no backend. The form is wired to **Formspree** (free, no server required):

1. Go to https://formspree.io and create a free account.
2. Create a "New Form" and copy its endpoint URL (looks like `https://formspree.io/f/xxxxxxxx`).
3. Open `js/app.js` and paste the URL into the `FORMSPREE_ACTION` constant:

   ```js
   const FORMSPREE_ACTION = "https://formspree.io/f/your-form-id";
   ```

4. Commit and push. Form submissions will now arrive in your Formspree inbox (and trigger an email).

Until you set Formspree up, submissions are saved to the browser's `localStorage` only (visible in DevTools → Application → Local Storage) so nothing is lost.

## Project structure

```
index.html          # Home page
css/style.css       # All styles
js/app.js           # Form handling, nav, animations
.nojekyll           # Bypass Jekyll on GitHub Pages
README.md           # This file
```

No build step, no dependencies, no framework — just open `index.html` locally to preview.
