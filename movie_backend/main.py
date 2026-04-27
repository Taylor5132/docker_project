# main.py
from fastapi import FastAPI, Depends, Query, HTTPException
from sqlalchemy import bindparam
import analysis     # 장르 / 배급 / 타이밍 분석 라우터
import analytics    # 박스오피스 커브 / 비교 대상 추천 라우터
import search       # Elasticsearch 검색 라우터
import ocr_router   # 포스터 OCR 라우터
from sqlalchemy import text
from sqlalchemy.orm import Session
from typing import List, Optional
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

import models, schemas, database

app = FastAPI()

# ─── 서버 시작 시 분석 캐시 자동 워밍 (병렬) ─────────────────────────────────
def _warm_one(name: str, fn) -> None:
    """각 엔드포인트를 독립 DB 세션으로 실행 — 스레드 안전."""
    db = database.SessionLocal()
    try:
        fn(db=db)
        print(f"[cache] ✅ {name}")
    except Exception as e:
        print(f"[cache] ⚠️  {name} 실패 — {e}")
    finally:
        db.close()

def _warm_analysis_cache():
    """
    6개 분석 엔드포인트를 ThreadPoolExecutor로 병렬 실행.
    각 함수는 독립 DB 세션을 사용하므로 스레드 충돌 없음.
    총 워밍 시간 ≈ 가장 느린 단일 엔드포인트 시간 (순차 대비 ~5배 단축).
    """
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
            future.result()   # 예외는 _warm_one 내부에서 이미 출력됨

@app.on_event("startup")
async def startup_event():
    thread = threading.Thread(target=_warm_analysis_cache, daemon=True)
    thread.start()
    print("[cache] 🔥 분석 캐시 워밍 병렬 백그라운드 시작 (6개 동시)")

# ─── 미들웨어 ────────────────────────────────────────────────────────────────
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── 라우터 등록 (순서 중요) ─────────────────────────────────────────────────
# analysis / search / ocr 는 /api/movies 와 충돌 없으므로 먼저 등록
app.include_router(analysis.router)                    # /api/analysis/...
app.include_router(search.router,     prefix="/api")   # /api/search
app.include_router(ocr_router.router)                  # /api/scan-poster (prefix 내장)

# analytics 는 /api/movies/{movie_id}/boxoffice 패턴 → 아래 @app.get 라우트 등록 후 맨 마지막
# (등록 위치를 파일 하단으로 내림 — 아래 주석 참고)


# ─── 공통 SELECT 컬럼 블록 (kobis_movie_detail 기준) ─────────────────────────
# movie_id is resolved via COALESCE(kmd.movie_id, mim.movie_id) so that
# movies linked only through movie_id_mapping are also included.
_KOBIS_MOVIE_COLUMNS = """
    COALESCE(kmd.movie_id, mim.movie_id)                               AS movie_id,
    kmd.movie_nm                                                       AS title,
    COALESCE(NULLIF(kmd.movie_nm_og, ''), NULLIF(kmd.movie_nm_en, '')) AS original_title,
    kmd.prdt_stat_nm                                                   AS status,
    kmd.show_tm                                                        AS runtime,
    CASE
        WHEN kmd.open_dt IS NULL OR kmd.open_dt = ''
            THEN DATE_FORMAT(m.release_date, '%Y-%m-%d')
        WHEN LENGTH(kmd.open_dt) = 8
            THEN DATE_FORMAT(STR_TO_DATE(kmd.open_dt, '%Y%m%d'), '%Y-%m-%d')
        ELSE kmd.open_dt
    END                                                                AS release_date,
    m.poster_path,
    m.backdrop_path,
    m.popularity,
    m.vote_count,
    m.vote_average,
    COALESCE(m.adult, 0)                                               AS adult,
    m.collection_id,
    m.language_id,
    m.imdb_id,
    m.tagline,
    m.overview,
    m.budget,
    m.revenue
"""

