"""
Search Router — Elasticsearch → MariaDB
========================================
Replaces the MariaDB LIKE search for the main page search bar.

Flow:
  1. Query Elasticsearch films index with fuzzy + nori matching
  2. Extract movie_ids from matched kobis_movie_cd via bridge table
  3. Fetch poster_path and display data from MariaDB movies table
  4. Return combined results

Endpoint : GET /api/search?q=파묘&size=10
"""

from fastapi import APIRouter, Query, HTTPException
from elasticsearch import Elasticsearch
from sqlalchemy import text
from typing import Optional
import database

router = APIRouter()


def normalize_open_dt(raw) -> str | None:
    """
    Normalize any open_dt value to ISO 8601 'YYYY-MM-DD' or None.

    Handles:
      "20040517"  → "2004-05-17"   KOBIS 8-digit format
      "20040000"  → "2004-01-01"   KOBIS partial (year only) — use Jan 1 as placeholder
      "0"         → None           KOBIS unknown marker
      "00000000"  → None           KOBIS unknown marker
      "2004-05-17"→ "2004-05-17"   already ISO (TMDB fallback)
      datetime.date → "YYYY-MM-DD" SQLAlchemy date object (TMDB fallback)
      None / ""   → None
    """
    if raw is None:
        return None
    # SQLAlchemy returns datetime.date for date columns
    if hasattr(raw, 'isoformat'):
        return raw.isoformat()
    s = str(raw).strip()
    if not s or s == '0':
        return None
    # 8-digit KOBIS format YYYYMMDD
    if len(s) == 8 and s.isdigit():
        if s == '00000000':
            return None
        year, month, day = s[:4], s[4:6], s[6:8]
        # Partial dates (month=00 or day=00) — use 01 as placeholder
        month = month if month != '00' else '01'
        day   = day   if day   != '00' else '01'
        return f"{year}-{month}-{day}"
    # Already ISO 10-char format
    if len(s) == 10 and s[4] == '-' and s[7] == '-':
        return s
    return None


# ── Elasticsearch client ───────────────────────────────────────────
es = Elasticsearch(
    "http://192.168.0.2:9200",
    verify_certs=False,
    ssl_show_warn=False,
)

# ══════════════════════════════════════════════════════════════════
# GET /api/search
# ══════════════════════════════════════════════════════════════════

