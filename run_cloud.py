"""Cloud 24/7 Entrypoint for Hugging Face Spaces Docker (Port 7860, uid 1000, Private DB Restore + Auto-Sync)."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import sys

# Ensure cloud paths are set BEFORE importing backend modules!
os.environ.setdefault("N3ON_CLOUD_MODE", "1")
os.environ.setdefault("N3ON_DATA_DIR", "/tmp/n3on_data")
os.environ.setdefault("N3ON_CACHE_DIR", "/tmp/n3on_cache")

data_dir = Path(os.environ["N3ON_DATA_DIR"])
cache_dir = Path(os.environ["N3ON_CACHE_DIR"])
data_dir.mkdir(parents=True, exist_ok=True)
cache_dir.mkdir(parents=True, exist_ok=True)

# Copy read-only open-licensed bundled corpora (28,391-word Lexicon + Tatoeba CC-BY) into writable runtime_cache!
bundled_dir = Path("/app/bundled_cache")
if bundled_dir.exists():
    for fname in ("ultra_lexicon.db", "tatoeba_corpus.db"):
        src = bundled_dir / fname
        dst = cache_dir / fname
        if src.exists() and (not dst.exists() or dst.stat().st_size < 4096):
            shutil.copy2(str(src), str(dst))
            print(f"[CLOUD BOOT] Ready open corpus: {dst} ({round(dst.stat().st_size / 1024, 1)} KB)", flush=True)

# Restore Operator's private progress DB (Ren memories, chat history, SRS cards, 36 customs cases) BEFORE init_db!
from backend.cloud_sync import restore_db_from_hf_vault

r_res = restore_db_from_hf_vault()
print(f"[CLOUD BOOT] Private HF Dataset restore: {r_res}", flush=True)

# Now safely initialize schema & start FastAPI on Hugging Face Spaces port 7860!
import uvicorn

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "7860"))
    print(f"[CLOUD BOOT] Starting N3ON Polyglot Sensei 24/7 Cloud on 0.0.0.0:{port} ...", flush=True)
    uvicorn.run("backend.main:app", host="0.0.0.0", port=port, log_level="info")
