"""
Analytics Router — Box Office Curves + Comparables Engine
==========================================================
Endpoints:
  GET /movies/{movie_id}/boxoffice    — weekly curve for a single film
  GET /movies/{movie_id}/comparables  — comparable films + projection range

Data source: kobis_daily_boxoffice (daily top-10 records)
  Daily rows are aggregated into Mon–Sun weekly buckets in Python.
  Weekly data is intentionally NOT used — it was found to contain
  corrupted / incomplete records.

Aggregation:
  audi_cnt  : SUM of daily audience per Mon–Sun week
  scrn_cnt  : MAX of daily screen count per week (peak)
  audi_acc  : MAX of daily cumulative audience per week (last known)
  rank      : MIN of daily rank per week (best chart position)

Re-release handling:
  - Gap truncation   : if gap > 8 weeks between consecutive daily records,
                       the film re-appeared after a long absence; keep only
                       the first continuous run.
  - Re-release flag  : if the earliest daily record is > 180 days after the
                       film's open_dt, the entire run we have is a re-release.
                       is_rerelease=True is returned so the UI can annotate it.
"""

from fastapi import APIRouter, HTTPException
from sqlalchemy import text
from typing import List, Optional, Dict, Any
import database
import statistics
from datetime import datetime, timedelta

router = APIRouter()


# ══════════════════════════════════════════════════════════════════════
# Helper functions
# ══════════════════════════════════════════════════════════════════════

def nation_tier_from_kobis(nations: List[str]) -> Optional[str]:
    """Map KOBIS nation names to 3-tier system."""
    if not nations:
        return None
    for n in nations:
        if n and '한국' in n:
            return '한국'
    for n in nations:
        if n and '미국' in n:
            return '미국'
    if any(n for n in nations if n):
        return '기타외국'
    return None


def nation_tier_from_language(language_id: Optional[str]) -> Optional[str]:
    """Map TMDB language_id to 3-tier nation system."""
    if not language_id:
        return None
    if language_id == 'ko':
        return '한국'
    if language_id == 'en':
        return '미국'
    return '기타외국'


def scale_tier(peak_screens: Optional[int]) -> Optional[str]:
    """Bucket peak screen count into release scale tier."""
    if not peak_screens:
        return None
    if peak_screens >= 1000:
        return 'large'
    if peak_screens >= 300:
        return 'mid'
    return 'limited'


def release_season(date_str: Optional[str]) -> str:
    """Return Korean theatrical season from a date string."""
    if not date_str:
        return 'unknown'
    try:
        dt = datetime.strptime(str(date_str)[:10], '%Y-%m-%d')
        m = dt.month
        if m in (9, 10):
            return 'chuseok'     # 추석 연휴 window
        if m in (7, 8):
            return 'summer'      # 여름 방학
        if m in (12, 1):
            return 'winter'      # 겨울 방학 + 설날
        return 'off_peak'
    except Exception:
        return 'unknown'


def score_candidate(
    candidate: Dict[str, Any],
    target_genres: List[str],
    target_season: str,
    current_year: int,
) -> int:
    """
    Score a candidate comparable film.
    Higher = better match.
    Scale and nation are hard filters applied before scoring.
    """
    score = 0

    # Recency (up to +5 points — same year = +5, 4 years ago = +1)
    try:
        release_year = int(str(candidate.get('release_date') or '')[:4])
        years_ago = current_year - release_year
        score += max(0, 5 - years_ago)
    except (ValueError, TypeError):
        pass

    # Genre overlap (+3 per shared genre)
    cand_genres = candidate.get('genres') or []
    overlap = len(set(target_genres) & set(cand_genres))
    score += overlap * 3

    # Season match (+2 if same Korean theatrical season)
    if target_season not in ('unknown',) and candidate.get('season') == target_season:
        score += 2

    return score


def compute_metrics(curve: List[Dict]) -> Dict[str, Any]:
    """
    Derive key performance metrics from a weekly box office curve.
    Curve must already have 'week_number' assigned.
    """
    if not curve:
        return {}

    sorted_curve = sorted(curve, key=lambda x: x.get('week_number', 0))

    opening_week   = sorted_curve[0].get('audi_cnt')
    total_audience = max(
        (r['audi_acc'] for r in sorted_curve if r.get('audi_acc')),
        default=None
    )
    peak_screens = max(
        (r['scrn_cnt'] for r in sorted_curve if r.get('scrn_cnt')),
        default=None
    )

    # Multiplier = total / opening (word-of-mouth indicator)
    multiplier = None
    if opening_week and total_audience and opening_week > 0:
        multiplier = round(total_audience / opening_week, 2)

    # Week-2 drop rate (key signal for legs vs front-loaded)
    # Limited→wide releases show w2 >> w1, producing nonsensical negative values
    # (e.g. -1534%).  We treat any audience *increase* week-over-week as a
    # limited expansion and mark the metric as unavailable (None).
    week2_drop_rate = None
    if len(sorted_curve) >= 2:
        w1 = sorted_curve[0].get('audi_cnt') or 0
        w2 = sorted_curve[1].get('audi_cnt') or 0
        if w1 > 0:
            raw_rate = (w1 - w2) / w1
            # Only store when film actually declined (drop rate ≥ 0).
            # A negative rate means week-2 audience was larger → limited→wide
            # expansion; the metric is meaningless in that context.
            if raw_rate >= 0:
                week2_drop_rate = round(raw_rate, 3)

    # Screen efficiency = total audience / peak screens
    screen_efficiency = None
    if total_audience and peak_screens and peak_screens > 0:
        screen_efficiency = round(total_audience / peak_screens)

    return {
        'opening_week_audience': opening_week,
        'total_audience':        total_audience,
        'multiplier':            multiplier,
        'week2_drop_rate':       week2_drop_rate,
        'peak_screens':          peak_screens,
        'screen_efficiency':     screen_efficiency,
        'weeks_in_top10':        len(sorted_curve),
    }