# ─── 공통 FROM + JOIN 블록 ────────────────────────────────────────────────────
# Only returns movies present in all three sources:
#   1. kobis_movie_detail    — KOBIS metadata
#   2. movies (TMDB)         — poster, overview, popularity
#   3. kobis_daily_boxoffice — has actual box office data
#
# movie_id_mapping now has UNIQUE constraints on both movie_id and kobis_movie_cd
# so the join is guaranteed 1:1 — no dedup subqueries needed.
_KOBIS_MOVIE_FROM = """
    FROM kobis_movie_detail kmd
    LEFT JOIN movie_id_mapping mim
           ON kmd.kobis_movie_cd = mim.kobis_movie_cd
          AND mim.match_method NOT LIKE '%no_match%'
    INNER JOIN movies m
            ON COALESCE(kmd.movie_id, mim.movie_id) = m.movie_id
    WHERE EXISTS (
        SELECT 1 FROM kobis_daily_boxoffice kbo
        WHERE kbo.kobis_movie_cd = kmd.kobis_movie_cd
    )
"""

# ─── 개봉일 정렬 표현식 ──────────────────────────────────────────────────────
_KOBIS_ORDER_EXPR = """
    COALESCE(
        CASE
            WHEN kmd.open_dt IS NULL OR kmd.open_dt = ''  THEN NULL
            WHEN LENGTH(kmd.open_dt) = 8                  THEN STR_TO_DATE(kmd.open_dt, '%Y%m%d')
            ELSE STR_TO_DATE(kmd.open_dt, '%Y-%m-%d')
        END,
        m.release_date
    ) DESC
"""


# ── 1. 영화 목록 — kobis_movie_detail 기준, 무한 스크롤 ──────────────────────
@app.get("/api/movies", response_model=List[schemas.MovieResponse])
def read_movies(
    skip:  int           = Query(0),
    limit: int           = Query(20),
    q:     Optional[str] = Query(None),
    db:    Session       = Depends(database.get_db),
):
    sql = f"""
        SELECT {_KOBIS_MOVIE_COLUMNS}
        {_KOBIS_MOVIE_FROM}
          AND (:q IS NULL OR kmd.movie_nm LIKE :q_pattern)
        ORDER BY {_KOBIS_ORDER_EXPR}
        LIMIT :limit OFFSET :skip
    """
    try:
        result = db.execute(
            text(sql),
            {"q": q, "q_pattern": f"%{q}%" if q else None, "limit": limit, "skip": skip},
        )
        return result.mappings().all()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── 2. 인기 랭킹 — 최근 1년, popularity 순 ───────────────────────────────────
#    ⚠️ /ranking 은 반드시 /{movie_id} 보다 먼저 정의해야 "ranking" 이 int 로 파싱되지 않음
@app.get("/api/movies/ranking", response_model=List[schemas.MovieResponse])
def get_movie_ranking(db: Session = Depends(database.get_db)):
    sql = text(f"""
        SELECT {_KOBIS_MOVIE_COLUMNS}
        {_KOBIS_MOVIE_FROM}
          AND (
            (
                kmd.open_dt IS NOT NULL
                AND kmd.open_dt != ''
                AND LENGTH(kmd.open_dt) = 8
                AND STR_TO_DATE(kmd.open_dt, '%Y%m%d') >= DATE_SUB(CURDATE(), INTERVAL 1 YEAR)
            ) OR (
                (kmd.open_dt IS NULL OR kmd.open_dt = '')
                AND m.release_date >= DATE_SUB(CURDATE(), INTERVAL 1 YEAR)
            )
          )
        ORDER BY m.popularity DESC, m.revenue DESC
        LIMIT 20
    """)
    try:
        return db.execute(sql).mappings().all()
    except Exception as e:
        raise HTTPException(status_code=500, detail="랭킹 조회 실패")


