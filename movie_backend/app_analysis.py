import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import analysis
import database

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(analysis.router)


def _warm_one(name: str, fn) -> None:
    db = database.SessionLocal()
    try:
        fn(db=db)
        print(f"[cache] ✅ {name}")
    except Exception as e:
        print(f"[cache] ⚠️  {name} 실패 — {e}")
    finally:
        db.close()


def _warm_analysis_cache():
    targets = [
        ("weekly-audience",      analysis.get_weekly_audience),
        ("opening-day",          analysis.get_opening_day),
        ("w1-day-pattern",       analysis.get_w1_day_pattern),
        ("weekend-prediction",   analysis.get_weekend_prediction),
        ("screen-strategy",      analysis.get_screen_strategy),
        ("screen-strategy-w1w2", analysis.get_screen_strategy_w1w2),
    ]
    with ThreadPoolExecutor(max_workers=len(targets)) as executor:
        futures = {executor.submit(_warm_one, name, fn): name for name, fn in targets}
        for future in as_completed(futures):
            future.result()


@app.on_event("startup")
async def startup_event():
    thread = threading.Thread(target=_warm_analysis_cache, daemon=True)
    thread.start()
    print("[cache] 🔥 분석 캐시 워밍 병렬 백그라운드 시작 (6개 동시)")
