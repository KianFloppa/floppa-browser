"""The limiter as the two files that fit into the place of "Gemini in Chrome" in resources.pak: a manifest and one script.
The script also hands out the page (Chromium asks an extension's worker for the extension's own files)."""
import base64
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
# the public half of a key that only gives the add-on its fixed id; nothing is signed with it
KEY = "MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAqBrxSw96tP6h1Ba3lE0hoGQLOJDf5PvKFs5VItPgOKZ6JoV4ssAUXykGJ3v+XkfbEOy5bS/SO9dYV0Wl9O1tQSYgCJLnXv7T0QMGeaNbKmmaanrSg//obXg5JHZOuvw8sHCIGNp+Fb3wEnup9kkKfGhBjYh/0bI53wf10DnfbK/0YSTWi4GCF79zK3pjN0hV4TOHHf5iSg2gipHOQN84DLQJwwx/w+NuE2l78yiC8VC4+jinIrVwwEbYgYO5I4rlTKuclUjPfMhDJ+mmIAulF3NifcrGgsQH/rw4Sy0B68bq2tILNCyBfUkuK/KLwp9OR7oT2ZVcSqgC/W1AjyivGwIDAQAB"
ID = "njbnnmbfeadaaocbkfepnlddknfjiloa"


def manifest():
    return json.dumps({
        "name": "Floppa Limits",
        "version": (ROOT / "floppa/VERSION").read_text().strip(),
        "manifest_version": 3,
        "description": "Memory limits for Floppa Browser",
        "key": KEY,
        "background": {"service_worker": "background.js", "type": "module"},
        "permissions": ["alarms", "contextMenus", "nativeMessaging", "processes", "storage", "system.memory", "tabs"],
        "web_accessible_resources": [{"resources": ["page.html"], "matches": ["<all_urls>"]}],
    }, indent=1).encode()


def script():
    text = {name: (HERE / name).read_text(encoding="utf-8") for name in ("core.js", "worker.js", "page.html", "page.js")}
    icon = "data:image/png;base64," + base64.b64encode((ROOT / "floppa/branding/product_logo_32.png").read_bytes()).decode()
    page = text["page.html"].replace("<title>", f'<link rel="icon" href="{icon}"><title>', 1)
    first, worker = text["worker.js"].split("from './core.js'\n", 1)
    files = {"/page.html": ["text/html; charset=utf-8", page], "/page.js": ["text/javascript", text["page.js"]], "/core.js": ["text/javascript", text["core.js"]]}
    return (text["core.js"] + worker + "\nconst FILES = " + json.dumps(files) + """
self.addEventListener('fetch', e => {
  const file = FILES[new URL(e.request.url).pathname]
  if (file) e.respondWith(new Response(file[1], { headers: { 'Content-Type': file[0] } }))
})
""").encode()