# ── 3. 단일 영화 상세 — movie_id(TMDB int) 기준 ──────────────────────────────
#    ⚠️ /ranking 보다 아래, /{movie_id}/similar 보다 위에 위치해야 함
#
#    JOIN 전략:
#      Primary   : kobis_movie_detail.movie_id = :movie_id  (직접 매핑된 경우)
#      Fallback  : movie_id_mapping.movie_id = :movie_id    (expander 로 추가된 2004~
#                  데이터 등 kobis_movie_detail.movie_id 가 아직 NULL 인 경우 대비)
#    COALESCE(kmd.movie_id, mim.movie_id) 로 두 경로를 단일 쿼리로 처리.
@app.get("/api/movies/{movie_id}", response_model=schemas.MovieResponse)
def get_movie_detail(
    movie_id: int,
    db: Session = Depends(database.get_db),
):
    sql = text(f"""
        SELECT {_KOBIS_MOVIE_COLUMNS}
        {_KOBIS_MOVIE_FROM}
          AND COALESCE(kmd.movie_id, mim.movie_id) = :movie_id
        LIMIT 1
    """)
    try:
        row = db.execute(sql, {"movie_id": movie_id}).mappings().first()
        if not row:
            raise HTTPException(status_code=404, detail="영화를 찾을 수 없습니다.")
        return row
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── 4. 유사 영화 — 장르 겹침 + popularity 기준 ──────────────────────────────
#    ⚠️ /{movie_id} 보다 아래에 위치해야 FastAPI 라우트 충돌 없음
@app.get("/api/movies/{movie_id}/similar", response_model=schemas.SimilarResponse)
def get_similar_movies(
    movie_id: int,
    limit: int = Query(20, ge=1, le=50),
    db: Session = Depends(database.get_db),
):
    try:
        # ── 대상 영화 장르 조회 ───────────────────────────────────────────
        genre_rows = db.execute(
            text("SELECT genre_id FROM movies_genres WHERE movie_id = :mid"),
            {"mid": movie_id},
        ).fetchall()
        genre_ids = [r[0] for r in genre_rows]

        # ── 유사 영화 쿼리 ────────────────────────────────────────────────
        if genre_ids:
            # 장르 겹침 수 내림차순 → popularity 내림차순
            sim_sql = text("""
                SELECT m.movie_id,
                       m.title,
                       DATE_FORMAT(m.release_date, '%Y-%m-%d') AS release_date,
                       CAST(m.vote_average  AS DECIMAL(4,1))   AS vote_average,
                       CAST(m.popularity    AS DECIMAL(12,3))  AS popularity,
                       m.poster_path
                FROM movies m
                JOIN movies_genres mg ON mg.movie_id = m.movie_id
                WHERE mg.genre_id IN :gids
                  AND m.movie_id  != :mid
                  AND m.poster_path IS NOT NULL
                GROUP BY m.movie_id
                ORDER BY COUNT(mg.genre_id) DESC, m.popularity DESC
                LIMIT :lim
            """).bindparams(bindparam("gids", expanding=True))
            rows = db.execute(
                sim_sql, {"gids": genre_ids, "mid": movie_id, "lim": limit}
            ).mappings().all()
        else:
            # 장르 정보 없으면 popularity 순 폴백
            rows = db.execute(
                text("""
                    SELECT movie_id, title,
                           DATE_FORMAT(release_date, '%Y-%m-%d') AS release_date,
                           CAST(vote_average AS DECIMAL(4,1))    AS vote_average,
                           CAST(popularity   AS DECIMAL(12,3))   AS popularity,
                           poster_path
                    FROM movies
                    WHERE movie_id != :mid AND poster_path IS NOT NULL
                    ORDER BY popularity DESC
                    LIMIT :lim
                """),
                {"mid": movie_id, "lim": limit},
            ).mappings().all()

        # ── 대상 영화 imdb_id ─────────────────────────────────────────────
        imdb_row = db.execute(
            text("SELECT imdb_id FROM movies WHERE movie_id = :mid"),
            {"mid": movie_id},
        ).first()

        return {
            "movie_id": movie_id,
            "imdb_id":  imdb_row[0] if imdb_row else None,
            "count":    len(rows),
            "similar":  list(rows),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─── analytics 라우터 등록 (마지막 — /api/movies/{movie_id} 이후에 위치) ─────
app.include_router(analytics.router, prefix="/api")   # /api/movies/{id}/boxoffice