def compute_projection(metrics_list: List[Dict]) -> Dict[str, Any]:
    """
    Return floor / median / ceiling across a set of comparable metrics.
    Ignores None values per metric.

    Outlier guards:
    - multiplier > 10  : likely a limited-release with tiny opening week —
                         excluded so projections aren't skewed.
    - week2_drop_rate  : already None for limited→wide films (set in
                         compute_metrics), so naturally excluded here.
    """
    keys = [
        'opening_week_audience', 'total_audience',
        'multiplier',            'week2_drop_rate',
        'peak_screens',          'screen_efficiency',
    ]
    projection = {}
    for key in keys:
        raw_values = [m[key] for m in metrics_list if m.get(key) is not None]

        # Drop outlier multipliers caused by tiny limited-release openings
        if key == 'multiplier':
            raw_values = [v for v in raw_values if v <= 10]

        values = sorted(raw_values)
        if not values:
            projection[key] = None
            continue
        projection[key] = {
            'floor':   values[0],
            'median':  statistics.median(values),
            'ceiling': values[-1],
        }
    return projection


def compute_decay_projection(
    comp_curves: List[List[Dict]],
    target_opening: Optional[float] = None,
    max_weeks: int = 8,
) -> Dict[str, Any]:
    """
    Build a week-by-week projection from comparable films' decay patterns.

    For each comparable, normalise every week's audience by week 1
    (ratio = audi_cnt_week_N / audi_cnt_week_1).  Then aggregate
    floor / median / ceiling of those ratios across all comps per week.

    Week 2 ratio is directly related to drop rate:
      ratio_week2 = 1 - week2_drop_rate

    If target_opening is provided (the target film already has box office data),
    multiply the ratios by that value to get concrete projected audience bands.

    Returns:
      {
        "decay_ratios": [
          {"week": 1, "floor": 1.0, "median": 1.0, "ceiling": 1.0, "sample_size": N},
          {"week": 2, "floor": 0.28, "median": 0.52, "ceiling": 0.72, "sample_size": N},
          ...
        ],
        "projected_audience": [      # None when target_opening is unknown
          {"week": 1, "floor": ..., "median": ..., "ceiling": ...},
          ...
        ]
      }
    """
    week_ratios: Dict[int, List[float]] = {}

    for curve in comp_curves:
        if not curve:
            continue
        sorted_curve = sorted(curve, key=lambda x: x.get('week_number', 0))
        week1_aud = sorted_curve[0].get('audi_cnt') if sorted_curve else None
        if not week1_aud or week1_aud <= 0:
            continue

        for w in sorted_curve:
            wn  = w.get('week_number')
            aud = w.get('audi_cnt')
            if wn is None or aud is None or wn > max_weeks:
                continue
            week_ratios.setdefault(wn, []).append(aud / week1_aud)

    if not week_ratios:
        return {'decay_ratios': [], 'projected_audience': None}

    decay_ratios = []
    for week_num in sorted(week_ratios.keys()):
        values = sorted(week_ratios[week_num])
        if not values:
            continue
        decay_ratios.append({
            'week':        week_num,
            'floor':       round(values[0], 3),
            'median':      round(statistics.median(values), 3),
            'ceiling':     round(values[-1], 3),
            'sample_size': len(values),
        })

    projected_audience = None
    if target_opening and target_opening > 0:
        projected_audience = [
            {
                'week':    r['week'],
                'floor':   round(r['floor']   * target_opening),
                'median':  round(r['median']  * target_opening),
                'ceiling': round(r['ceiling'] * target_opening),
            }
            for r in decay_ratios
        ]

    return {
        'decay_ratios':      decay_ratios,
        'projected_audience': projected_audience,
    }


def build_placeholders(items: list, prefix: str = 'p') -> tuple:
    """
    Build SQLAlchemy named placeholders for an IN clause.
    Returns a dummy never-matching placeholder when items is empty so that
    callers never produce the invalid SQL  'IN ()'.
    """
    if not items:
        # '__empty__' will never match a real kobis_movie_cd — safe sentinel
        return f':{prefix}_empty', {f'{prefix}_empty': '__empty__'}
    placeholders = ', '.join([f':{prefix}{i}' for i in range(len(items))])
    params = {f'{prefix}{i}': v for i, v in enumerate(items)}
    return placeholders, params


def truncate_rerelease(rows: list, gap_weeks: int = 8,
                        date_key: str = 'week_start_dt') -> tuple:
    """
    Detect and remove re-release contamination from a box office row list.

    If the gap between two consecutive entries exceeds gap_weeks (default 8 =
    56 days), the film reappeared after a long absence.  Keep only the first
    continuous run and discard everything from the gap onward.

    Works on both weekly rows (date_key='week_start_dt') and daily rows
    (date_key='target_dt').  All dates must be YYYYMMDD strings.

    Returns: (truncated_rows, was_truncated)
    """
    if len(rows) < 2:
        return list(rows), False

    gap_threshold_days = gap_weeks * 7
    result = [rows[0]]

    for prev, curr in zip(rows, rows[1:]):
        try:
            prev_dt = datetime.strptime(str(prev[date_key])[:8], '%Y%m%d')
            curr_dt = datetime.strptime(str(curr[date_key])[:8], '%Y%m%d')
            delta = (curr_dt - prev_dt).days
        except Exception:
            result.append(curr)
            continue

        if delta > gap_threshold_days:
            return result, True

        result.append(curr)

    return result, False