@router.get("/search")
async def search_movies(
    q:    str           = Query(..., min_length=1, description="검색어"),
    size: Optional[int] = Query(20,  ge=1, le=50,  description="결과 수"),
):
    """
    Search films by title, director, or actor name.
    Uses Elasticsearch fuzzy matching with nori Korean analyzer.
    Falls back to empty list on ES failure.
    """

    # ── Step 1: Query Elasticsearch ───────────────────────────────
    try:
        es_result = es.search(
            index="films",
            body={
                "size": size,
                "query": {
                    "bool": {
                        "should": [
                            # ① Exact prefix match on raw keyword — HIGHEST priority
                            #   '범죄도' → startsWith → '범죄도시', '범죄도시2', '범죄도시3' ...
                            #   No analyzer involved: pure character-level prefix.
                            {
                                "prefix": {
                                    "movie_nm.keyword": {
                                        "value": q,
                                        "boost": 10.0,
                                    }
                                }
                            },
                            # ② Prefix wildcard — same intent, slightly broader
                            #   Handles edge cases where prefix query alone misses
                            {
                                "wildcard": {
                                    "movie_nm.keyword": {
                                        "value": f"{q}*",
                                        "boost": 7.0,
                                    }
                                }
                            },
                            # ③ Nori-analyzed match on KOBIS title
                            #   Handles full-word Korean morpheme search (파묘 → 파+묘)
                            {
                                "match": {
                                    "movie_nm": {
                                        "query":     q,
                                        "fuzziness": "AUTO",
                                        "boost":     4.0,
                                    }
                                }
                            },
                            # ④ Fuzzy on exact keyword — typo tolerance
                            #   e.g. 파묘 → 파뇨 (fuzziness=1) still matches
                            {
                                "fuzzy": {
                                    "movie_nm.keyword": {
                                        "value":     q,
                                        "fuzziness": "AUTO",
                                        "boost":     3.0,
                                    }
                                }
                            },
                            # ⑤ Contains wildcard — mid-word partial match
                            {
                                "wildcard": {
                                    "movie_nm.keyword": {
                                        "value": f"*{q}*",
                                        "boost": 2.0,
                                    }
                                }
                            },
                            # ⑥ TMDB title fallback — for films not in KOBIS index
                            {
                                "match": {
                                    "tmdb_title": {
                                        "query":     q,
                                        "fuzziness": "AUTO",
                                        "boost":     1.5,
                                    }
                                }
                            },
                        ],
                        "minimum_should_match": 1,
                    }
                },
                "_source": [
                    "kobis_movie_cd", "movie_id",
                    "movie_nm", "movie_nm_en", "tmdb_title",
                    "directors", "genres", "nations",
                    "prdt_stat_nm", "open_dt", "prdt_year",
                    "has_distributor", "is_unreleased",
                    "distributor_nm",
                ]
            }
        )
        hits = es_result["hits"]["hits"]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"검색 서버 오류: {str(e)}")

    if not hits:
        return {"query": q, "total": 0, "results": []}

    # ── Step 2: Collect movie_ids from ES hits ─────────────────────
    # ES documents have movie_id directly — use it
    # For docs where movie_id is null, fall back via bridge table using kobis_movie_cd
    movie_id_map   = {}   # kobis_movie_cd → movie_id
    kobis_cds_no_id = []  # kobis_movie_cds that have no movie_id in ES

    for hit in hits:
        src = hit["_source"]
        cd  = src.get("kobis_movie_cd")
        mid = src.get("movie_id")
        if mid:
            movie_id_map[cd] = mid
        elif cd:
            kobis_cds_no_id.append(cd)

    # Bridge table fallback for any without movie_id
    if kobis_cds_no_id:
        try:
            db_session = next(database.get_db())
            placeholders = ", ".join([f":cd{i}" for i in range(len(kobis_cds_no_id))])
            params = {f"cd{i}": cd for i, cd in enumerate(kobis_cds_no_id)}
            rows = db_session.execute(
                text(f"""
                    SELECT kobis_movie_cd, movie_id
                    FROM movie_id_mapping
                    WHERE kobis_movie_cd IN ({placeholders})
                """),
                params
            ).mappings().all()
            for row in rows:
                movie_id_map[row["kobis_movie_cd"]] = row["movie_id"]
        except Exception:
            pass

    # ── Step 3: Verify all three sources exist + fetch poster data ──
    # Only include movies present in: movies (TMDB) + kobis_daily_boxoffice.
    # kobis_movie_detail is guaranteed by the ES index (indexed from kobis_movie_detail).
    all_movie_ids = list(set(v for v in movie_id_map.values() if v))
    poster_data    = {}   # movie_id → {poster_path, release_date, ...}
    valid_cds      = set()  # kobis_movie_cds that pass the 3-source filter

    if all_movie_ids:
        try:
            db_session = next(database.get_db())
            placeholders = ", ".join([f":mid{i}" for i in range(len(all_movie_ids))])
            params = {f"mid{i}": mid for i, mid in enumerate(all_movie_ids)}

            # Fetch TMDB data AND check kobis_daily_boxoffice exists in one query
            rows = db_session.execute(
                text(f"""
                    SELECT m.movie_id, m.title, m.original_title,
                           m.poster_path, m.release_date, m.popularity
                    FROM movies m
                    WHERE m.movie_id IN ({placeholders})
                      AND EXISTS (
                          SELECT 1
                          FROM movie_id_mapping mim
                          JOIN kobis_daily_boxoffice kbo
                            ON mim.kobis_movie_cd = kbo.kobis_movie_cd
                          WHERE mim.movie_id = m.movie_id
                          LIMIT 1
                      )
                """),
                params
            ).mappings().all()
            for row in rows:
                poster_data[row["movie_id"]] = dict(row)
        except Exception:
            pass

    # Build reverse map: movie_id → kobis_movie_cds so we can mark valid ones
    for cd, mid in movie_id_map.items():
        if mid and mid in poster_data:
            valid_cds.add(cd)

    # ── Step 4: Build response (only valid movies, deduplicated by movie_id) ──
    results = []
    seen_movie_ids: set = set()

    for hit in hits:
        src      = hit["_source"]
        cd       = src.get("kobis_movie_cd")
        movie_id = movie_id_map.get(cd)

        # Skip if missing TMDB data or box office data
        if cd not in valid_cds:
            continue

        # Skip duplicate movie_ids — hits are score-sorted so first occurrence wins
        if movie_id is not None:
            if movie_id in seen_movie_ids:
                continue
            seen_movie_ids.add(movie_id)

        poster   = poster_data.get(movie_id, {}) if movie_id else {}

        results.append({
            # Identity
            "movie_id":       movie_id,
            "kobis_movie_cd": cd,

            # Titles — KOBIS first, TMDB fallback
            "title":          src.get("movie_nm") or src.get("tmdb_title") or poster.get("title"),
            "title_en":       src.get("movie_nm_en"),
            "original_title": poster.get("original_title"),

            # Poster (from TMDB via MariaDB)
            "poster_path":    poster.get("poster_path"),

            # People & metadata
            "directors":      src.get("directors") or [],
            "genres":         src.get("genres")    or [],
            "nations":        src.get("nations")   or [],

            # Status
            "prdt_stat_nm":   src.get("prdt_stat_nm"),
            "open_dt":        normalize_open_dt(src.get("open_dt")) or normalize_open_dt(poster.get("release_date")),
            "has_distributor":src.get("has_distributor", False),
            "is_unreleased":  src.get("is_unreleased",  False),
            "distributor_nm": src.get("distributor_nm"),

            # Search score
            "score":          round(hit["_score"], 3),
        })

    return {
        "query":   q,
        "total":   es_result["hits"]["total"]["value"],
        "results": results,
    }
