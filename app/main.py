"""demo-api: blue-green ve canary dağıtım denemeleri için küçük bir REST API.

Ortam değişkenleri:
  APP_VERSION       İmaj etiketi (CI'da git commit kısa SHA'sı olarak gömülür).
  BASE_PATH         Uygulamanın yayınlandığı yol öneki (ör. /canary, /bluegreen).
  ERROR_RATE        0 ile 1 arası; /api isteklerinin bu oranı kasıtlı 500 döner.
  EXTRA_LATENCY_MS  /api isteklerine eklenen yapay gecikme (milisaniye).
  RELEASE_NOTE      Sürüm notu (boşsa release_note.txt dosyası okunur).
  POD_NAME          Yanıtı veren pod'un adı (Kubernetes Downward API ile gelir).

ERROR_RATE ve EXTRA_LATENCY_MS "hatalı sürüm" demosu içindir: Git'te bu değerler
değiştirildiğinde yeni bir sürüm çıkar ve Argo Rollouts analizinin onu yakalayıp
otomatik geri dönmesi (rollback) gösterilir.
"""

from __future__ import annotations

import asyncio
import os
import random
import time
from pathlib import Path

from fastapi import APIRouter, FastAPI, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)


def _float_env(name: str, default: float, low: float, high: float) -> float:
    """Ortam değişkenini sayıya çevirir; geçersizse varsayılanı, aralık dışıysa sınırı kullanır."""
    try:
        value = float(os.getenv(name, default))
    except ValueError:
        return default
    return min(max(value, low), high)


APP_VERSION = os.getenv("APP_VERSION", "dev")
_base = os.getenv("BASE_PATH", "").strip("/")
BASE_PATH = f"/{_base}" if _base else ""
ERROR_RATE = _float_env("ERROR_RATE", 0.0, 0.0, 1.0)
EXTRA_LATENCY_MS = _float_env("EXTRA_LATENCY_MS", 0.0, 0.0, 10_000.0)
POD_NAME = os.getenv("POD_NAME", os.getenv("HOSTNAME", "local"))


def _release_note() -> str:
    note = os.getenv("RELEASE_NOTE", "").strip()
    if note:
        return note
    note_file = Path(__file__).with_name("release_note.txt")
    return note_file.read_text(encoding="utf-8").strip() if note_file.exists() else ""


RELEASE_NOTE = _release_note()

# --- Prometheus metrikleri -------------------------------------------------
# Argo Rollouts analizi bu metrikleri pod etiketleriyle (rollouts_pod_template_hash)
# filtreleyerek yalnızca YENİ sürümün hata oranını ve gecikmesini ölçer.
# Global kayıt yerine uygulamaya ait bir kayıt defteri kullanılır (testlerde temiz başlangıç).
REGISTRY = CollectorRegistry()
REQUESTS = Counter(
    "http_requests_total",
    "API'ye gelen istek sayısı",
    ["route", "status"],
    registry=REGISTRY,
)
LATENCY = Histogram(
    "http_request_duration_seconds",
    "API yanıt süresi (saniye)",
    ["route"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
    registry=REGISTRY,
)
APP_INFO = Gauge("app_info", "Çalışan sürüm bilgisi", ["version"], registry=REGISTRY)
APP_INFO.labels(version=APP_VERSION).set(1)

PRODUCTS = [
    {"id": 1, "name": "Kablosuz kulaklık", "price": 1299.90},
    {"id": 2, "name": "Mekanik klavye", "price": 2149.00},
    {"id": 3, "name": "USB-C hub", "price": 649.50},
    {"id": 4, "name": "27 inç monitör", "price": 7499.00},
]

app = FastAPI(title="demo-api", version=APP_VERSION, docs_url=None, redoc_url=None)
api = APIRouter()


@app.middleware("http")
async def metrics_and_faults(request: Request, call_next):
    """Yalnızca /api isteklerini ölçer; hata/gecikme enjeksiyonunu burada uygular."""
    path = request.url.path
    if not path.startswith(f"{BASE_PATH}/api/"):
        return await call_next(request)

    route = path[len(BASE_PATH) :]
    start = time.perf_counter()
    if EXTRA_LATENCY_MS:
        await asyncio.sleep(EXTRA_LATENCY_MS / 1000)
    if ERROR_RATE and random.random() < ERROR_RATE:
        response: Response = JSONResponse({"error": "kasıtlı hata (ERROR_RATE)"}, status_code=500)
    else:
        response = await call_next(request)

    response.headers["X-App-Version"] = APP_VERSION
    response.headers["X-Pod-Name"] = POD_NAME
    LATENCY.labels(route=route).observe(time.perf_counter() - start)
    REQUESTS.labels(route=route, status=str(response.status_code)).inc()
    return response


@api.get("/api/products")
async def list_products():
    return {"version": APP_VERSION, "products": PRODUCTS}


@api.get("/api/version")
async def version():
    return {"version": APP_VERSION, "pod": POD_NAME, "release_note": RELEASE_NOTE}


@api.get("/", response_class=HTMLResponse)
async def home():
    # Sürümden türetilen renk: videoda hangi sürümün yanıt verdiği gözle görülsün diye.
    hue = int.from_bytes(APP_VERSION.encode(), "big") % 360
    return f"""<!doctype html><html lang="tr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>demo-api {APP_VERSION}</title>
<style>body{{font-family:system-ui,sans-serif;margin:0;display:grid;place-items:center;min-height:100vh;
background:hsl({hue} 70% 92%)}}main{{background:#fff;padding:2rem 2.5rem;border-radius:12px;
border-top:8px solid hsl({hue} 70% 40%);box-shadow:0 2px 12px #0002}}code{{font-size:1.4rem}}</style></head>
<body><main><h1>demo-api</h1><p>Sürüm: <code>{APP_VERSION}</code></p>
<p>Pod: <code>{POD_NAME}</code></p><p>{RELEASE_NOTE}</p></main></body></html>"""


app.include_router(api, prefix=BASE_PATH)


@app.get("/healthz")
async def healthz():
    """Liveness: süreç ayakta mı?"""
    return {"status": "ok"}


@app.get("/readyz")
async def readyz():
    """Readiness: pod trafik almaya hazır mı?"""
    return {"status": "ready", "version": APP_VERSION}


@app.get("/metrics")
async def metrics():
    return Response(generate_latest(REGISTRY), media_type=CONTENT_TYPE_LATEST)