def build_weekly_from_daily(daily_rows: list) -> list:
    """
    Aggregate daily box office rows into ISO Mon–Sun weekly buckets.

    Each input row must have: target_dt (YYYYMMDD), audi_cnt, scrn_cnt,
    show_cnt, audi_acc, rank.

    Returns a list of weekly dicts sorted by week_start_dt:
      week_start_dt : YYYYMMDD of the Monday that starts the week
      audi_cnt      : SUM of daily audience (total for the week)
      scrn_cnt      : MAX of daily screen count (peak screens that week)
      show_cnt      : SUM of daily showings (total screenings that week)
      audi_acc      : MAX of daily cumulative audience (latest known figure)
      rank          : MIN of daily rank (best chart position that week)
    """
    weeks: Dict[str, Dict] = {}

    for row in daily_rows:
        raw_dt = str(row.get('target_dt', ''))[:8]
        try:
            day = datetime.strptime(raw_dt, '%Y%m%d')
        except Exception:
            continue

        # Monday of this week (Python: weekday() 0 = Monday)
        monday = day - timedelta(days=day.weekday())
        week_key = monday.strftime('%Y%m%d')

        if week_key not in weeks:
            weeks[week_key] = {
                'week_start_dt': week_key,
                'audi_cnt':      0,
                'scrn_cnt':      0,
                'show_cnt':      0,
                'audi_acc':      None,
                'rank':          None,
            }

        w = weeks[week_key]
        w['audi_cnt'] += (row.get('audi_cnt') or 0)
        w['scrn_cnt']  = max(w['scrn_cnt'], row.get('scrn_cnt') or 0)
        w['show_cnt'] += (row.get('show_cnt') or 0)

        audi_acc = row.get('audi_acc')
        if audi_acc is not None:
            w['audi_acc'] = max(w['audi_acc'] or 0, audi_acc)

        rank = row.get('rank')
        if rank is not None:
            w['rank'] = min(w['rank'] or 9999, rank)

    result = sorted(weeks.values(), key=lambda x: x['week_start_dt'])

    # Replace zero sentinels with None for cleaner downstream handling
    for w in result:
        if w['audi_cnt'] == 0:
            w['audi_cnt'] = None
        if w['scrn_cnt'] == 0:
            w['scrn_cnt'] = None
        if w['show_cnt'] == 0:
            w['show_cnt'] = None

    return result


def detect_rerelease(earliest_dt_str: str,
                     open_dt_str: Optional[str],
                     gap_days: int = 180) -> bool:
    """
    Return True if the earliest box office record is significantly later than
    the film's open_dt — meaning the data we have is from a re-release run,
    not the original theatrical run.

    Default threshold: 180 days (6 months).
    """
    if not earliest_dt_str or not open_dt_str:
        return False
    try:
        # Normalise open_dt — handle "20040000" style partial KOBIS dates
        s = str(open_dt_str).replace('-', '').replace(' ', '')[:8]
        if len(s) != 8 or not s.isdigit() or s == '00000000':
            return False
        month = s[4:6] if s[4:6] != '00' else '01'
        day   = s[6:8] if s[6:8] != '00' else '01'
        open_date     = datetime.strptime(f"{s[:4]}{month}{day}", '%Y%m%d')
        earliest_date = datetime.strptime(str(earliest_dt_str)[:8], '%Y%m%d')
        return (earliest_date - open_date).days > gap_days
    except Exception:
        return False


# ══════════════════════════════════════════════════════════════════════
# GET /movies/{movie_id}/boxoffice
# ══════════════════════════════════════════════════════════════════════

