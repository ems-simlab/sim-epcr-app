#!/usr/bin/env python3
"""
Sim ePCR build script
=====================

One source file (src/epcr.html) becomes two finished versions:

  docs/                       The installable web app (PWA). This is the folder
                              GitHub Pages serves. Works offline after the first
                              visit and can be added to an iPad/tablet Home Screen.

  simlab/tools/sim-epcr.html  The EMS Sim Lab tool page, ready to copy into the
                              EMS-SimLab repo's tools/ folder.
  simlab/tools-js-entry.txt   The one entry to paste into EMS-SimLab's tools.js.

Usage (Python 3.8 or newer, nothing to install):

  python3 build.py                 build both versions
  python3 build.py serve           build, then preview the web app at
                                   http://localhost:8000 (Ctrl+C to stop)
  python3 build.py --home URL      where the "EMS Sim Lab" link in the web app
                                   points (default: https://www.emssimlab.org/)

Moving the web app into the EMS Sim Lab site later:
  python3 build.py --home ../index.html#tools
  then copy everything inside docs/ to a new epcr/ folder in the EMS-SimLab
  repo and change the tools.js href to 'epcr/index.html'. Every path in the
  web app is relative, so it works from any folder.

Every edit is a find-and-replace on src/epcr.html. If you change the source and
one of the anchors below can no longer be found, the build stops and tells you
which one, instead of quietly producing a broken page.
"""

import argparse
import hashlib
import http.server
import json
import shutil
import socketserver
import sys
from functools import partial
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src" / "epcr.html"
DOCS = ROOT / "docs"
SIMLAB = ROOT / "simlab"

APP_NAME = "Sim ePCR"
APP_DESC = ("A mock electronic patient care report for EMS simulation training. "
            "For simulated patients only.")
THEME = "#1d2125"       # sidebar color: title bar / status bar
BACKGROUND = "#121416"  # page background in dark mode: splash screen

CDN_JSPDF = "https://cdnjs.cloudflare.com/ajax/libs/jspdf/2.5.1/jspdf.umd.min.js"
CDN_AUTOTABLE = "https://cdnjs.cloudflare.com/ajax/libs/jspdf-autotable/3.8.2/jspdf.plugin.autotable.min.js"

TOOLS_ENTRY = """  { title: 'Sim ePCR', icon: '📝', category: 'sim', status: 'live', href: 'tools/sim-epcr.html',
    desc: 'A practice electronic patient care report: dispatch to signatures, with vitals, stroke screen and medication tools, then print the finished chart to PDF.' },
"""


# ---------------------------------------------------------------------------
# helpers

def swap(html, old, new, label):
    """Replace exactly one occurrence of `old`, or stop the build."""
    n = html.count(old)
    if n != 1:
        sys.exit(f"build.py: anchor '{label}' found {n} times in src/epcr.html (expected 1). "
                 "The source changed; update the anchor in build.py.")
    return html.replace(old, new)


def drop_line_containing(html, needle):
    lines = html.split("\n")
    kept = [ln for ln in lines if needle not in ln]
    return "\n".join(kept)


# Changes shared by both versions ------------------------------------------

BRAND_CSS = """
.brand .home{display:inline-block;margin-bottom:6px;font-size:13px;font-weight:600;color:#aab2ba;text-decoration:none}
.brand .home:hover{color:#fff;text-decoration:underline}
@media(max-width:820px){.brand .home{margin:0;order:9}}
"""


def common(html, home_href):
    # Dark theme on screen (the PDF is always plain white).
    html = swap(html, '<html lang="en">', '<html lang="en" data-theme="dark">', "html tag")
    # Claude-only metadata isn't needed outside Claude.
    html = drop_line_containing(html, 'name="claude:search"')
    # A small link back to EMS Sim Lab in the sidebar.
    html = swap(html, '<div class="brand"><b>Sim ePCR</b>',
                f'<div class="brand"><a class="home" href="{home_href}">&lsaquo; EMS Sim Lab</a><b>Sim ePCR</b>',
                "sidebar brand")
    html = swap(html, "</style>\n</head>", BRAND_CSS + "</style>\n</head>", "end of head style")
    return html


# EMS Sim Lab tool page -----------------------------------------------------

def build_simlab(src):
    html = common(src, "../index.html#tools")
    html = swap(html, "<title>Simulation ePCR</title>",
                '<title>Sim ePCR — EMS Sim Lab</title>\n'
                '<link rel="icon" href="../assets/favicon.svg" type="image/svg+xml">',
                "title")
    out = SIMLAB / "tools" / "sim-epcr.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    (SIMLAB / "tools-js-entry.txt").write_text(
        "Paste this entry into tools.js inside TOOLS = [ ... ], with the other\n"
        "'sim' tools (for example right after Scenario Timer):\n\n" + TOOLS_ENTRY,
        encoding="utf-8")
    return out


