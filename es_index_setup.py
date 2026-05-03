"""
Elasticsearch Index Setup — films index
========================================
Creates the 'films' index with:
  - nori analyzer for Korean text (titles, director/actor names)
  - standard analyzer for English text
  - keyword fields for exact filtering (genre, nation, distributor status)
  - multi-field mapping for title fields (analyzed + keyword)

Run once before es_sync.py.
Safe to re-run — skips creation if index already exists.
"""

from elasticsearch import Elasticsearch

# ══════════════════════════════════════════════════════════════════
# 0. CONFIGURATION
# ══════════════════════════════════════════════════════════════════

ES_HOST     = "http://localhost:9200"
INDEX_NAME  = "films"

# ══════════════════════════════════════════════════════════════════
# 1. INDEX SETTINGS & MAPPINGS
# ══════════════════════════════════════════════════════════════════

INDEX_BODY = {
    "settings": {
        "number_of_shards":   1,      # single-node setup — no need for more
        "number_of_replicas": 0,      # single-node setup — no replicas
        "analysis": {
            "analyzer": {
                # Standard nori — good for indexing Korean text
                "korean": {
                    "type":             "nori",
                    "decompound_mode":  "mixed",    # keeps both compound and parts
                },
                # nori with user dict for search — slightly more lenient
                "korean_search": {
                    "type":             "nori",
                    "decompound_mode":  "discard",  # splits compounds for search
                },
            }
        }
    },
    "mappings": {
        "properties": {

            # ── Identity ──────────────────────────────────────────
            "kobis_movie_cd": {"type": "keyword"},
            "movie_id":       {"type": "integer"},

            # ── Titles ────────────────────────────────────────────
            # multi-field: text for full-text search, keyword for exact/sort
            "movie_nm": {
                "type":            "text",
                "analyzer":        "korean",
                "search_analyzer": "korean_search",
                "fields": {
                    "keyword": {"type": "keyword"},         # exact match
                    "suggest": {"type": "completion"}       # autocomplete
                }
            },
            "movie_nm_en": {
                "type":     "text",
                "analyzer": "standard",
                "fields": {
                    "keyword": {"type": "keyword"}
                }
            },
            # TMDB localized title — Korean fallback when movie_nm is null
            "tmdb_title": {
                "type":            "text",
                "analyzer":        "korean",
                "search_analyzer": "korean_search",
                "fields": {
                    "keyword": {"type": "keyword"}
                }
            },

            # ── People — stored as arrays ─────────────────────────
            # KOBIS Korean names + TMDB fallback
            "directors": {
                "type":            "text",
                "analyzer":        "korean",
                "search_analyzer": "korean_search",
                "fields": {
                    "keyword": {"type": "keyword"}
                }
            },
            "directors_en": {
                "type":     "text",
                "analyzer": "standard",
                "fields": {
                    "keyword": {"type": "keyword"}
                }
            },
            "actors": {
                "type":            "text",
                "analyzer":        "korean",
                "search_analyzer": "korean_search",
                "fields": {
                    "keyword": {"type": "keyword"}
                }
            },
            "actors_en": {
                "type":     "text",
                "analyzer": "standard",
                "fields": {
                    "keyword": {"type": "keyword"}
                }
            },

            # ── Metadata — keyword for exact filtering ────────────
            "genres":          {"type": "keyword"},
            "nations":         {"type": "keyword"},
            "show_types":      {"type": "keyword"},
            "watch_grade_nm":  {"type": "keyword"},

            # ── Company / distributor ─────────────────────────────
            "distributor_nm": {
                "type":     "text",
                "analyzer": "korean",
                "fields": {
                    "keyword": {"type": "keyword"}
                }
            },
            "producer_nm": {
                "type":     "text",
                "analyzer": "korean",
                "fields": {
                    "keyword": {"type": "keyword"}
                }
            },

            # ── Flags ─────────────────────────────────────────────
            "has_distributor": {"type": "boolean"},
            "is_unreleased":   {"type": "boolean"},

            # ── Dates & status ────────────────────────────────────
            "prdt_stat_nm":    {"type": "keyword"},
            "prdt_year":       {"type": "keyword"},
            "open_dt":         {"type": "keyword"},
        }
    }
}


# ══════════════════════════════════════════════════════════════════
# 2. MAIN
# ══════════════════════════════════════════════════════════════════

def run():
    es = Elasticsearch(
        ES_HOST,
        verify_certs=False,
        ssl_show_warn=False,
    )

    # Verify connection
    if not es.ping():
        print(f"ERROR: Cannot connect to Elasticsearch at {ES_HOST}")
        return

    info = es.info()
    print(f"Connected to Elasticsearch {info['version']['number']}")

    # Check if index already exists
    if es.indices.exists(index=INDEX_NAME):
        print(f"Index '{INDEX_NAME}' already exists — skipping creation.")
        print("To recreate: delete it first with es.indices.delete(index='films')")
        return

    # Create index
    es.indices.create(index=INDEX_NAME, body=INDEX_BODY)
    print(f"Index '{INDEX_NAME}' created successfully.")

    # Verify analyzers
    test = es.indices.analyze(
        index=INDEX_NAME,
        body={"analyzer": "korean", "text": "파묘"}
    )
    tokens = [t["token"] for t in test["tokens"]]
    print(f"nori analyzer test — '파묘' → {tokens}")

    test_en = es.indices.analyze(
        index=INDEX_NAME,
        body={"analyzer": "standard", "text": "Exhuma"}
    )
    tokens_en = [t["token"] for t in test_en["tokens"]]
    print(f"standard analyzer test — 'Exhuma' → {tokens_en}")

    print("\nSetup complete. Run es_sync.py to populate the index.")


if __name__ == "__main__":
    run()