@router.get('/movies/{movie_id}/boxoffice')
def get_movie_boxoffice(movie_id: int):
    """
    Weekly box office curve for a single film — built from daily data.

    Daily records (kobis_daily_boxoffice) are aggregated into Mon–Sun weekly
    buckets in Python.  Re-release contamination is handled in two ways:
      is_rerelease         : True when the entire dataset appears to be from
                             a re-release (first record > 180 days after open_dt)
      is_rerelease_truncated: True when a mid-dataset gap > 56 days was found
                             and the second run was discarded.
    """
    db = next(database.get_db())
    try:
        # ── 1. Resolve kobis_movie_cd (prefer cd with most daily records) ──
        row = db.execute(
            text("""
                SELECT m.kobis_movie_cd
                FROM movie_id_mapping m
                LEFT JOIN kobis_daily_boxoffice kbo
                       ON m.kobis_movie_cd = kbo.kobis_movie_cd
                WHERE m.movie_id = :mid
                GROUP BY m.kobis_movie_cd
                ORDER BY COUNT(kbo.target_dt) DESC
                LIMIT 1
            """),
            {'mid': movie_id}
        ).mappings().first()

        if not row:
            return {
                'movie_id': movie_id, 'kobis_movie_cd': None,
                'is_rerelease': False, 'is_rerelease_truncated': False,
                'curve': [], 'metrics': {},
            }

        kobis_cd = row['kobis_movie_cd']

        # ── 2. Get open_dt for re-release detection ───────────────
        detail_row = db.execute(
            text("""
                SELECT open_dt FROM kobis_movie_detail
                WHERE kobis_movie_cd = :cd
                  AND open_dt IS NOT NULL
                  AND open_dt NOT IN ('', '0', '00000000')
                LIMIT 1
            """),
            {'cd': kobis_cd}
        ).mappings().first()
        open_dt_str = str(detail_row['open_dt']) if detail_row else None

        # ── 3. Fetch all daily records ────────────────────────────
        raw_rows = db.execute(
            text("""
                SELECT target_dt, audi_cnt, scrn_cnt, show_cnt, audi_acc, rank
                FROM kobis_daily_boxoffice
                WHERE kobis_movie_cd = :cd
                ORDER BY target_dt ASC
            """),
            {'cd': kobis_cd}
        ).mappings().all()

        if not raw_rows:
            return {
                'movie_id': movie_id, 'kobis_movie_cd': kobis_cd,
                'is_rerelease': False, 'is_rerelease_truncated': False,
                'curve': [], 'metrics': {},
            }

        # ── 4. Re-release detection (before any truncation) ───────
        earliest_dt   = str(raw_rows[0]['target_dt'])[:8]
        is_rerelease  = detect_rerelease(earliest_dt, open_dt_str)

        # ── 5. Gap truncation (multi-run contamination) ───────────
        daily_clean, was_truncated = truncate_rerelease(
            list(raw_rows), gap_weeks=8, date_key='target_dt'
        )

        # ── 6. Aggregate daily → weekly buckets ───────────────────
        weekly_buckets = build_weekly_from_daily(daily_clean)

        curve = [
            {
                'week_number':   i,
                'week_start_dt': w['week_start_dt'],
                'audi_cnt':      w['audi_cnt'],
                'scrn_cnt':      w['scrn_cnt'],
                'show_cnt':      w['show_cnt'],
                'audi_acc':      w['audi_acc'],
                'rank':          w['rank'],
            }
            for i, w in enumerate(weekly_buckets, start=1)
        ]

        return {
            'movie_id':               movie_id,
            'kobis_movie_cd':         kobis_cd,
            'is_rerelease':           is_rerelease,
            'is_rerelease_truncated': was_truncated,
            'curve':                  curve,
            'metrics':                compute_metrics(curve),
        }
    finally:
        db.close()


# ══════════════════════════════════════════════════════════════════════
# GET /movies/{movie_id}/comparables
# ══════════════════════════════════════════════════════════════════════

