""" SPA management.

    Config:
        - VITESPA_DEV_MODE : bool - Enable development mode.
        - VITESPA_SPA_ROOT : str - Path to the Vite SPA implementation root directory.
        - VITESPA_MANIFEST_PATH : str - Path to the Vite manifest file.
        - VITESPA_VITE_URL : str - URL to the Vite server.

"""

import os
import json
from django.conf import settings
from django.utils.html import format_html, format_html_join
from django.utils.safestring import SafeText

def ensure_slash(path: str) -> str:
    return path if path.endswith('/') else f"{path}/"

DEV_MODE = getattr(settings, 'VITESPA_DEV_MODE', False)
SPA_ROOT = getattr(settings, 'VITESPA_SPA_ROOT', os.path.join(getattr(settings, 'BASE_DIR', os.getcwd()), 'frontend'))
MANIFEST_PATH = getattr(settings, 'VITESPA_MANIFEST_PATH', 'manifest.json')
VITE_URL = ensure_slash(getattr(settings, 'VITESPA_VITE_URL', 'http://localhost:5173/'))
VITE_OUTPUT_DIR = 'dist/'
# In dev mode the Vite server serves source files directly from VITE_URL — no /dist/ prefix.
# In production assets are fingerprinted and live under STATIC_URL.
VITE_BASE_URL = VITE_URL if DEV_MODE else settings.STATIC_URL


class ViteSpa:

    def __init__(self):
        self._assets = DjangoViteAssets()
        self._assets.load_manifest()

    @classmethod
    def instance(cls) -> "ViteSpa":
        if not hasattr(cls, "_instance"):
            cls._instance = ViteSpa()
        return cls._instance

    @property
    def assets(self) -> "DjangoViteAssets":
        return self._assets


class DjangoViteAssets:
    def __init__(self):
        pass

    def load_manifest(self) -> None:
        """ Load the Vite manifest file.

            For more details see:
                https://vite.dev/guide/backend-integration.html#backend-integration

            The manifest keys are the source-file paths (e.g. "src/main.tsx").  We
            look up entries by that key so the template tag uses the real source path:
                {% vite_asset 'src/main.tsx' %}

            Example of a manifest file:

            {
                "_vendor-d3-DQWiSxWb.js": {
                    "file": "chunks/vendor-d3-DQWiSxWb.js",
                    "name": "vendor-d3",
                    "imports": [
                    "_vendor-giezesWi.js"
                    ]
                },
                "_vendor-giezesWi.js": {
                    "file": "chunks/vendor-giezesWi.js",
                    "name": "vendor"
                },
                "_vendor-mui-DAbjCfwv.js": {
                    "file": "chunks/vendor-mui-DAbjCfwv.js",
                    "name": "vendor-mui",
                    "imports": [
                    "_vendor-giezesWi.js",
                    "_vendor-d3-DQWiSxWb.js"
                    ]
                },
                "src/main.tsx": {
                    "file": "entry-main-Bgu-CbJr.js",
                    "name": "main",
                    "src": "src/main.tsx",
                    "isEntry": true,
                    "imports": [
                    "_vendor-giezesWi.js",
                    "_vendor-mui-DAbjCfwv.js",
                    "_vendor-d3-DQWiSxWb.js"
                    ],
                    "css": [
                    "assets/main-D3G0NFRJ.css"
                    ]
                }
            }
        """
        # In production we use the manifest file to get the assets and their dependencies.
        if not DEV_MODE:
            try:
                with open(MANIFEST_PATH, 'r') as file:
                    self._manifest = json.load(file)
            except FileNotFoundError:
                raise FileNotFoundError(f"Manifest file not found at {MANIFEST_PATH}. Need to run 'npm run build'.")

    def _get_asset(self, src_path: str) -> dict | None:
        """ Look up a manifest entry by its source-file path (the manifest key).
            e.g. 'src/main.tsx' → the entry dict with 'file', 'css', 'imports' etc.
        """
        return self._manifest.get(src_path)

    def get_imports(self, src_path: str) -> SafeText:
        """ Return the HTML <script>/<link> tags needed to load a Vite entry.

            In dev mode `src_path` is loaded directly from the Vite dev server
            (e.g. 'src/main.tsx' → http://localhost:5173/src/main.tsx).
            In production the manifest is consulted to find the fingerprinted file.
        """
        if DEV_MODE:
            return format_html('<script type="module" src="{}{}" crossorigin="anonymous"></script>', VITE_BASE_URL, src_path)
        else:
            asset = self._get_asset(src_path)

            if asset is None:
                raise RuntimeError(f"Asset '{src_path}' not found in manifest")

            html = HtmlAssetImport(self._manifest)
            html.add_chunk(asset)
            return html.get_safe_text()


