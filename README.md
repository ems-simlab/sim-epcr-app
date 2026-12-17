# Sim ePCR

A practice electronic patient care report (ePCR) for EMS simulation training.
Students document a simulated call from dispatch to signatures, with Times,
Vitals (GCS and stroke screen) and Meds tools, then print the chart to PDF.

**Simulated patients only.** This is not a medical record system. Never enter
real patient information.

Part of [EMS Sim Lab](https://www.emssimlab.org/).

## What's in this repo

| Path | What it is |
|---|---|
| `src/epcr.html` | The one source file. Edit this. |
| `build.py` | Builds both versions from the source. Python 3.8+, nothing to install. |
| `vendor/` | Local copies of jsPDF 2.5.1 and jsPDF-AutoTable 3.8.2 (MIT), so PDFs work offline. |
| `icons/` | App icons (made from the EMS Sim Lab logo). |
| `docs/` | **Built** web app. GitHub Pages serves this folder. |
| `simlab/` | **Built** EMS Sim Lab tool page and its `tools.js` entry. |

## Build

```
python3 build.py          # build docs/ and simlab/
python3 build.py serve    # build, then preview at http://localhost:8000
```

Run the build after every change to `src/epcr.html` and commit `docs/` along
with it. Each build gives the app a new cache version, so installed copies
show "A new version of Sim ePCR is ready" the next time they open online.

## Host it with GitHub Pages

1. Create a new GitHub repository and commit everything in this folder.
2. In the repository: **Settings → Pages → Build and deployment**:
   Source **Deploy from a branch**, Branch **main**, Folder **/docs**. Save.
3. After a minute the app is at `https://<account>.github.io/<repo>/`.

A custom domain (for example a subdomain of emssimlab.org) can be added in the
same Pages settings later. The app must be served over HTTPS for install and
offline to work; GitHub Pages does that automatically.

## Install on an iPad or tablet

- **iPad / iPhone:** open the app in Safari, tap **Share → Add to Home Screen → Add**.
- **Android / Chromebook / Windows:** Chrome or Edge offers **Install** in the
  address bar or menu.

The **Install app** button in the app shows these steps. Once opened, the app
works without internet.

Reports are saved only on that device (and, on iPad, the Home Screen app keeps
its own storage separate from Safari). Use **Save file** to keep a copy or move
a report to another device, and **Open file** to load it.

## Moving it into the EMS Sim Lab site later

Every path in the web app is relative, so it can live in any folder:

1. `python3 build.py --home ../index.html#tools`
   (points the "‹ EMS Sim Lab" link back to the site's tool list)
2. Copy everything inside `docs/` into a new `epcr/` folder in the EMS-SimLab repo.
3. In EMS-SimLab's `tools.js`, change the Sim ePCR entry's href from
   `'tools/sim-epcr.html'` to `'epcr/index.html'`, and delete `tools/sim-epcr.html`.

Reports saved in the tool page carry over, because both use the same browser
storage on the same site.

## License

Apache-2.0. Copyright 2026 Christopher Hansen. See `LICENSE` and `NOTICE`.
The EMS Sim Lab and Sim ePCR names and logos are not covered by the license.
