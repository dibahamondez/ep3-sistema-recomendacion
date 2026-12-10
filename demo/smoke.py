"""Prueba de humo de la demo local (sin AWS). Recorre el sistema de punta a punta.

Uso:  python3 demo/smoke.py            (con la demo levantada: bash demo/levantar.sh)
Sale con código 1 si algún caso falla. Solo usa la biblioteca estándar.
"""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

RECO = "http://localhost:8080"
API = "http://localhost:8082"
DASH = "http://localhost:8501"
KEY = {"X-Api-Key": "local-dev-key"}
DEMO_USER = 257597  # usuario conocido por el modelo (el mismo de la demo EP3)

results: list[tuple[bool, str, str]] = []


def call(method: str, url: str, body: dict | None = None, headers: dict | None = None) -> tuple[int, dict | str]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode()
            status = resp.status
    except urllib.error.HTTPError as exc:
        raw, status = exc.read().decode(), exc.code
    try:
        return status, json.loads(raw)
    except json.JSONDecodeError:
        return status, raw


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((ok, name, detail))
    print(f"  {'OK   ' if ok else 'FALLA'}  {name}  {detail}")


def main() -> int:
    print("Prueba de humo - demo EP3 (backend local del modelo)\n")

    # 1. Widget: usuario conocido -> ALS con explicación
    st, r = call("GET", f"{RECO}/v1/recommendations?user_id={DEMO_USER}&context=home&k=5", headers=KEY | {"Cache-Control": "no-cache"})
    ok = st == 200 and isinstance(r, dict) and r.get("strategy") == "als" and not r.get("degraded") and len(r.get("items", [])) == 5
    check("Widget: usuario conocido usa ALS (modelo real)", ok, f"strategy={r.get('strategy') if isinstance(r, dict) else st}")
    first = r["items"][0] if ok else {}
    check("Widget: cada recomendación trae su motivo", ok and "reason" in first, json.dumps(first.get("reason"), ensure_ascii=False))

    # 2. Ficha de producto -> similitud de productos
    if ok:
        item = first["item_id"]
        st, r2 = call("GET", f"{RECO}/v1/recommendations?context=pdp&k=5&item_id={item}", headers=KEY | {"Cache-Control": "no-cache"})
        strategy = r2.get("strategy") if isinstance(r2, dict) else st
        check("Ficha de producto: productos parecidos", st == 200 and strategy in ("item_similarity", "popular_category"), f"strategy={strategy}")

    # 3. Visitante nuevo -> cold start
    st, r = call("GET", f"{RECO}/v1/recommendations?user_id=999999999&context=home&k=5", headers=KEY | {"Cache-Control": "no-cache"})
    strategy = r.get("strategy") if isinstance(r, dict) else st
    check("Visitante nuevo: cold start con populares", st == 200 and str(strategy).startswith("popular"), f"strategy={strategy}")

    # 4. Seguridad: sin API key
    st, _ = call("GET", f"{RECO}/v1/recommendations?user_id={DEMO_USER}&context=home&k=5")
    check("Seguridad: sin API key responde 401", st == 401, f"status={st}")

    # 5. API empresarial: predicción con explicación
    st, r = call("POST", f"{API}/v1/recommendations/predict", {"user_id": DEMO_USER, "context": "home", "k": 5}, {"Cache-Control": "no-cache"})
    check("API empresarial: predicción en tiempo real", st == 200 and len(r.get("items", [])) == 5, f"status={st}")

    # 6. Validación de entrada
    st, r = call("POST", f"{API}/v1/recommendations/predict", {"user_id": DEMO_USER, "context": "otro"})
    check("API empresarial: contexto inválido responde 422", st == 422, f"status={st}")

    # 7. KPIs y promociones
    st, r = call("GET", f"{API}/v1/insights/kpis")
    summary = r.get("summary", {}) if isinstance(r, dict) else {}
    check("Insights: KPIs del embudo", st == 200 and bool(summary), f"{r.get('from')} a {r.get('to')}" if isinstance(r, dict) else str(st))
    st, r = call("GET", f"{API}/v1/insights/promotions?limit=5")
    check("Insights: promociones sugeridas", st == 200 and len(r.get("items", [])) > 0, f"{len(r.get('items', [])) if isinstance(r, dict) else st} productos")

    # 8. Reporte asíncrono: API -> RabbitMQ -> report-worker
    st, r = call("POST", f"{API}/v1/reports", {"report_type": "kpi_summary"})
    job = r.get("job_id") if isinstance(r, dict) else None
    check("Reporte: encolado en RabbitMQ (202)", st == 202 and bool(job), f"job_id={job}")
    status = None
    if job:
        for _ in range(30):
            st, r = call("GET", f"{API}/v1/reports/{job}")
            status = r.get("status") if isinstance(r, dict) else None
            if status in ("done", "failed"):
                break
            time.sleep(1)
        check("Reporte: generado por report-worker", status == "done", f"status={status}, filas={r.get('rows')}")

    # 9. Dashboard
    try:
        with urllib.request.urlopen(f"{DASH}/_stcore/health", timeout=10) as resp:
            dash_ok = resp.status == 200
    except Exception:  # noqa: BLE001
        dash_ok = False
    check("Dashboard en Streamlit responde", dash_ok)

    failed = [n for ok, n, _ in results if not ok]
    print(f"\n{len(results) - len(failed)}/{len(results)} casos OK")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
