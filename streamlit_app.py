"""Application web du projet CL02 – regroupement de commandes (order batching).

Lancer en local :   python -m streamlit run streamlit_app.py
Déploiement :       Streamlit Community Cloud, fichier principal = streamlit_app.py

Les pages sont dans ``webapp/page_*.py`` ; les algorithmes dans ``obp/``.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:                 # packages obp et webapp, sans installation
    sys.path.insert(0, str(ROOT))


def _drop_stale_modules() -> None:
    """After a new commit, Streamlit Cloud re-runs this script but keeps the old ``webapp`` and ``obp``
    modules in memory, so a name added in the new code cannot be imported.  When a source file has
    changed since the modules were loaded, forget them so that they are imported again."""
    files = sorted([*(ROOT / "webapp").rglob("*.py"), *(ROOT / "obp").rglob("*.py")])
    stamp = tuple((str(f), f.stat().st_mtime_ns, f.stat().st_size) for f in files)
    loaded = sys.modules.get("webapp")
    if loaded is not None and getattr(loaded, "_source_stamp", None) != stamp:
        for name in [m for m in sys.modules if m.split(".")[0] in ("webapp", "obp")]:
            del sys.modules[name]
        import importlib
        importlib.invalidate_caches()             # folders may have moved since the last run
    import webapp
    webapp._source_stamp = stamp


_drop_stale_modules()

import streamlit as st  # noqa: E402

st.set_page_config(page_title="Order batching – CL02", page_icon="📦",
                   layout="wide", initial_sidebar_state="collapsed")

from webapp.common import inject_css, top_bar  # noqa: E402
from webapp.nav import build_pages  # noqa: E402

inject_css()
page = st.navigation(build_pages(), position="top")
top_bar()                                     # units and language, on every page
page.run()
