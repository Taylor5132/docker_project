"""
Elasticsearch Sync — MariaDB → films index
==========================================
Reads from MariaDB and indexes one document per movie into Elasticsearch.

Data priority:
  Titles    : KOBIS movie_nm → TMDB tmdb_title fallback
  Directors : kobis_movie_directors → movies_persons (TMDB) fallback
  Actors    : kobis_movie_actors    → movies_persons (TMDB) fallback
  Genres    : kobis_movie_genres
  Nations   : kobis_movie_nations
  Companies : kobis_movie_companies

Document ID : kobis_movie_cd (stable, unique)
Resume      : Safe to re-run — existing documents are overwritten cleanly
              via index (upsert) operation.
"""

import logging
import mysql.connector
from elasticsearch import Elasticsearch
from elasticsearch.helpers import bulk
from datetime import datetime


# ══════════════════════════════════════════════════════════════════
# 0. CONFIGURATION
# ══════════════════════════════════════════════════════════════════

ES_HOST    = "http://elasticsearch:9200"
INDEX_NAME = "films"

DB_CONFIG = {
    "host":     "mariadb",
    "database": "movie_db",
    "user":     "myself",
    "password": "pass123#",
    "charset":  "utf8mb4",
}

BULK_SIZE = 500     # documents per bulk request


# ══════════════════════════════════════════════════════════════════
# 1. LOGGING
# ══════════════════════════════════════════════════════════════════

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(
            f"es_sync_{datetime.now().strftime('%Y%m%d_%H%M')}.log",
            encoding="utf-8",
        ),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════
# 2. DATABASE QUERIES
# ══════════════════════════════════════════════════════════════════

def get_conn():
    return mysql.connector.connect(**DB_CONFIG)


def load_movies(conn) -> list:
    """Load all movies from kobis_movie_detail with TMDB title fallback."""
    cur = conn.cursor(dictionary=True)
    cur.execute("""
        SELECT
            d.kobis_movie_cd,
            d.movie_id,
            d.movie_nm,
            d.movie_nm_en,
            d.prdt_stat_nm,
            d.prdt_year,
            d.open_dt,
            d.watch_grade_nm,
            d.has_distributor,
            d.is_unreleased,

            -- TMDB title fallback (Korean localized)
            mv.title        AS tmdb_title

        FROM kobis_movie_detail d
        LEFT JOIN movie_id_mapping m ON d.kobis_movie_cd = m.kobis_movie_cd
        LEFT JOIN movies mv          ON m.movie_id = mv.movie_id
        WHERE d.prdt_stat_nm != 'fetch_failed'
          AND d.kobis_movie_cd IS NOT NULL
        ORDER BY d.kobis_movie_cd
    -- Note: distributor_nm and producer_nm are now derived from kobis_movie_companies
    -- via load_child_data() → companies dict → build_document()
    """)
    rows = cur.fetchall()
    cur.close()
    log.info(f"Loaded {len(rows):,} movies from kobis_movie_detail.")
    return rows