# Web app (PWA) -------------------------------------------------------------

PWA_HEAD = f"""<title>{APP_NAME}</title>
<meta name="description" content="{APP_DESC}">
<link rel="manifest" href="manifest.webmanifest">
<meta name="theme-color" content="{THEME}">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="{APP_NAME}">
<meta name="apple-mobile-web-app-status-bar-style" content="black">
<link rel="icon" href="icons/favicon-32.png" type="image/png" sizes="32x32">
<link rel="apple-touch-icon" href="icons/apple-touch-icon.png">"""

PWA_INSTALL_BTN = '<button class="btn sm" id="bInstall" title="Add Sim ePCR to this device">Install app</button>\n   '

PWA_CSS = """
.upd{position:fixed;left:50%;top:14px;transform:translateX(-50%);z-index:45;display:flex;align-items:center;gap:12px;background:var(--side);color:#fff;border:1px solid #3a4148;border-radius:8px;padding:8px 8px 8px 16px;box-shadow:0 8px 24px rgba(0,0,0,.35);font-size:15px;max-width:94vw}
.upd[hidden]{display:none}
#instTxt ol{margin:.4em 0 0;padding-left:1.3em}#instTxt li{margin:.3em 0}
"""

PWA_BODY = """
<div class="dlg" id="instDlg" role="dialog" aria-modal="true" aria-labelledby="instH"><div>
 <h2 id="instH">Install Sim ePCR</h2><div id="instTxt"></div>
 <div class="r"><button class="btn pri" id="instOk">Got it</button></div>
</div></div>
<div class="upd" id="updBar" role="status" hidden>A new version of Sim ePCR is ready. <button class="btn sm pri" id="updGo">Update now</button></div>
<script>
/* Web-app extras added by build.py: install help, offline support, updates */
(function(){
 var standalone=matchMedia('(display-mode: standalone)').matches||navigator.standalone===true;
 var btn=document.getElementById('bInstall'),dlg=document.getElementById('instDlg'),txt=document.getElementById('instTxt'),deferred=null;
 if(standalone)btn.hidden=true;
 addEventListener('beforeinstallprompt',function(e){e.preventDefault();deferred=e});
 addEventListener('appinstalled',function(){btn.hidden=true});
 var ios=/iPad|iPhone|iPod/.test(navigator.userAgent)||(navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1);
 btn.onclick=function(){
  if(deferred){deferred.prompt();deferred.userChoice.then(function(){deferred=null});return}
  txt.innerHTML=ios
   ?'<p>On an iPad or iPhone:</p><ol><li>Open this page in <b>Safari</b>.</li><li>Tap the <b>Share</b> button (the square with an arrow pointing up).</li><li>Choose <b>Add to Home Screen</b>, then tap <b>Add</b>.</li></ol><p>Open Sim ePCR from the Home Screen icon. After the first visit it works without internet.</p>'
   :'<p>In Chrome or Edge, use the install icon at the right end of the address bar, or open the browser menu and choose <b>Install Sim ePCR</b> (on Android: <b>Add to Home screen</b>).</p><p>After the first visit it works without internet.</p>';
  txt.innerHTML+='<p style="color:var(--mute);font-size:14px">Reports are kept only on this device. Use <b>Save file</b> to keep a copy.</p>';
  dlg.classList.add('on');document.getElementById('instOk').focus();
 };
 document.getElementById('instOk').onclick=function(){dlg.classList.remove('on');btn.focus()};
 addEventListener('keydown',function(e){if(e.key==='Escape'&&dlg.classList.contains('on'))dlg.classList.remove('on')});

 if(!('serviceWorker' in navigator)||!/^https?:$/.test(location.protocol))return;
 var bar=document.getElementById('updBar'),waiting=null,reloading=false;
 function offer(w){waiting=w;bar.hidden=false}
 document.getElementById('updGo').onclick=function(){if(waiting)waiting.postMessage('skipWaiting')};
 navigator.serviceWorker.addEventListener('controllerchange',function(){if(reloading)return;reloading=true;location.reload()});
 navigator.serviceWorker.register('sw.js').then(function(reg){
  if(reg.waiting&&navigator.serviceWorker.controller)offer(reg.waiting);
  reg.addEventListener('updatefound',function(){
   var w=reg.installing;
   w.addEventListener('statechange',function(){if(w.state==='installed'&&navigator.serviceWorker.controller)offer(w)});
  });
 }).catch(function(){});
})();
</script>
"""

