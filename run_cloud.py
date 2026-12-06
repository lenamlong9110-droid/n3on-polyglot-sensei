"""Cloud 24/7 Entrypoint for Render.com / HF Spaces (Auto-Bootstrap Source + Private DB Restore + Auto-Sync)."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import sys
import tempfile

# 1. Ensure cloud paths are set BEFORE importing backend modules!
os.environ.setdefault("N3ON_CLOUD_MODE", "1")
default_tmp = Path(tempfile.gettempdir())
os.environ.setdefault("N3ON_DATA_DIR", str(default_tmp / "n3on_data"))
os.environ.setdefault("N3ON_CACHE_DIR", str(default_tmp / "n3on_cache"))

data_dir = Path(os.environ["N3ON_DATA_DIR"])
cache_dir = Path(os.environ["N3ON_CACHE_DIR"])
data_dir.mkdir(parents=True, exist_ok=True)
cache_dir.mkdir(parents=True, exist_ok=True)


def _ensure_source_tree() -> Path:
    """Guarantee backend/ and frontend/ exist cleanly (auto-bootstraps from HF source mirror if GitHub web upload skipped subfolders)."""
    app_root = Path(__file__).resolve().parent
    if (app_root / "backend" / "main.py").exists() and (app_root / "frontend" / "mobile.html").exists():
        if str(app_root) not in sys.path:
            sys.path.insert(0, str(app_root))
        return app_root

    # Fallback: check if subfolders were uploaded nested one level down (e.g. CLOUD_UPLOAD_GITHUB/backend)
    for child in app_root.iterdir():
        if child.is_dir() and (child / "backend" / "main.py").exists() and (child / "frontend" / "mobile.html").exists():
            print(f"[CLOUD BOOT] Found nested source root at {child}", flush=True)
            if str(child) not in sys.path:
                sys.path.insert(0, str(child))
            return child

    present = sorted(p.name for p in app_root.iterdir()) if app_root.exists() else []
    src_repo = os.environ.get("N3ON_SRC_REPO", "lenamlong9110/n3on-sensei-cloud-src").strip()
    print(
        f"[CLOUD BOOT] backend/ or frontend/ not found in {app_root} (present={present}). "
        f"Auto-fetching clean source from HF repo '{src_repo}'...",
        flush=True,
    )

    from huggingface_hub import snapshot_download

    tok = os.environ.get("HF_TOKEN", "").strip() or None
    target_dir = app_root
    try:
        probe = app_root / ".n3on_write_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
    except Exception:
        target_dir = default_tmp / "n3on_src"
        target_dir.mkdir(parents=True, exist_ok=True)

    snapshot_download(
        repo_id=src_repo,
        repo_type="model",
        local_dir=str(target_dir),
        allow_patterns=["backend/**", "frontend/**"],
        token=tok,
    )
    if str(target_dir) not in sys.path:
        sys.path.insert(0, str(target_dir))
    print(f"[CLOUD BOOT] Auto-fetched backend/ & frontend/ into {target_dir}", flush=True)
    return target_dir


SOURCE_ROOT = _ensure_source_tree()

# 2. Copy read-only open-licensed bundled corpora (if running inside pre-bundled Docker image)
bundled_dir = Path("/app/bundled_cache")
if bundled_dir.exists():
    for fname in ("ultra_lexicon.db", "tatoeba_corpus.db"):
        src = bundled_dir / fname
        dst = cache_dir / fname
        if src.exists() and (not dst.exists() or dst.stat().st_size < 4096):
            shutil.copy2(str(src), str(dst))
            print(f"[CLOUD BOOT] Ready open corpus: {dst} ({round(dst.stat().st_size / 1024, 1)} KB)", flush=True)

# 3. Restore Operator's private progress DB + open corpora from Private HF Dataset BEFORE init_db!
from backend.cloud_sync import restore_db_from_hf_vault

r_res = restore_db_from_hf_vault()
print(f"[CLOUD BOOT] Private HF Dataset restore: {r_res}", flush=True)

# 4. Import FastAPI app directly (immune to cwd/sys.path discrepancies) & launch Uvicorn!
import uvicorn
from backend.main import app as fastapi_app

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "7860"))
    print(f"[CLOUD BOOT] Starting N3ON Polyglot Sensei 24/7 Cloud on 0.0.0.0:{port} (src={SOURCE_ROOT}) ...", flush=True)
    uvicorn.run(fastapi_app, host="0.0.0.0", port=port, log_level="info")