class HtmlAssetImport:
    """ Helper class to generate HTML imports for Vite assets.
        See pseudo code: https://vite.dev/guide/backend-integration.html

        The manifest is a dictionary of chunks: ( chunk_id : chunk_details ), e.g. :-

        "views/bar.js": {                               - id
            "file": "assets/bar-gkvgaI9m.js",           - filename (relative in build dir)
            "name": "bar",
            "src": "views/bar.js",
            "isEntry": true,
            "imports": ["_shared-B7PI925R.js"],
            "dynamicImports": ["baz.js"],
            "css": ["assets/foo-5UjPuW-k.css"]
        },

        <!-- if production -->
        <!-- for cssFile of manifest[name].css -->
        <link rel="stylesheet" href="/{{ cssFile }}" />

        <!-- for chunk of importedChunks(manifest, name) -->
        <!-- for cssFile of chunk.css -->
        <link rel="stylesheet" href="/{{ cssFile }}" />

        <script type="module" src="/{{ manifest[name].file }}"></script>

        <!-- for chunk of importedChunks(manifest, name) -->
        <link rel="modulepreload" href="/{{ chunk.file }}" />

    """
    def __init__(self, manifest):
        self._manifest = manifest
        self._lines = []
        self._imported = set() # want to avoid duplicates

    def get_safe_text(self) -> SafeText:
        return format_html_join('\n', '{}', ((part,) for part in self._lines))

    def add_chunk(self, chunk) -> None:
        self._add_css(chunk)
        self._add_module(chunk)

    def _add_css(self, chunk) -> None:
        if 'css' in chunk:
            for css in chunk['css']:
                if css not in self._imported:
                    self._lines.append(format_html('<link rel="stylesheet" href="{}{}">', VITE_BASE_URL, css))
                    self._imported.add(css)

    def _add_module(self, asset) -> None:
        # add the CSS of any imports
        if 'imports' in asset:
            for import_id in asset['imports']:
                import_chunk = self._manifest.get(import_id)
                self._add_css(import_chunk)

        if asset['file'] in self._imported:
            return # already imported
        self._imported.add(asset['file'])

        if DEV_MODE:
            self._lines.append(format_html('<script type="module" src="{}{}" crossorigin="anonymous"></script>', VITE_BASE_URL, asset["file"]))
        else:
            self._lines.append(format_html('<script type="module" src="{}{}"></script>', VITE_BASE_URL, asset["file"]))

        # add the preloads for the imports
        if 'imports' in asset:
            for import_id in asset['imports']:
                import_chunk = self._manifest.get(import_id)
                import_file = import_chunk['file']
                self._lines.append(format_html('<link rel="modulepreload" href="{}{}">', VITE_BASE_URL, import_file))


def dev_client_header() -> SafeText:
    if not DEV_MODE:
        return format_html('')

    # see (2): https://vite.dev/guide/backend-integration.html#backend-integration
    plugin_react = format_html("""\
<script type="module">
  import RefreshRuntime from '{}@react-refresh'
  RefreshRuntime.injectIntoGlobalHook(window)
  window.$RefreshReg$ = () => {{}}
  window.$RefreshSig$ = () => (type) => type
  window.__vite_plugin_react_preamble_installed__ = true
</script>""", VITE_URL)

    vite_client = format_html('<script type="module" src="{}@vite/client" crossorigin="anonymous"></script>', VITE_URL)

    return format_html('{}\n{}', plugin_react, vite_client)