@router.get('/movies/{movie_id}/comparables')
def get_comparables(movie_id: int, size: int = 6):
    """
    Find comparable films and return:
      - Each comparable's weekly curve + performance metrics
      - Projection range (floor / median / ceiling) across the comp set
      - Target film's own metrics (if already released)
      - match_basis: which criteria were used (genre+nation+scale / fallback)

    Selection logic:
      1. Hard filters: nation tier, scale tier, genre overlap, recency (5yr), min 4 weeks data
      2. Fallback: if <4 results, relax genre then nation constraints
      3. Scoring: recency + genre overlap + season match
      4. Return top N by score
    """
    db = next(database.get_db())
    try:
        current_year  = datetime.now().year
        # cutoff in YYYYMMDD to match kobis_daily_boxoffice.target_dt format
        cutoff_date   = (datetime.now() - timedelta(days=5 * 365)).strftime('%Y%m%d')

        # ── 1. Resolve kobis_movie_cd for target ─────────────────
        mapping_row = db.execute(
            text("""
                SELECT m.kobis_movie_cd
                FROM movie_id_mapping m
                LEFT JOIN kobis_daily_boxoffice kbo
                       ON m.kobis_movie_cd = kbo.kobis_movie_cd
                WHERE m.movie_id = :mid
                GROUP BY m.kobis_movie_cd
                ORDER BY COUNT(kbo.target_dt) DESC
                LIMIT 1
            """),
            {'mid': movie_id}
        ).mappings().first()

        target_kobis_cd = mapping_row['kobis_movie_cd'] if mapping_row else None

        # ── 2. Target title ───────────────────────────────────────
        title_row = db.execute(
            text('SELECT title FROM movies WHERE movie_id = :mid'),
            {'mid': movie_id}
        ).mappings().first()
        target_title = title_row['title'] if title_row else None

        # ── 3. Target genres (KOBIS → TMDB fallback) ─────────────
        target_genres: List[str] = []
        if target_kobis_cd:
            rows = db.execute(
                text('SELECT genre_nm FROM kobis_movie_genres WHERE kobis_movie_cd = :cd'),
                {'cd': target_kobis_cd}
            ).mappings().all()
            target_genres = [r['genre_nm'] for r in rows if r['genre_nm']]

        if not target_genres:
            rows = db.execute(
                text("""
                    SELECT g.genre_name
                    FROM movies_genres mg
                    JOIN genres g ON mg.genre_id = g.genre_id
                    WHERE mg.movie_id = :mid
                """),
                {'mid': movie_id}
            ).mappings().all()
            target_genres = [r['genre_name'] for r in rows if r['genre_name']]

        # ── 4. Target nation tier (KOBIS → TMDB fallback) ─────────
        target_nation: Optional[str] = None
        if target_kobis_cd:
            rows = db.execute(
                text('SELECT nation_nm FROM kobis_movie_nations WHERE kobis_movie_cd = :cd'),
                {'cd': target_kobis_cd}
            ).mappings().all()
            target_nation = nation_tier_from_kobis([r['nation_nm'] for r in rows])

        if not target_nation:
            lang_row = db.execute(
                text('SELECT language_id FROM movies WHERE movie_id = :mid'),
                {'mid': movie_id}
            ).mappings().first()
            if lang_row:
                target_nation = nation_tier_from_language(lang_row['language_id'])

        # ── 5. Target scale tier ──────────────────────────────────
        target_scale: Optional[str] = None
        if target_kobis_cd:
            scale_row = db.execute(
                text("""
                    SELECT MAX(scrn_cnt) AS peak_screens
                    FROM kobis_daily_boxoffice
                    WHERE kobis_movie_cd = :cd
                """),
                {'cd': target_kobis_cd}
            ).mappings().first()
            if scale_row and scale_row['peak_screens']:
                target_scale = scale_tier(scale_row['peak_screens'])

        # ── 6. Target release date → season ──────────────────────
        target_release_date: Optional[str] = None
        if target_kobis_cd:
            date_row = db.execute(
                text("""
                    SELECT open_dt FROM kobis_movie_detail
                    WHERE kobis_movie_cd = :cd
                      AND open_dt IS NOT NULL AND open_dt != '0'
                    LIMIT 1
                """),
                {'cd': target_kobis_cd}
            ).mappings().first()
            if date_row:
                target_release_date = str(date_row['open_dt'])

        if not target_release_date:
            date_row = db.execute(
                text('SELECT release_date FROM movies WHERE movie_id = :mid'),
                {'mid': movie_id}
            ).mappings().first()
            if date_row and date_row['release_date']:
                target_release_date = str(date_row['release_date'])

        target_season = release_season(target_release_date)

        # ── 7. Collection members (always included, bypass all filters) ──
        collection_comps: List[Dict] = []
        collection_name: Optional[str] = None
        collection_kobis_cds: set = set()   # excluded from regular pool later

        coll_row = db.execute(
            text("""
                SELECT mv.collection_id, c.collection_name
                FROM movies mv
                LEFT JOIN collections c ON mv.collection_id = c.collection_id
                WHERE mv.movie_id = :mid AND mv.collection_id IS NOT NULL
            """),
            {'mid': movie_id}
        ).mappings().first()

        if coll_row:
            collection_name = coll_row['collection_name']

            # Other movies in the same collection
            coll_movies = db.execute(
                text("""
                    SELECT movie_id, title, release_date
                    FROM movies
                    WHERE collection_id = :cid AND movie_id != :mid
                    ORDER BY release_date ASC
                """),
                {'cid': coll_row['collection_id'], 'mid': movie_id}
            ).mappings().all()

            for cm in coll_movies:
                cm_mid = cm['movie_id']

                # Get kobis_movie_cd with the most daily box office data
                cm_mapping = db.execute(
                    text("""
                        SELECT m.kobis_movie_cd
                        FROM movie_id_mapping m
                        LEFT JOIN kobis_daily_boxoffice kbo
                               ON m.kobis_movie_cd = kbo.kobis_movie_cd
                        WHERE m.movie_id = :mid
                        GROUP BY m.kobis_movie_cd
                        ORDER BY COUNT(kbo.target_dt) DESC
                        LIMIT 1
                    """),
                    {'mid': cm_mid}
                ).mappings().first()

                if not cm_mapping:
                    continue

                cm_cd = cm_mapping['kobis_movie_cd']
                collection_kobis_cds.add(cm_cd)

                # Fetch daily records, truncate, aggregate to weekly
                cm_daily_rows = db.execute(
                    text("""
                        SELECT target_dt, audi_cnt, scrn_cnt, show_cnt, audi_acc, rank
                        FROM kobis_daily_boxoffice
                        WHERE kobis_movie_cd = :cd
                        ORDER BY target_dt ASC
                    """),
                    {'cd': cm_cd}
                ).mappings().all()

                if not cm_daily_rows:
                    continue   # collection member has no box office data — skip

                cm_clean, _ = truncate_rerelease(
                    list(cm_daily_rows), gap_weeks=8, date_key='target_dt'
                )
                cm_weekly = build_weekly_from_daily(cm_clean)
                cm_curve = [
                    {
                        'week_number':   i,
                        'week_start_dt': w['week_start_dt'],
                        'audi_cnt':      w['audi_cnt'],
                        'scrn_cnt':      w['scrn_cnt'],
                        'show_cnt':      w['show_cnt'],
                        'audi_acc':      w['audi_acc'],
                        'rank':          w['rank'],
                    }
                    for i, w in enumerate(cm_weekly, start=1)
                ]

                # Genres from TMDB (quickest path for collection members)
                cm_genre_rows = db.execute(
                    text("""
                        SELECT g.genre_name
                        FROM movies_genres mg
                        JOIN genres g ON mg.genre_id = g.genre_id
                        WHERE mg.movie_id = :mid
                    """),
                    {'mid': cm_mid}
                ).mappings().all()
                cm_genres = [r['genre_name'] for r in cm_genre_rows if r['genre_name']]

                collection_comps.append({
                    'movie_id':       cm_mid,
                    'kobis_movie_cd': cm_cd,
                    'title':          (cm['title'] or '').strip() or '제목 미확인',
                    'release_date':   str(cm['release_date']) if cm['release_date'] else None,
                    'genres':         cm_genres,
                    'nation':         target_nation,
                    'match_score':    9999,
                    'is_collection':  True,
                    'metrics':        compute_metrics(cm_curve),
                    'weekly_curve':   cm_curve,
                })

        # ── 8. Candidate pool: ≥7 daily records, last 5 years ────
        # (7 days ≈ 1 full week of top-10 presence; filters trivial releases)
        exclude_cd = target_kobis_cd or ''
        candidates = db.execute(
            text("""
                SELECT
                    kobis_movie_cd,
                    COUNT(DISTINCT target_dt) AS week_count,
                    MAX(scrn_cnt)             AS peak_screens,
                    MAX(audi_acc)             AS total_audience
                FROM kobis_daily_boxoffice
                WHERE target_dt >= :cutoff
                  AND kobis_movie_cd != :exclude
                GROUP BY kobis_movie_cd
                HAVING week_count >= 7
            """),
            {'cutoff': cutoff_date, 'exclude': exclude_cd}
        ).mappings().all()

        if not candidates:
            return {
                'movie_id':       movie_id,
                'title':          target_title,
                'match_basis':    'insufficient data',
                'target_metrics': None,
                'comparables':    [],
                'projection':     None,
            }

        # Exclude the target film AND collection members already handled above
        candidates = [
            r for r in candidates
            if r['kobis_movie_cd'] not in collection_kobis_cds
        ]

        candidate_cds = [r['kobis_movie_cd'] for r in candidates]
        ph, pp = build_placeholders(candidate_cds, 'c')

        # ── 8. Bulk: KOBIS genres for all candidates ──────────────
        kobis_genre_rows = db.execute(
            text(f'SELECT kobis_movie_cd, genre_nm FROM kobis_movie_genres WHERE kobis_movie_cd IN ({ph})'),
            pp
        ).mappings().all()

        kobis_genres_map: Dict[str, List[str]] = {}
        for r in kobis_genre_rows:
            kobis_genres_map.setdefault(r['kobis_movie_cd'], []).append(r['genre_nm'])

        # ── 9. TMDB genre fallback for candidates missing KOBIS genre
        missing_genre_cds = [cd for cd in candidate_cds if not kobis_genres_map.get(cd)]
        tmdb_genres_map: Dict[str, List[str]] = {}

        if missing_genre_cds:
            ph2, pp2 = build_placeholders(missing_genre_cds, 'g')
            tmdb_genre_rows = db.execute(
                text(f"""
                    SELECT mim.kobis_movie_cd, g.genre_name
                    FROM movie_id_mapping mim
                    JOIN movies_genres mg ON mim.movie_id = mg.movie_id
                    JOIN genres g ON mg.genre_id = g.genre_id
                    WHERE mim.kobis_movie_cd IN ({ph2})
                      AND mim.match_method NOT LIKE '%no_match%'
                """),
                pp2
            ).mappings().all()
            for r in tmdb_genre_rows:
                tmdb_genres_map.setdefault(r['kobis_movie_cd'], []).append(r['genre_name'])

        # ── 10. Bulk: KOBIS nations for all candidates ────────────
        kobis_nation_rows = db.execute(
            text(f'SELECT kobis_movie_cd, nation_nm FROM kobis_movie_nations WHERE kobis_movie_cd IN ({ph})'),
            pp
        ).mappings().all()

        kobis_nations_map: Dict[str, List[str]] = {}
        for r in kobis_nation_rows:
            kobis_nations_map.setdefault(r['kobis_movie_cd'], []).append(r['nation_nm'])

        # ── 11. TMDB language fallback for candidates missing KOBIS nation
        missing_nation_cds = [cd for cd in candidate_cds if not kobis_nations_map.get(cd)]
        tmdb_nations_map: Dict[str, Optional[str]] = {}

        if missing_nation_cds:
            ph3, pp3 = build_placeholders(missing_nation_cds, 'n')
            tmdb_nation_rows = db.execute(
                text(f"""
                    SELECT mim.kobis_movie_cd, mv.language_id
                    FROM movie_id_mapping mim
                    JOIN movies mv ON mim.movie_id = mv.movie_id
                    WHERE mim.kobis_movie_cd IN ({ph3})
                      AND mim.match_method NOT LIKE '%no_match%'
                """),
                pp3
            ).mappings().all()
            for r in tmdb_nation_rows:
                tmdb_nations_map[r['kobis_movie_cd']] = nation_tier_from_language(r['language_id'])

        # ── 12. Bulk: KOBIS titles + open_dt ─────────────────────
        kobis_detail_rows = db.execute(
            text(f"""
                SELECT kobis_movie_cd, movie_nm, open_dt
                FROM kobis_movie_detail
                WHERE kobis_movie_cd IN ({ph})
            """),
            pp
        ).mappings().all()

        kobis_detail_map: Dict[str, Dict] = {}
        for r in kobis_detail_rows:
            open_dt = str(r['open_dt']) if r['open_dt'] and str(r['open_dt']) != '0' else None
            kobis_detail_map[r['kobis_movie_cd']] = {
                'title':        r['movie_nm'],
                'release_date': open_dt,
            }

        # ── 13. Bulk: TMDB title + release_date + language_id ─────
        tmdb_info_rows = db.execute(
            text(f"""
                SELECT mim.kobis_movie_cd, mv.title, mv.release_date, mv.language_id
                FROM movie_id_mapping mim
                JOIN movies mv ON mim.movie_id = mv.movie_id
                WHERE mim.kobis_movie_cd IN ({ph})
                  AND mim.match_method NOT LIKE '%no_match%'
            """),
            pp
        ).mappings().all()

        tmdb_info_map: Dict[str, Dict] = {}
        for r in tmdb_info_rows:
            tmdb_info_map[r['kobis_movie_cd']] = {
                'title':        r['title'],
                'release_date': str(r['release_date']) if r['release_date'] else None,
                'language_id':  r['language_id'],
            }

        # ── 14. Bulk: movie_id for candidates ─────────────────────
        mid_rows = db.execute(
            text(f"""
                SELECT kobis_movie_cd, movie_id
                FROM movie_id_mapping
                WHERE kobis_movie_cd IN ({ph})
                  AND movie_id IS NOT NULL
                  AND match_method NOT LIKE '%no_match%'
            """),
            pp
        ).mappings().all()
        cd_to_movie_id: Dict[str, int] = {r['kobis_movie_cd']: r['movie_id'] for r in mid_rows}

        # ── 15. Build enriched candidate objects ──────────────────
        def enrich(cand_row) -> Dict:
            cd = cand_row['kobis_movie_cd']
            kobis_info = kobis_detail_map.get(cd, {})
            tmdb_info  = tmdb_info_map.get(cd, {})

            genres = kobis_genres_map.get(cd) or tmdb_genres_map.get(cd) or []
            genres = [g for g in genres if g]

            kobis_nat = kobis_nations_map.get(cd)
            nation = (nation_tier_from_kobis(kobis_nat) if kobis_nat
                      else tmdb_nations_map.get(cd))

            release_date = kobis_info.get('release_date') or tmdb_info.get('release_date')

            # Title resolution: KOBIS movie_nm → TMDB movies.title → None
            # Strip whitespace to guard against DB rows that are ' ' instead of NULL.
            # If neither source has a title we return None so the caller can
            # exclude this film — a nameless comparable is useless to an analyst.
            kobis_title = (kobis_info.get('title') or '').strip()
            tmdb_title  = (tmdb_info.get('title') or '').strip()
            title = kobis_title or tmdb_title or None

            return {
                'kobis_movie_cd': cd,
                'movie_id':       cd_to_movie_id.get(cd),
                'title':          title,
                'release_date':   release_date,
                'season':         release_season(release_date),
                'genres':         genres,
                'nation':         nation,
                'peak_screens':   cand_row['peak_screens'],
                'total_audience': cand_row['total_audience'],
                'week_count':     cand_row['week_count'],
            }

        enriched_candidates = [enrich(c) for c in candidates]

        # Drop films whose title couldn't be resolved from any source.
        # Showing a raw kobis_movie_cd as a comparable title is meaningless.
        enriched_candidates = [c for c in enriched_candidates if c['title']]

        # ── 16. Filter + score (full criteria) ───────────────────
        def passes_full(c: Dict) -> bool:
            # Nation: hard filter if both have data
            if target_nation and c['nation'] and target_nation != c['nation']:
                return False
            # Scale: hard filter if both have data
            if target_scale and c['peak_screens']:
                if scale_tier(c['peak_screens']) != target_scale:
                    return False
            # Genre: require ≥1 overlap if both have genre data
            if target_genres and c['genres']:
                if not (set(target_genres) & set(c['genres'])):
                    return False
            return True

        def passes_relaxed_no_genre(c: Dict) -> bool:
            """Nation + scale only, no genre requirement."""
            if target_nation and c['nation'] and target_nation != c['nation']:
                return False
            if target_scale and c['peak_screens']:
                if scale_tier(c['peak_screens']) != target_scale:
                    return False
            return True

        def passes_scale_only(c: Dict) -> bool:
            """Last resort: scale tier only."""
            if target_scale and c['peak_screens']:
                if scale_tier(c['peak_screens']) != target_scale:
                    return False
            return True

        scored = [
            {**c, 'score': score_candidate(c, target_genres, target_season, current_year)}
            for c in enriched_candidates if passes_full(c)
        ]

        match_basis = 'genre + nation + scale'

        # Fallback 1: relax genre
        if len(scored) < 4:
            already = {c['kobis_movie_cd'] for c in scored}
            extra = [
                {**c, 'score': score_candidate(c, target_genres, target_season, current_year)}
                for c in enriched_candidates
                if c['kobis_movie_cd'] not in already and passes_relaxed_no_genre(c)
            ]
            scored += extra
            if target_nation:
                match_basis = 'nation + scale (genre relaxed)'
            else:
                match_basis = 'scale only (genre + nation relaxed)'

        # Fallback 2: scale only
        if len(scored) < 4:
            already = {c['kobis_movie_cd'] for c in scored}
            extra = [
                {**c, 'score': score_candidate(c, target_genres, target_season, current_year)}
                for c in enriched_candidates
                if c['kobis_movie_cd'] not in already and passes_scale_only(c)
            ]
            scored += extra
            match_basis = 'scale only (all other criteria relaxed)'

        scored.sort(key=lambda x: x['score'], reverse=True)
        # Collection members always included; regular comps fill remaining slots
        regular_slots = max(0, size - len(collection_comps))
        top_comps = scored[:regular_slots]

        if not top_comps and not collection_comps:
            return {
                'movie_id':        movie_id,
                'title':           target_title,
                'match_basis':     'no comparables found',
                'collection_name': collection_name,
                'target_metrics':  None,
                'comparables':     [],
                'projection':      None,
            }

        # ── 17. Fetch weekly curves for top comps ─────────────────
        comp_cds = [c['kobis_movie_cd'] for c in top_comps]

        if comp_cds:
            ph_c, pp_c = build_placeholders(comp_cds, 'w')
            daily_rows_bulk = db.execute(
                text(f"""
                    SELECT kobis_movie_cd, target_dt, audi_cnt, scrn_cnt, show_cnt, audi_acc, rank
                    FROM kobis_daily_boxoffice
                    WHERE kobis_movie_cd IN ({ph_c})
                    ORDER BY kobis_movie_cd, target_dt ASC
                """),
                pp_c
            ).mappings().all()
        else:
            daily_rows_bulk = []

        # Group daily rows per film, truncate re-release, aggregate to weekly
        raw_daily_by_cd: Dict[str, List[Dict]] = {}
        for r in daily_rows_bulk:
            cd = r['kobis_movie_cd']
            raw_daily_by_cd.setdefault(cd, []).append({
                'target_dt': str(r['target_dt']),
                'audi_cnt':  r['audi_cnt'],
                'scrn_cnt':  r['scrn_cnt'],
                'show_cnt':  r['show_cnt'],
                'audi_acc':  r['audi_acc'],
                'rank':      r['rank'],
            })

        curves_by_cd: Dict[str, List[Dict]] = {}
        for cd, raw_daily in raw_daily_by_cd.items():
            clean_daily, _ = truncate_rerelease(
                raw_daily, gap_weeks=8, date_key='target_dt'
            )
            weekly = build_weekly_from_daily(clean_daily)
            for i, w in enumerate(weekly, start=1):
                w['week_number'] = i
            curves_by_cd[cd] = weekly

        # ── 18. Target film's own metrics (if released) ───────────
        target_metrics = None
        if target_kobis_cd:
            target_curve_rows = db.execute(
                text("""
                    SELECT target_dt, audi_cnt, scrn_cnt, show_cnt, audi_acc, rank
                    FROM kobis_daily_boxoffice
                    WHERE kobis_movie_cd = :cd
                    ORDER BY target_dt ASC
                """),
                {'cd': target_kobis_cd}
            ).mappings().all()

            if target_curve_rows:
                target_daily_clean, target_truncated = truncate_rerelease(
                    list(target_curve_rows), gap_weeks=8, date_key='target_dt'
                )
                target_weekly = build_weekly_from_daily(target_daily_clean)
                target_curve = [
                    {
                        'week_number':   i,
                        'week_start_dt': w['week_start_dt'],
                        'audi_cnt':      w['audi_cnt'],
                        'scrn_cnt':      w['scrn_cnt'],
                        'show_cnt':      w['show_cnt'],
                        'audi_acc':      w['audi_acc'],
                        'rank':          w['rank'],
                    }
                    for i, w in enumerate(target_weekly, start=1)
                ]
                target_metrics = {
                    'weekly_curve':           target_curve,
                    'is_rerelease_truncated': target_truncated,
                    **compute_metrics(target_curve),
                }

        # ── 19. Build final comp objects ──────────────────────────
        comp_results = []
        all_metrics  = []

        # Collection members first (curves already fetched per-member above)
        for comp in collection_comps:
            all_metrics.append(comp['metrics'])
            comp_results.append({
                'movie_id':       comp['movie_id'],
                'kobis_movie_cd': comp['kobis_movie_cd'],
                'title':          comp['title'],
                'release_date':   comp['release_date'],
                'genres':         comp['genres'],
                'nation':         comp['nation'],
                'match_score':    comp['match_score'],
                'is_collection':  True,
                'metrics':        comp['metrics'],
                'weekly_curve':   comp['weekly_curve'],
            })

        # Regular comparables
        for comp in top_comps:
            cd    = comp['kobis_movie_cd']
            curve = curves_by_cd.get(cd, [])
            m     = compute_metrics(curve)
            all_metrics.append(m)

            comp_results.append({
                'movie_id':       comp['movie_id'],
                'kobis_movie_cd': cd,
                'title':          comp['title'],
                'release_date':   comp['release_date'],
                'genres':         comp['genres'],
                'nation':         comp['nation'],
                'match_score':    comp['score'],
                'is_collection':  False,
                'metrics':        m,
                'weekly_curve':   curve,
            })

        # ── 20. Drop-rate proximity filter ───────────────────────────
        # Pair each comp's metrics with its curve so filtering keeps them in sync.
        comp_pairs = [
            (c['metrics'], c.get('weekly_curve') or [])
            for c in comp_results
        ]

        PROXIMITY_WINDOW = 0.15
        target_drop_rate = (
            target_metrics.get('week2_drop_rate')
            if target_metrics else None
        )

        # Default: use all comps
        projection_pairs = comp_pairs
        drop_rate_filter = None

        if target_drop_rate is not None:
            # Keep only comps whose drop rate is within ±PROXIMITY_WINDOW of target
            filtered = [
                (m, curve) for m, curve in comp_pairs
                if m.get('week2_drop_rate') is not None
                and abs(m['week2_drop_rate'] - target_drop_rate) <= PROXIMITY_WINDOW
            ]
            if len(filtered) >= 2:
                projection_pairs = filtered
                drop_rate_filter = {
                    'target_drop_rate': round(target_drop_rate, 3),
                    'window':           PROXIMITY_WINDOW,
                    'matched_comps':    len(filtered),
                    'fallback':         False,
                }
            else:
                # Too few comps in window — fall back to all and flag it
                drop_rate_filter = {
                    'target_drop_rate': round(target_drop_rate, 3),
                    'window':           PROXIMITY_WINDOW,
                    'matched_comps':    len(filtered),
                    'fallback':         True,
                }

        projection_metrics = [p[0] for p in projection_pairs]
        projection_curves  = [p[1] for p in projection_pairs]

        projection = compute_projection(projection_metrics) if projection_metrics else None

        target_opening = (
            target_metrics.get('opening_week_audience')
            if target_metrics else None
        )
        decay_projection = compute_decay_projection(projection_curves, target_opening)

        return {
            'movie_id':          movie_id,
            'title':             target_title,
            'match_basis':       match_basis,
            'collection_name':   collection_name,
            'target_genres':     target_genres,
            'target_nation':     target_nation,
            'target_scale':      target_scale,
            'target_metrics':    target_metrics,
            'comparables':       comp_results,
            'projection':        projection,          # floor/median/ceiling per metric
            'decay_projection':  decay_projection,    # week-by-week projected curve bands
            'drop_rate_filter':  drop_rate_filter,    # None if target not yet released
        }

    finally:
        db.close()