SW_TEMPLATE = """/* Sim ePCR service worker, generated by build.py. Do not edit by hand. */
const VERSION = '__VERSION__';
const CACHE = 'sim-epcr-' + VERSION;
const FONTS = 'sim-epcr-fonts';
const FILES = __FILES__;

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(FILES)));
});

self.addEventListener('activate', e => {
  e.waitUntil((async () => {
    for (const k of await caches.keys())
      if (k.startsWith('sim-epcr-') && k !== CACHE && k !== FONTS) await caches.delete(k);
    await self.clients.claim();
  })());
});

self.addEventListener('message', e => { if (e.data === 'skipWaiting') self.skipWaiting(); });

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);

  // Google Fonts: use the saved copy, refresh it in the background.
  if (url.hostname === 'fonts.googleapis.com' || url.hostname === 'fonts.gstatic.com') {
    e.respondWith(caches.open(FONTS).then(async c => {
      const hit = await c.match(req);
      const net = fetch(req).then(r => { if (r.ok || r.type === 'opaque') c.put(req, r.clone()); return r; }).catch(() => hit);
      return hit || net;
    }));
    return;
  }
  if (url.origin !== location.origin) return;

  // App files: from the cache first, so the app opens instantly and offline.
  e.respondWith((async () => {
    const c = await caches.open(CACHE);
    const hit = await c.match(req, { ignoreSearch: true }) ||
                (req.mode === 'navigate' ? await c.match('./') : undefined);
    return hit || fetch(req);
  })());
});
"""


def build_pwa(src, home):
    html = common(src, home)
    html = swap(html, "<title>Simulation ePCR</title>", PWA_HEAD, "title")
    html = swap(html, CDN_JSPDF, "vendor/jspdf.umd.min.js", "jsPDF script")
    html = swap(html, CDN_AUTOTABLE, "vendor/jspdf.plugin.autotable.min.js", "AutoTable script")
    html = swap(html, '<button class="btn sm" id="bSaveJ"', PWA_INSTALL_BTN + '<button class="btn sm" id="bSaveJ"',
                "Save file button")
    html = swap(html, BRAND_CSS + "</style>\n</head>", BRAND_CSS + PWA_CSS + "</style>\n</head>", "web-app style")
    html = swap(html, "</body>\n</html>", PWA_BODY + "</body>\n</html>", "end of body")

    if DOCS.exists():
        shutil.rmtree(DOCS)
    (DOCS / "icons").mkdir(parents=True)
    (DOCS / "vendor").mkdir()
    (DOCS / "index.html").write_text(html, encoding="utf-8")
    for f in sorted((ROOT / "icons").glob("*.png")):
        shutil.copy2(f, DOCS / "icons" / f.name)
    for f in sorted((ROOT / "vendor").iterdir()):
        shutil.copy2(f, DOCS / "vendor" / f.name)
    # Keeps GitHub Pages from running Jekyll over the folder.
    (DOCS / ".nojekyll").write_text("", encoding="utf-8")

    manifest = {
        "name": APP_NAME,
        "short_name": APP_NAME,
        "description": APP_DESC,
        "id": "./",
        "start_url": "./",
        "scope": "./",
        "display": "standalone",
        "orientation": "any",
        "background_color": BACKGROUND,
        "theme_color": THEME,
        "icons": [
            {"src": "icons/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": "icons/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
            {"src": "icons/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
    }
    (DOCS / "manifest.webmanifest").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
                                               encoding="utf-8")

    # Everything the app needs offline. The cache name is a fingerprint of
    # these files, so any change makes installed copies offer an update.
    files = ["./"] + sorted(
        p.relative_to(DOCS).as_posix() for p in DOCS.rglob("*")
        if p.is_file() and p.name != ".nojekyll" and not p.name.startswith("LICENSE"))
    digest = hashlib.sha256()
    for rel in files[1:]:
        digest.update(rel.encode())
        digest.update((DOCS / rel).read_bytes())
    version = digest.hexdigest()[:10]
    sw = SW_TEMPLATE.replace("__VERSION__", version).replace("__FILES__", json.dumps(files, indent=2))
    (DOCS / "sw.js").write_text(sw, encoding="utf-8")
    return version


# ---------------------------------------------------------------------------

def serve(port):
    handler = partial(http.server.SimpleHTTPRequestHandler, directory=str(DOCS))
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("127.0.0.1", port), handler) as httpd:
        print(f"Previewing the web app at http://localhost:{port}  (Ctrl+C to stop)")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


def main():
    ap = argparse.ArgumentParser(description="Build Sim ePCR (web app + EMS Sim Lab tool page).")
    ap.add_argument("command", nargs="?", choices=["build", "serve"], default="build")
    ap.add_argument("--home", default="https://www.emssimlab.org/",
                    help="where the web app's 'EMS Sim Lab' link points")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()

    src = SRC.read_text(encoding="utf-8")
    version = build_pwa(src, args.home)
    page = build_simlab(src)
    print(f"Web app      -> {DOCS.relative_to(ROOT)}/  (cache version {version})")
    print(f"SimLab tool  -> {page.relative_to(ROOT)}")
    print(f"tools.js     -> {(SIMLAB / 'tools-js-entry.txt').relative_to(ROOT)}")
    if args.command == "serve":
        serve(args.port)


if __name__ == "__main__":
    main()