def load_child_data(conn) -> dict:
    """
    Load all normalized child table data into memory as dicts keyed by kobis_movie_cd.
    More efficient than N+1 queries per movie.
    """
    cur = conn.cursor(dictionary=True)
    data = {
        "genres":       {},
        "nations":      {},
        "directors":    {},
        "directors_en": {},
        "actors":       {},
        "actors_en":    {},
        "show_types":   {},
        "companies":    {},   # kobis_movie_cd → list of {company_nm, company_part_cd}
    }

    # Genres
    cur.execute("SELECT kobis_movie_cd, genre_nm FROM kobis_movie_genres")
    for r in cur.fetchall():
        data["genres"].setdefault(r["kobis_movie_cd"], []).append(r["genre_nm"])

    # Nations
    cur.execute("SELECT kobis_movie_cd, nation_nm FROM kobis_movie_nations")
    for r in cur.fetchall():
        data["nations"].setdefault(r["kobis_movie_cd"], []).append(r["nation_nm"])

    # Directors (Korean + English)
    cur.execute("""
        SELECT kobis_movie_cd, people_nm, people_nm_en
        FROM kobis_movie_directors
    """)
    for r in cur.fetchall():
        cd = r["kobis_movie_cd"]
        if r["people_nm"]:
            data["directors"].setdefault(cd, []).append(r["people_nm"])
        if r["people_nm_en"]:
            data["directors_en"].setdefault(cd, []).append(r["people_nm_en"])

    # Actors (Korean + English, top billed order)
    cur.execute("""
        SELECT kobis_movie_cd, people_nm, people_nm_en
        FROM kobis_movie_actors
        ORDER BY kobis_movie_cd, billing_order
    """)
    for r in cur.fetchall():
        cd = r["kobis_movie_cd"]
        if r["people_nm"]:
            data["actors"].setdefault(cd, []).append(r["people_nm"])
        if r["people_nm_en"]:
            data["actors_en"].setdefault(cd, []).append(r["people_nm_en"])

    # Show types
    cur.execute("SELECT kobis_movie_cd, show_type_nm FROM kobis_movie_show_types")
    for r in cur.fetchall():
        if r["show_type_nm"]:
            data["show_types"].setdefault(r["kobis_movie_cd"], []).append(r["show_type_nm"])

    # Companies — used to derive distributor_nm and producer_nm in build_document()
    cur.execute("""
        SELECT kobis_movie_cd, company_nm, company_part_cd
        FROM kobis_movie_companies
        WHERE company_nm IS NOT NULL AND company_nm != ''
          AND company_part_cd IN ('1', '2', '3')
    """)
    for r in cur.fetchall():
        data["companies"].setdefault(r["kobis_movie_cd"], []).append({
            "company_nm":    r["company_nm"],
            "company_part_cd": r["company_part_cd"],
        })

    cur.close()
    log.info("Loaded all child table data into memory.")
    return data


def load_tmdb_people(conn) -> dict:
    """
    Load TMDB directors and actors as fallback for movies with no KOBIS people data.
    Returns dict keyed by movie_id → {directors: [], actors: []}
    """
    cur = conn.cursor(dictionary=True)
    tmdb = {}

    # TMDB directors
    cur.execute("""
        SELECT mp.movie_id, p.person_name
        FROM movies_persons mp
        JOIN persons p ON mp.person_id = p.person_id
        WHERE mp.staff_role = 'Director'
        ORDER BY mp.movie_id, mp.billing_order
    """)
    for r in cur.fetchall():
        tmdb.setdefault(r["movie_id"], {"directors": [], "actors": []})
        tmdb[r["movie_id"]]["directors"].append(r["person_name"])

    # TMDB actors
    cur.execute("""
        SELECT mp.movie_id, p.person_name
        FROM movies_persons mp
        JOIN persons p ON mp.person_id = p.person_id
        WHERE mp.staff_role = 'Actor'
        ORDER BY mp.movie_id, mp.billing_order
        LIMIT 10
    """)
    for r in cur.fetchall():
        tmdb.setdefault(r["movie_id"], {"directors": [], "actors": []})
        tmdb[r["movie_id"]]["actors"].append(r["person_name"])

    cur.close()
    log.info("Loaded TMDB people data as fallback.")
    return tmdb


# ══════════════════════════════════════════════════════════════════
# 3. DOCUMENT BUILDER
# ══════════════════════════════════════════════════════════════════

def _clean_open_dt(raw) -> str | None:
    """Store None for unknown KOBIS date markers; keep valid YYYYMMDD strings as-is."""
    if not raw:
        return None
    s = str(raw).strip()
    if not s or s in ('0', '00000000'):
        return None
    return s


