"""Genera los datos de la demo sin AWS (`demo/datos/`) a partir del dataset RetailRocket.

Solo lo corre quien mantiene el repo (requiere data/raw/retailrocket/ y `pip install -r ml/requirements.txt`).
Quien usa la demo no lo necesita: `demo/levantar.sh` descomprime lo que este script deja en el repo.

Pasos: prepara los datos -> entrena el ALS (mismos hiperparámetros del endpoint) -> exporta catálogo,
populares y analítica -> reduce el artefacto (float16 y usuarios más activos) -> comprime en partes < 45 MB.

Uso:
    python demo/preparar_datos.py [--raw data/raw/retailrocket] [--users 40000]
"""
from __future__ import annotations

import argparse
import io
import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ml"))
from recsys import ARTIFACT_META, ARTIFACT_NPZ, Recommender  # noqa: E402

DEMO_USERS = [257597]  # usuarios que se muestran en la demo y en la colección de Postman
PART_SIZE = 45 * 1024 * 1024


def run(*args: str) -> None:
    print("$", " ".join(args), flush=True)
    subprocess.run([sys.executable, *args], cwd=ROOT, check=True)


def reduce_model(src: Path, dst: Path, n_users: int) -> None:
    rec = Recommender.load(src)
    sizes = np.diff(rec.history.indptr)
    keep = set(np.argsort(-sizes, kind="stable")[:n_users].tolist())
    keep |= {rec.user_row(u) for u in DEMO_USERS if rec.user_row(u) is not None}
    rows = np.array(sorted(keep), dtype=np.int64)
    history = rec.history[rows]
    dst.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        dst / ARTIFACT_NPZ,
        user_factors=rec.user_factors[rows].astype(np.float16),
        item_factors=rec.item_factors.astype(np.float16),
        user_ids=rec.user_ids[rows],
        item_ids=rec.item_ids,
        history_indptr=history.indptr,
        history_indices=history.indices,
        popularity=rec.popularity,
        item_category=rec.item_category,
    )
    meta = dict(rec.metadata)
    meta["demo"] = {"users_kept": int(len(rows)), "users_total": int(len(rec.user_ids)), "dtype": "float16"}
    (dst / ARTIFACT_META).write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"modelo demo: {len(rows)} de {len(rec.user_ids)} usuarios, {len(rec.item_ids)} productos, "
          f"{(dst / ARTIFACT_NPZ).stat().st_size / 1e6:.1f} MB")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raw", type=Path, default=Path("data/raw/retailrocket"))
    parser.add_argument("--users", type=int, default=40000, help="usuarios más activos que conserva el modelo de la demo")
    args = parser.parse_args()

    stage = ROOT / "build" / "demo-stage"
    shutil.rmtree(stage, ignore_errors=True)
    run("ml/prepare_data.py", "--raw", str(args.raw), "--out", "data/processed")
    run("ml/train.py", "--processed", "data/processed", "--model-dir", "models/als", "--splits", "train,valid")
    run("ml/export_serving_data.py", "--model-dir", "models/als", "--processed", "data/processed", "--out", str(stage / "serving"))
    run("ml/export_analytics.py", "--raw", str(args.raw), "--out", str(stage / "analytics"))
    reduce_model(ROOT / "models" / "als", stage / "model", args.users)

    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz", compresslevel=9) as tar:
        for name in ("model", "serving", "analytics"):
            tar.add(stage / name, arcname=name)
    data = buf.getvalue()
    out = ROOT / "demo" / "datos"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    for n, start in enumerate(range(0, len(data), PART_SIZE)):
        (out / f"datos-demo.tar.gz.part-{n:02d}").write_bytes(data[start:start + PART_SIZE])
    print(f"demo/datos: {len(data) / 1e6:.1f} MB en {len(list(out.iterdir()))} partes")


if __name__ == "__main__":
    main()
