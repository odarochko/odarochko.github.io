# odarochko.github.io

Personal site of Daryna Datsenko: robotics, computer vision and drones.
Plain HTML, CSS and a little JavaScript, with no build step; GitHub Pages serves it as is.

## Publish

1. On GitHub, create a public repository named **`odarochko.github.io`** (empty, no README).
2. From this folder:

   ```bash
   git init -b main
   git add .
   git commit -m "Personal site"
   git remote add origin git@github-personal:odarochko/odarochko.github.io.git
   git push -u origin main
   ```

3. Repository **Settings → Pages**: *Deploy from a branch*, branch `main`, folder `/ (root)`.
   The site appears at <https://odarochko.github.io> within a minute or two.

Preview locally with `python3 -m http.server 8000` and open <http://localhost:8000>.

## Layout

```
index.html              the page
assets/css/site.css     styles, light and dark (follows the system setting)
assets/js/site.js       plays clips while they are on screen; draws the localization chart
assets/media/           MP4 clips and their poster frames (what the page plays)
assets/gif/             GIF versions of the clips, for READMEs and slides
assets/img/             photos and screenshots (metadata stripped)
tools/capture/          how the Gazebo and RViz footage was recorded
```

## Editing

- **Contact links**: email, LinkedIn and GitHub are in the *Get in touch* section of `index.html`;
  GitHub and LinkedIn are also in the hero.
- **A new project**: copy one `<article class="project">` block. Clips go in `assets/media/` as
  H.264 MP4 with a poster JPG, and play as muted loops while visible
  (`<video class="autoplay" muted loop playsinline preload="none" poster="...">`).
- **Localization chart numbers**: `data` in `assets/js/site.js`, plus the table under the chart in
  `index.html`. Both come from the results table in the ros2_general README.