def build_document(movie: dict, child: dict, tmdb: dict) -> dict:
    """
    Build one Elasticsearch document for a movie.
    KOBIS data takes priority. TMDB is fallback for people fields.
    """
    cd       = movie["kobis_movie_cd"]
    movie_id = movie.get("movie_id")

    # Derive distributor/producer from normalized companies table
    companies      = child["companies"].get(cd, [])
    distributor_nm = next((c["company_nm"] for c in companies if c["company_part_cd"] == "2"), None)
    producer_nm    = next((c["company_nm"] for c in companies if c["company_part_cd"] == "1"), None)

    # Directors — KOBIS first, TMDB fallback
    directors    = child["directors"].get(cd, [])
    directors_en = child["directors_en"].get(cd, [])
    if not directors and movie_id and movie_id in tmdb:
        directors = tmdb[movie_id]["directors"]

    # Actors — KOBIS first, TMDB fallback
    actors    = child["actors"].get(cd, [])
    actors_en = child["actors_en"].get(cd, [])
    if not actors and movie_id and movie_id in tmdb:
        actors = tmdb[movie_id]["actors"]

    return {
        "_index": INDEX_NAME,
        "_id":    cd,           # stable document ID — re-indexing overwrites cleanly
        "_source": {
            "kobis_movie_cd":  cd,
            "movie_id":        movie_id,

            # Titles
            "movie_nm":        movie.get("movie_nm"),
            "movie_nm_en":     movie.get("movie_nm_en") or None,
            "tmdb_title":      movie.get("tmdb_title")  or None,

            # People
            "directors":       directors    or None,
            "directors_en":    directors_en or None,
            "actors":          actors        or None,
            "actors_en":       actors_en     or None,

            # Metadata
            "genres":          child["genres"].get(cd)     or None,
            "nations":         child["nations"].get(cd)    or None,
            "show_types":      child["show_types"].get(cd) or None,
            "watch_grade_nm":  movie.get("watch_grade_nm") or None,

            # Company — derived from kobis_movie_companies via child["companies"]
            "distributor_nm":  distributor_nm,
            "producer_nm":     producer_nm,

            # Flags
            "has_distributor": bool(movie.get("has_distributor")),
            "is_unreleased":   bool(movie.get("is_unreleased")),

            # Status & dates
            "prdt_stat_nm":    movie.get("prdt_stat_nm") or None,
            "prdt_year":       movie.get("prdt_year")    or None,
            # Normalize open_dt — store None for unknown markers ("0", "00000000", "")
            # so the frontend never receives a bad date string from the index.
            "open_dt":         _clean_open_dt(movie.get("open_dt")),
        }
    }


# ══════════════════════════════════════════════════════════════════
# 4. MAIN
# ══════════════════════════════════════════════════════════════════

def run():
    log.info("=" * 62)
    log.info("Elasticsearch Sync — MariaDB → films index")
    log.info("=" * 62)

    # ── Connect ───────────────────────────────────────────────────
    es = Elasticsearch(
        ES_HOST,
        verify_certs=False,
        ssl_show_warn=False,
    )
    if not es.ping():
        log.error(f"Cannot connect to Elasticsearch at {ES_HOST}")
        return

    if not es.indices.exists(index=INDEX_NAME):
        log.error(f"Index '{INDEX_NAME}' does not exist. Run es_index_setup.py first.")
        return

    conn = get_conn()

    # ── Load data ─────────────────────────────────────────────────
    movies    = load_movies(conn)
    child     = load_child_data(conn)
    tmdb      = load_tmdb_people(conn)
    conn.close()

    total = len(movies)
    if not total:
        log.info("No movies to index.")
        return

    # ── Build and bulk index ──────────────────────────────────────
    log.info(f"Indexing {total:,} documents in batches of {BULK_SIZE}...")

    success_total = errors_total = 0

    for batch_start in range(0, total, BULK_SIZE):
        batch   = movies[batch_start: batch_start + BULK_SIZE]
        actions = [build_document(m, child, tmdb) for m in batch]

        success, errors = bulk(es, actions, raise_on_error=False)
        success_total  += success
        errors_total   += len(errors) if isinstance(errors, list) else 0

        batch_end = min(batch_start + BULK_SIZE, total)
        log.info(
            f"  [{batch_end:>6}/{total}]  "
            f"indexed={success_total:,}  errors={errors_total}"
        )

    # ── Final summary ──────────────────────────────────────────────
    log.info("=" * 62)
    log.info("SYNC COMPLETE")
    log.info(f"  Total     : {total:,}")
    log.info(f"  Indexed   : {success_total:,}")
    log.info(f"  Errors    : {errors_total:,}")
    log.info("=" * 62)

    # ── Verify index count ─────────────────────────────────────────
    es.indices.refresh(index=INDEX_NAME)
    count = es.count(index=INDEX_NAME)["count"]
    log.info(f"  Documents in index : {count:,}")

    # ── Quick search test ──────────────────────────────────────────
    test = es.search(index=INDEX_NAME, body={
        "query": {
            "multi_match": {
                "query":     "파묘",
                "fields":    ["movie_nm", "tmdb_title"],
                "fuzziness": "AUTO"
            }
        },
        "size": 3
    })
    hits = test["hits"]["hits"]
    log.info(f"\nSearch test — '파묘':")
    for h in hits:
        src = h["_source"]
        log.info(
            f"  [{h['_score']:.2f}]  "
            f"{src.get('movie_nm') or src.get('tmdb_title')}  "
            f"({src.get('prdt_year')})"
        )


if __name__ == "__main__":
    run()
