# analysis.py  ─ 배급사 전략 분석 API  (v3 — 상영당 효율 기반)
# ============================================================
#  핵심 지표 체계
#  SE (Showing Efficiency) = audi_cnt / show_cnt
#                            상영당 관객수 → 순수 수요 신호
#
#  주차 정의 (open_dt 기준, KOBIS 주차 경계 무관)
#    W1 = open_dt + 0  ~ open_dt + 6  (실제 첫 7일)
#    W2 = open_dt + 7  ~ open_dt + 13
#    W3 = open_dt + 14 ~ open_dt + 20
#    W4 = open_dt + 21 ~ open_dt + 27
#
#  총 극장 관객수 = MAX(audi_acc) per movie  (일별 누적 최댓값)
#
#  독과점 구조 대응
#    scrn_cnt (스크린수) : 스튜디오 파워 반영 → 지표 사용 배제
#    show_cnt (상영 횟수): 실제 상영 횟수 → 순수 수요 신호
#
#  데이터 소스
#    kobis_daily_boxoffice: target_dt(YYYYMMDD), open_dt(YYYY-MM-DD),
#                           audi_cnt, show_cnt, audi_acc, scrn_cnt
#    kobis_movie_genres   : kobis_movie_cd, genre_nm
# ============================================================

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import text
import pandas as pd
import numpy as np
from scipy import stats
from typing import Optional
from datetime import datetime, timedelta
from database import get_db

router = APIRouter(
    prefix="/api/analysis",
    tags=["analysis"]
)

# ─── 공통 상수 ───────────────────────────────────────────────
EXCLUDE_GENRES = "('기타', '성인물(에로)', '공연', '뮤지컬', '공연실황')"

TARGET_GENRES = (
    "'드라마','액션','스릴러','SF','코미디','멜로/로맨스','범죄','애니메이션','어드벤처','판타지'"
)

THREE_YEARS_AGO  = (datetime.now() - timedelta(days=3 * 365)).strftime('%Y%m%d')
FIVE_YEARS_AGO   = (datetime.now() - timedelta(days=5 * 365)).strftime('%Y%m%d')
TEN_YEARS_AGO    = (datetime.now() - timedelta(days=10 * 365)).strftime('%Y%m%d')
SINCE_2015       = '20150101'   # 장르 트렌드 고정 시작 연도
UNTIL_2025       = '20251231'   # 장르 트렌드 고정 종료 연도 (2026 부분 데이터 제외)

DAY_NAMES = {1: '일', 2: '월', 3: '화', 4: '수', 5: '목', 6: '금', 7: '토'}

KOBIS_TO_TMDB_GENRE: dict[str, str] = {
    '드라마': '드라마', '액션': '액션', '코미디': '코미디',
    '공포(호러)': '공포', '멜로/로맨스': '로맨스', '스릴러': '스릴러',
    '애니메이션': '애니메이션', 'SF': 'SF', '다큐멘터리': '다큐멘터리',
    '범죄': '범죄', '미스터리': '미스터리', '가족': '가족',
    '어드벤처': '모험', '판타지': '판타지', '사극': '역사',
    '전쟁': '전쟁', '서부극(웨스턴)': '서부',
}


def _to_python(val):
    """numpy 스칼라 → Python 네이티브 타입 변환"""
    if isinstance(val, np.bool_):   return bool(val)
    if isinstance(val, np.integer): return int(val)
    if isinstance(val, np.floating): return float(val)
    return val


def _sanitize(records):
    return [{k: _to_python(v) for k, v in row.items()} for row in records]


# ─── 단순 인메모리 캐시 ──────────────────────────────────────────────────────
# 서버 재시작 전까지 유지. 첫 요청 시 계산 후 저장, 이후 즉시 반환.
_CACHE: dict = {}


def _ocean(se: float, cnt: float, se_med: float, cnt_med: float) -> str:
    """SE(효율) × 경쟁 편수 기준 사분면 분류"""
    if se >= se_med and cnt <= cnt_med: return 'blue'   # 효율↑ 경쟁↓
    if se >= se_med and cnt >  cnt_med: return 'red'    # 효율↑ 경쟁↑
    if se <  se_med and cnt <= cnt_med: return 'niche'  # 효율↓ 경쟁↓
    return 'avoid'                                       # 효율↓ 경쟁↑


def build_genre_filter(genre: Optional[str]) -> tuple[str, dict]:
    """장르 필터 SQL WHERE 절 반환"""
    if not genre:
        return "", {}
    tmdb_genre = KOBIS_TO_TMDB_GENRE.get(genre, "__NO_MATCH__")
    where = """
        AND (
            EXISTS (
                SELECT 1 FROM kobis_movie_genres _kmg
                WHERE _kmg.kobis_movie_cd = d.kobis_movie_cd
                  AND _kmg.genre_nm = :genre
            )
            OR EXISTS (
                SELECT 1 FROM movie_id_mapping _mim
                JOIN movies_genres _mg ON _mim.movie_id = _mg.movie_id
                JOIN genres _g        ON _mg.genre_id  = _g.genre_id
                                     AND _g.genre_name = :tmdb_genre
                WHERE _mim.kobis_movie_cd = d.kobis_movie_cd
            )
        )"""
    return where, {"genre": genre, "tmdb_genre": tmdb_genre}


# ─────────────────────────────────────────────────────────────
#  1.  장르 트렌드 분석 (시장 건강도)
# ─────────────────────────────────────────────────────────────
@router.get("/genre-trend")
def get_genre_trend(db: Session = Depends(get_db)):
    """
    2015~2025 장르별 시장 트렌드 분석 (2026 부분 데이터 제외)

    핵심 지표
      market_share = genre_annual_audi / all_genres_annual_audi × 100  (중복 허용)
      YoY          = (당해 관객 - 전년 관객) / 전년 관객 × 100
      SE           = SUM(audi_cnt) / SUM(show_cnt)  (보조 지표)

    반환값
      years      : 연도 목록 [2015, ..., 2025]
      genres     : 장르별 요약 (rank·avg_share·share_trend_coef·avg_se 등)
      chart_data : 장르별 연도별 점유율·YoY·SE
    """
    # ── 연도별 장르 집계 ─────────────────────────────────────
    query = text(f"""
        SELECT
            kmg.genre_nm,
            YEAR(STR_TO_DATE(d.target_dt, '%Y%m%d'))  AS year,
            SUM(d.audi_cnt)                            AS total_audience,
            SUM(d.show_cnt)                            AS total_shows,
            COUNT(DISTINCT d.kobis_movie_cd)           AS movie_count
        FROM kobis_daily_boxoffice d
        JOIN kobis_movie_genres kmg ON d.kobis_movie_cd = kmg.kobis_movie_cd
        WHERE d.audi_cnt > 0
          AND d.show_cnt > 0
          AND d.target_dt >= :cutoff_from
          AND d.target_dt <= :cutoff_to
          AND kmg.genre_nm IN ({TARGET_GENRES})
        GROUP BY kmg.genre_nm, year
        ORDER BY kmg.genre_nm, year
    """)
    df = pd.read_sql(query, db.bind, params={"cutoff_from": SINCE_2015, "cutoff_to": UNTIL_2025})
    if df.empty:
        return {"years": [], "months": [], "genres": [], "chart_data": [], "top_genres": []}

    df['total_audience'] = df['total_audience'].astype(float)
    df['total_shows']    = df['total_shows'].astype(float)
    df['year']           = df['year'].astype(int)

    # SE = 연간 상영당 관객수
    df['se'] = (df['total_audience'] / df['total_shows'].clip(lower=1)).round(3)

    # 연간 전체 관객 합계 (중복 포함) → 점유율 분모
    year_total = df.groupby('year')['total_audience'].sum().rename('year_total')
    df = df.join(year_total, on='year')
    df['share'] = (df['total_audience'] / df['year_total'].clip(lower=1) * 100).round(2)

    # YoY: 장르별 전년 대비 관객 증감률
    df = df.sort_values(['genre_nm', 'year'])
    df['yoy'] = (
        df.groupby('genre_nm')['total_audience']
          .pct_change() * 100
    ).round(1)

    years     = sorted(df['year'].unique().tolist())
    year_idx  = {y: i for i, y in enumerate(years)}

    # ── 장르별 요약 ───────────────────────────────────────────
    genre_summary = []
    for genre_nm, gdf in df.groupby('genre_nm'):
        gdf = gdf.sort_values('year')

        total_aud    = float(gdf['total_audience'].sum())
        total_movies = int(gdf['movie_count'].sum())
        avg_share    = float(gdf['share'].mean())
        avg_se       = float(gdf['se'].mean())

        # 점유율 트렌드 계수 (회귀 기울기, pp/year)
        if len(gdf) >= 3:
            x = np.arange(len(gdf), dtype=float)

            sh_slope, _, sh_r, _, _ = stats.linregress(x, gdf['share'].values)
            share_trend_coef = round(float(sh_slope), 4)

            se_slope, _, se_r, _, _ = stats.linregress(x, gdf['se'].values)
            trend_coef = round(float(se_slope), 4)
            r_squared  = round(float(se_r ** 2), 4)
        else:
            share_trend_coef = trend_coef = r_squared = 0.0

        # 최근 YoY (마지막 연도)
        last_yoy_val = gdf['yoy'].dropna().iloc[-1] if not gdf['yoy'].dropna().empty else None
        last_yoy = round(float(last_yoy_val), 1) if last_yoy_val is not None else None

        genre_summary.append({
            "genre_nm":         genre_nm,
            "total_audience":   int(total_aud),
            "avg_share":        round(avg_share, 2),
            "share_trend_coef": share_trend_coef,
            "total_movies":     total_movies,
            "avg_se":           round(avg_se, 3),
            "trend_coef":       trend_coef,
            "r_squared":        r_squared,
            "latest_yoy":       last_yoy,
        })

    # 평균 점유율 기준 순위
    genre_summary.sort(key=lambda g: g['avg_share'], reverse=True)
    for i, g in enumerate(genre_summary):
        g['rank'] = i + 1

    top_genres = [g['genre_nm'] for g in genre_summary[:10]]

    # ── chart_data: 장르별 연도별 점유율·YoY·SE ───────────────
    chart_data = []
    for g in genre_summary:
        genre_nm = g['genre_nm']
        gdf = df[df['genre_nm'] == genre_nm].sort_values('year')

        share_map = dict(zip(gdf['year'], gdf['share']))
        yoy_map   = dict(zip(gdf['year'], gdf['yoy']))
        se_map    = dict(zip(gdf['year'], gdf['se']))
        count_map = dict(zip(gdf['year'], gdf['movie_count']))

        yearly_shares = [round(share_map.get(y, 0.0), 2) for y in years]
        yearly_yoy    = [
            round(float(yoy_map[y]), 1)
            if y in yoy_map and yoy_map[y] is not None and not (isinstance(yoy_map[y], float) and np.isnan(yoy_map[y]))
            else None
            for y in years
        ]
        yearly_se     = [round(se_map.get(y, 0.0), 3) for y in years]
        yearly_counts = [int(count_map.get(y, 0)) for y in years]

        # 점유율 회귀선
        x_all  = np.arange(len(years), dtype=float)
        y_sh   = np.array(yearly_shares)
        mask   = y_sh > 0
        if mask.sum() >= 3:
            sl, ic, *_ = stats.linregress(x_all[mask], y_sh[mask])
            regression_share = [round(float(ic + sl * xi), 2) for xi in x_all]
        else:
            regression_share = [0.0] * len(years)

        chart_data.append({
            "genre_nm":        genre_nm,
            "yearly_shares":   yearly_shares,
            "yearly_yoy":      yearly_yoy,
            "yearly_se":       yearly_se,
            "yearly_movie_counts": yearly_counts,
            "regression_share": regression_share,
            # 하위호환
            "se_values":       yearly_se,
            "shares":          yearly_shares,
            "regression_line": regression_share,
            "movie_counts":    yearly_counts,
            "nse_w1_values":   yearly_se,
        })

    return {
        "years":      years,
        "months":     [str(y) for y in years],   # 하위호환
        "genres":     genre_summary,
        "top_genres": top_genres,
        "chart_data": chart_data,
    }


# ─────────────────────────────────────────────────────────────
#  2.  최적 개봉 시기 분석 (경쟁 강도 × 역사적 총관객)
# ─────────────────────────────────────────────────────────────
@router.get("/release-timing")
def get_release_timing(
    genre: Optional[str] = Query(None, description="장르명 예) 액션, 드라마"),
    db: Session = Depends(get_db)
):
    """
    최적 개봉 시기·요일 분석

    핵심 지표
      avg_total_audi  : 개봉 분기/월별 영화당 평균 총 극장 관객수
                        = AVG( MAX(audi_acc) per movie )
      movie_count     : 해당 분기/월 개봉 편수 (경쟁 강도 프록시)
      competition_score = avg_total_audi / movie_count
                        (높을수록 블루오션 — 관객은 많고 경쟁은 적음)

    개봉 시기 정의: open_dt 컬럼 기준 (KOBIS 주차 경계 무관)
    """
    genre_where, genre_params = build_genre_filter(genre)
    params: dict = {"cutoff": FIVE_YEARS_AGO, **genre_params}

    # ── 전체 장르 요일별 avg W1 SE (비교 기준선용) ────────────
    all_dow_query = text("""
        SELECT
            sub.open_dow,
            ROUND(AVG(sub.w1_se), 3) AS overall_avg_w1_se
        FROM (
            SELECT
                DAYOFWEEK(STR_TO_DATE(MIN(d.open_dt), '%Y-%m-%d')) AS open_dow,
                SUM(CASE
                    WHEN DATEDIFF(
                        STR_TO_DATE(d.target_dt, '%Y%m%d'),
                        STR_TO_DATE(d.open_dt,   '%Y-%m-%d')
                    ) BETWEEN 0 AND 6
                    THEN d.audi_cnt ELSE 0 END)
                / NULLIF(SUM(CASE
                    WHEN DATEDIFF(
                        STR_TO_DATE(d.target_dt, '%Y%m%d'),
                        STR_TO_DATE(d.open_dt,   '%Y-%m-%d')
                    ) BETWEEN 0 AND 6
                    THEN d.show_cnt ELSE 0 END), 0) AS w1_se
            FROM kobis_daily_boxoffice d
            WHERE d.audi_cnt  > 0
              AND d.show_cnt  > 0
              AND NULLIF(d.open_dt, '') IS NOT NULL
              AND d.target_dt >= :cutoff
            GROUP BY d.kobis_movie_cd
            HAVING open_dow IS NOT NULL AND w1_se IS NOT NULL
        ) sub
        GROUP BY sub.open_dow
    """)
    overall_dow_df = pd.read_sql(all_dow_query, db.bind, params={"cutoff": FIVE_YEARS_AGO})
    overall_dow_se: dict = {}
    if not overall_dow_df.empty:
        overall_dow_se = dict(zip(
            overall_dow_df['open_dow'].astype(int),
            overall_dow_df['overall_avg_w1_se'].astype(float).round(3)
        ))

    # ── 영화별 총관객 + 개봉 월/요일 ─────────────────────────
    movie_query = text(f"""
        SELECT
            d.kobis_movie_cd,
            MIN(d.open_dt)                                           AS open_dt,
            MONTH(STR_TO_DATE(MIN(d.open_dt), '%Y-%m-%d'))          AS open_month,
            DAYOFWEEK(STR_TO_DATE(MIN(d.open_dt), '%Y-%m-%d'))      AS open_dow,
            MAX(d.audi_acc)                                          AS total_audi,
            SUM(CASE
                WHEN DATEDIFF(
                    STR_TO_DATE(d.target_dt, '%Y%m%d'),
                    STR_TO_DATE(d.open_dt,   '%Y-%m-%d')
                ) BETWEEN 0 AND 6
                THEN d.audi_cnt ELSE 0 END)                         AS w1_audi,
            SUM(CASE
                WHEN DATEDIFF(
                    STR_TO_DATE(d.target_dt, '%Y%m%d'),
                    STR_TO_DATE(d.open_dt,   '%Y-%m-%d')
                ) BETWEEN 0 AND 6
                THEN d.show_cnt ELSE 0 END)                         AS w1_shows
        FROM kobis_daily_boxoffice d
        WHERE d.audi_cnt  > 0
          AND d.show_cnt  > 0
          AND NULLIF(d.open_dt, '') IS NOT NULL
          AND d.target_dt >= :cutoff
          {genre_where}
        GROUP BY d.kobis_movie_cd
        HAVING total_audi > 0
           AND open_month  IS NOT NULL
    """)
    df = pd.read_sql(movie_query, db.bind, params=params)
    if df.empty:
        return {"genre": genre or "전체", "message": "해당 기간 데이터 없음"}

    df['total_audi']  = df['total_audi'].astype(float)
    df['w1_audi']     = df['w1_audi'].astype(float)
    df['w1_shows']    = df['w1_shows'].astype(float)
    df['w1_se']       = (df['w1_audi'] / df['w1_shows'].clip(lower=1)).round(3)
    df['open_month']  = df['open_month'].astype(int)
    df['open_dow']    = df['open_dow'].astype(int)
    df['quarter']     = ((df['open_month'] - 1) // 3 + 1).astype(int)
    total_movies      = len(df)

    # open_year 추출 (연도×월 히트맵용)
    df['open_dt_parsed'] = pd.to_datetime(df['open_dt'], errors='coerce')
    df['open_year']      = df['open_dt_parsed'].dt.year.fillna(0).astype(int)
    df_ym = df[df['open_year'] > 0].copy()

    # ── 월별 집계 ─────────────────────────────────────────────
    month_agg = (
        df.groupby('open_month').agg(
            movie_count     = ('kobis_movie_cd', 'count'),
            avg_total_audi  = ('total_audi', 'mean'),
            avg_w1_se       = ('w1_se', 'mean'),
        ).reset_index()
    )
    month_agg['open_ratio']     = (month_agg['movie_count'] / total_movies * 100).round(1)
    month_agg['avg_total_audi'] = month_agg['avg_total_audi'].round(0)
    month_agg['avg_w1_se']      = month_agg['avg_w1_se'].round(3)
    month_agg['quarter']        = ((month_agg['open_month'] - 1) // 3 + 1).astype(int)
    month_agg['competition_score'] = (
        month_agg['avg_total_audi'] / month_agg['movie_count'].clip(lower=1)
    ).round(0)
    _month_audi_med = float(month_agg['avg_total_audi'].median())
    _month_cnt_med  = float(month_agg['movie_count'].median())
    month_agg['ocean_type'] = month_agg.apply(
        lambda r: _ocean(r['avg_total_audi'], r['movie_count'],
                         _month_audi_med, _month_cnt_med), axis=1
    )

    # ── 분기별 집계 ───────────────────────────────────────────
    quarter_agg = (
        df.groupby('quarter').agg(
            movie_count    = ('kobis_movie_cd', 'count'),
            avg_total_audi = ('total_audi', 'mean'),
            avg_w1_se      = ('w1_se', 'mean'),
        ).reset_index()
    )
    quarter_agg['open_ratio']     = (quarter_agg['movie_count'] / total_movies * 100).round(1)
    quarter_agg['avg_total_audi'] = quarter_agg['avg_total_audi'].round(0)
    quarter_agg['avg_w1_se']      = quarter_agg['avg_w1_se'].round(3)
    quarter_agg['competition_score'] = (
        quarter_agg['avg_total_audi'] / quarter_agg['movie_count'].clip(lower=1)
    ).round(0)
    _qtr_audi_med = float(quarter_agg['avg_total_audi'].median())
    _qtr_cnt_med  = float(quarter_agg['movie_count'].median())
    quarter_agg['ocean_type'] = quarter_agg.apply(
        lambda r: _ocean(r['avg_total_audi'], r['movie_count'],
                         _qtr_audi_med, _qtr_cnt_med), axis=1
    )

    # ── 추천 분기·월 (competition_score 기준) ─────────────────
    best_quarter   = int(quarter_agg.loc[quarter_agg['competition_score'].idxmax(), 'quarter'])
    best_qtr_ocean = str(quarter_agg[quarter_agg['quarter'] == best_quarter]['ocean_type'].values[0])
    best_qtr_row   = quarter_agg[quarter_agg['quarter'] == best_quarter].iloc[0]

    best_months    = month_agg[month_agg['quarter'] == best_quarter]
    best_month     = int(best_months.loc[best_months['competition_score'].idxmax(), 'open_month'])
    best_mon_row   = month_agg[month_agg['open_month'] == best_month].iloc[0]

    # ── 요일별 집계 ───────────────────────────────────────────
    MIN_DAY_SAMPLE = 3
    dow_agg = (
        df.groupby('open_dow').agg(
            genre_open_count = ('kobis_movie_cd', 'count'),
            avg_total_audi   = ('total_audi', 'mean'),
            avg_w1_se        = ('w1_se', 'mean'),
        ).reset_index()
    )
    dow_agg['genre_open_ratio'] = (dow_agg['genre_open_count'] / total_movies * 100).round(1)
    dow_agg['avg_total_audi']   = dow_agg['avg_total_audi'].round(0)
    dow_agg['avg_w1_se']        = dow_agg['avg_w1_se'].round(3)
    dow_agg.loc[dow_agg['genre_open_count'] < MIN_DAY_SAMPLE, 'avg_w1_se'] = 0.0
    dow_agg['competition_score'] = (
        dow_agg['avg_total_audi'] / dow_agg['genre_open_count'].clip(lower=1)
    ).round(0)
    dow_agg.loc[dow_agg['genre_open_count'] < MIN_DAY_SAMPLE, 'competition_score'] = 0.0

    valid_dow = dow_agg[dow_agg['genre_open_count'] >= MIN_DAY_SAMPLE]
    if len(valid_dow) >= 2:
        _dow_audi_med = float(valid_dow['avg_total_audi'].median())
        _dow_cnt_med  = float(valid_dow['genre_open_count'].median())
        dow_agg['ocean_type'] = dow_agg.apply(
            lambda r: _ocean(r['avg_total_audi'], r['genre_open_count'],
                             _dow_audi_med, _dow_cnt_med)
            if r['genre_open_count'] >= MIN_DAY_SAMPLE else 'none', axis=1
        )
    else:
        dow_agg['ocean_type'] = 'none'

    # 전체 요일 행 보장
    all_days = pd.DataFrame({'open_dow': sorted(DAY_NAMES.keys())})
    day_df   = pd.merge(all_days, dow_agg, on='open_dow', how='left')
    day_df['genre_open_count'] = day_df['genre_open_count'].fillna(0).astype(int)
    day_df['genre_open_ratio'] = day_df['genre_open_ratio'].fillna(0.0)
    day_df['avg_total_audi']   = day_df['avg_total_audi'].fillna(0.0)
    day_df['avg_w1_se']        = day_df['avg_w1_se'].fillna(0.0)
    day_df['competition_score'] = day_df['competition_score'].fillna(0.0)
    day_df['ocean_type']       = day_df['ocean_type'].fillna('none')
    day_df['day_name']         = day_df['open_dow'].map(DAY_NAMES)
    # 전체 장르 SE 비교 기준선 추가
    day_df['overall_avg_w1_se'] = day_df['open_dow'].map(overall_dow_se).fillna(0.0).round(3)

    # ── 연도×월 SE 히트맵 집계 ───────────────────────────────
    year_month_agg = (
        df_ym.groupby(['open_year', 'open_month']).agg(
            movie_count    = ('kobis_movie_cd', 'count'),
            avg_w1_se      = ('w1_se', 'mean'),
            avg_total_audi = ('total_audi', 'mean'),
        ).reset_index()
    )
    year_month_agg['avg_w1_se']      = year_month_agg['avg_w1_se'].round(3)
    year_month_agg['avg_total_audi'] = year_month_agg['avg_total_audi'].round(0)
    year_month_list = _sanitize(
        year_month_agg.sort_values(['open_year', 'open_month']).to_dict('records')
    )

    # ── 추천 요일 ─────────────────────────────────────────────
    valid_dow2 = dow_agg[dow_agg['genre_open_count'] >= MIN_DAY_SAMPLE]
    if not valid_dow2.empty:
        best_dow = int(valid_dow2.loc[valid_dow2['competition_score'].idxmax(), 'open_dow'])
    else:
        best_dow = 4  # 수요일 기본값

    popular_dow = (
        int(valid_dow2.loc[valid_dow2['genre_open_count'].idxmax(), 'open_dow'])
        if not valid_dow2.empty else best_dow
    )
    day_reason = "both" if best_dow == popular_dow else "efficiency"

    rec_dow_row   = dow_agg[dow_agg['open_dow'] == best_dow]
    rec_day_ocean = str(rec_dow_row['ocean_type'].values[0]) if not rec_dow_row.empty else 'none'

    # ── 경쟁강도 사분면 데이터 ────────────────────────────────
    def _period_dict(row: pd.Series, label: str) -> dict:
        return {
            "period_label":      label,
            "avg_total_audi":    float(row['avg_total_audi']),
            "movie_count":       int(row['movie_count']),
            "competition_score": float(row['competition_score']),
            "ocean_type":        str(row['ocean_type']),
        }

    QUARTER_LABELS = {
        1: '1분기 (1~3월)', 2: '2분기 (4~6월)',
        3: '3분기 (7~9월)', 4: '4분기 (10~12월)',
    }

    quarter_comp = [
        _period_dict(r, f"{int(r['quarter'])}분기")
        for _, r in quarter_agg.iterrows()
    ]
    month_comp = [
        _period_dict(r, f"{int(r['open_month'])}월")
        for _, r in month_agg.iterrows()
    ]

    return {
        "genre":                 genre or "전체",
        "analysis_basis":        "competition_score = 영화당 평균 총관객 ÷ 개봉편수 (높을수록 블루오션)",
        "total_movies_analyzed": int(total_movies),
        "recommendations": {
            "quarter":              best_quarter,
            "quarter_label":        QUARTER_LABELS.get(best_quarter, f"{best_quarter}분기"),
            "quarter_avg_audi":     float(best_qtr_row['avg_total_audi']),
            "quarter_competition":  float(best_qtr_row['competition_score']),
            "ocean_type":           best_qtr_ocean,
            "month":                best_month,
            "month_avg_audi":       float(best_mon_row['avg_total_audi']),
            "month_competition":    float(best_mon_row['competition_score']),
            "day":                  DAY_NAMES.get(best_dow, '?'),
            "day_of_week":          best_dow,
            "day_reason":           day_reason,
            "genre_popular_day":    DAY_NAMES.get(popular_dow, '?'),
            "day_ocean_type":       rec_day_ocean,
            "is_blue_ocean":        bool(rec_day_ocean == 'blue'),
        },
        "quarter_distribution":  _sanitize(quarter_agg.sort_values('quarter').to_dict('records')),
        "month_in_best_quarter": _sanitize(best_months.sort_values('open_month').to_dict('records')),
        "day_distribution":      _sanitize(day_df.sort_values('open_dow').to_dict('records')),
        "year_month_matrix":     year_month_list,
        "validation": {
            "competition_matrix": {
                "quarters":                  quarter_comp,
                "months":                    month_comp,
                "audi_median_quarter":       round(_qtr_audi_med, 0),
                "count_median_quarter":      int(_qtr_cnt_med),
                "audi_median_month":         round(_month_audi_med, 0),
                "count_median_month":        int(_month_cnt_med),
            }
        },
    }


# ─────────────────────────────────────────────────────────────
#  3.  주차별 SE 잔존율 + W2 스크린 전략 분석
# ─────────────────────────────────────────────────────────────
@router.get("/drop-rate")
def get_drop_rate_strategy(
    genre: Optional[str] = Query(None, description="장르명"),
    db: Session = Depends(get_db)
):
    """
    open_dt 기준 주차별 SE 잔존율 분석

    핵심 지표
      W_SE        = SUM(audi_cnt) / SUM(show_cnt)  (주차별 상영당 관객수)
      W2_retention = W2_SE / W1_SE × 100           (W1 대비 잔존율)

    장르별 역사적 W2 잔존율 분포로 스크린 전략 임계값 도출
    """
    genre_where, genre_params = build_genre_filter(genre)
    params: dict = {"cutoff": THREE_YEARS_AGO, **genre_params}

    # ── 영화별 × 주차별 집계 ─────────────────────────────────
    query = text(f"""
        SELECT
            d.kobis_movie_cd,
            FLOOR(DATEDIFF(
                STR_TO_DATE(d.target_dt, '%Y%m%d'),
                STR_TO_DATE(d.open_dt,   '%Y-%m-%d')
            ) / 7) + 1                               AS week_number,
            SUM(d.audi_cnt)                          AS week_audi,
            SUM(d.show_cnt)                          AS week_shows,
            AVG(d.scrn_cnt)                          AS avg_scrn
        FROM kobis_daily_boxoffice d
        WHERE d.audi_cnt   > 0
          AND d.show_cnt   > 0
          AND NULLIF(d.open_dt, '') IS NOT NULL
          AND d.target_dt >= :cutoff
          {genre_where}
        GROUP BY d.kobis_movie_cd, week_number
        HAVING week_number BETWEEN 1 AND 6
        ORDER BY d.kobis_movie_cd, week_number
    """)
    df = pd.read_sql(query, db.bind, params=params)
    if df.empty:
        return {"genre": genre or "전체", "message": "해당 기간 데이터 없음"}

    df['week_audi']  = df['week_audi'].astype(float)
    df['week_shows'] = df['week_shows'].astype(float)
    df['SE']         = (df['week_audi'] / df['week_shows'].clip(lower=1)).round(4)

    # ── 주차별 평균 지표 ──────────────────────────────────────
    weekly_avg = []
    for wn, wdf in df.groupby('week_number'):
        weekly_avg.append({
            "week_number":   int(wn),
            "avg_audience":  round(float(wdf['week_audi'].mean()), 0),
            "avg_SE":        round(float(wdf['SE'].mean()), 3),
            "avg_show_cnt":  round(float(wdf['week_shows'].mean()), 0),   # 상영 횟수 평균
            "avg_scrn_cnt":  round(float(wdf['avg_scrn'].mean()), 0),
            "movie_count":   int(wdf['kobis_movie_cd'].nunique()),
        })

    # ── W2 잔존율 계산 (per movie) ────────────────────────────
    w1 = df[df['week_number'] == 1][['kobis_movie_cd', 'SE', 'avg_scrn']].rename(
        columns={'SE': 'SE_w1', 'avg_scrn': 'scrn_w1'}
    )
    w2 = df[df['week_number'] == 2][['kobis_movie_cd', 'SE', 'avg_scrn']].rename(
        columns={'SE': 'SE_w2', 'avg_scrn': 'scrn_w2'}
    )
    w12 = w1.merge(w2, on='kobis_movie_cd').dropna()

    threshold_analysis: dict = {}
    correlation: dict = {"coefficient": None, "p_value": None, "is_significant": False}

    if len(w12) > 0:
        w12['w2_retention'] = (w12['SE_w2'] / w12['SE_w1'].clip(lower=0.001) * 100).clip(0, 200)
        w12['scrn_reduced'] = w12['scrn_w2'] < w12['scrn_w1']

        ret_vals = w12['w2_retention'].values
        red_ret  = float(w12.loc[w12['scrn_reduced'],  'w2_retention'].mean()) \
                   if w12['scrn_reduced'].sum() > 0 else None
        mnt_ret  = float(w12.loc[~w12['scrn_reduced'], 'w2_retention'].mean()) \
                   if (~w12['scrn_reduced']).sum() > 0 else None

        threshold_analysis = {
            "avg_retention_when_reduced":    round(red_ret, 1) if red_ret is not None else None,
            "avg_retention_when_maintained": round(mnt_ret, 1) if mnt_ret is not None else None,
            "percentile_30_threshold":       round(float(np.percentile(ret_vals, 30)), 1),
            "percentile_70_threshold":       round(float(np.percentile(ret_vals, 70)), 1),
            "screen_reduce_count":           int(w12['scrn_reduced'].sum()),
            "screen_maintain_count":         int((~w12['scrn_reduced']).sum()),
        }

        # SE 잔존율 ↔ 스크린 변화 상관관계
        w12['scrn_chg_pct'] = (
            (w12['scrn_w2'] - w12['scrn_w1']) / w12['scrn_w1'].replace(0, np.nan) * 100
        )
        df_corr = w12.dropna(subset=['w2_retention', 'scrn_chg_pct'])
        df_corr = df_corr[
            df_corr['w2_retention'].between(0, 200) &
            df_corr['scrn_chg_pct'].between(-100, 100)
        ]
        if len(df_corr) >= 5:
            corr_val, p_corr = stats.pearsonr(df_corr['w2_retention'], df_corr['scrn_chg_pct'])
            correlation = {
                "coefficient":    round(float(corr_val), 4),
                "p_value":        round(float(p_corr), 4),
                "is_significant": bool(p_corr < 0.05),
                "interpretation": (
                    "W2 SE 잔존율이 높을수록 다음 주 스크린이 유지/확대되는 경향"
                    if corr_val > 0 else
                    "W2 잔존율과 스크린 유지 간 상관이 약함 — 배급사 전략적 판단 비중 높음"
                ),
            }

    # ── 전략 가이드라인 (W2 잔존율 임계: 40% / 70%) ──────────
    thr_lo = threshold_analysis.get("percentile_30_threshold", 40)
    thr_hi = threshold_analysis.get("percentile_70_threshold", 70)

    strategies = {
        "maintain_screen": {
            "condition":      f"W2 잔존율 {thr_hi:.0f}% 이상",
            "threshold":      thr_hi,
            "action":         "스크린 유지 또는 소폭 확대, 추가 마케팅 집행",
            "ott_transition": "개봉 4주 이후 OTT/VOD 전환",
            "interpretation": "상영 효율 유지 → 스크린당 수요 건재, 조기 철수는 수익 기회 손실",
        },
        "gradual_reduce": {
            "condition":      f"W2 잔존율 {thr_lo:.0f}% ~ {thr_hi:.0f}%",
            "threshold":      thr_lo,
            "action":         "3주차부터 스크린 점유율 단계적 축소",
            "ott_transition": "개봉 3주 이후 OTT/VOD 전환 검토",
            "interpretation": "효율 하락 → 3주차 이후 관객 포화, 단계적 조정 필요",
        },
        "early_reduce": {
            "condition":      f"W2 잔존율 {thr_lo:.0f}% 미만",
            "threshold":      thr_lo,
            "action":         "2주차부터 스크린 축소 시작, 2차 판권 협상 조기 진행",
            "ott_transition": "개봉 2주 이후 OTT/VOD 조기 전환",
            "interpretation": "효율 급락 → 스크린 비용 부담 증가, 신속한 전환으로 손실 최소화",
        },
    }

    return {
        "genre":              genre or "전체",
        "analysis_basis":     "SE = SUM(audi_cnt)/SUM(show_cnt), W2 잔존율 = W2_SE/W1_SE×100",
        "sample_movies":      int(df['kobis_movie_cd'].nunique()),
        "weekly_avg":         weekly_avg,
        "correlation":        correlation,
        "threshold_analysis": threshold_analysis,
        "strategies":         strategies,
    }


# ─────────────────────────────────────────────────────────────
#  4.  최종 배급 전략 종합
# ─────────────────────────────────────────────────────────────
@router.get("/distribution-strategy")
def get_distribution_strategy(
    genre: Optional[str] = Query(None, description="특정 장르 조회 (없으면 전체)"),
    db: Session = Depends(get_db)
):
    """
    장르별 최종 배급 전략 종합

    핵심 지표
      avg_total_audi : 영화당 평균 총 극장 관객수 (MAX audi_acc 기준)
      avg_w2_retention: 장르별 평균 W2 SE 잔존율
      screen_strategy : 잔존율 기준 스크린 운영 전략 (유지/점진 축소/조기 축소)
    """
    genre_where_base = "AND kmg.genre_nm = :genre" if genre else ""
    params: dict = {}
    if genre:
        params["genre"] = genre

    # ── 장르별 총관객 집계 ────────────────────────────────────
    agg_query = text(f"""
        SELECT
            kmg.genre_nm,
            COUNT(DISTINCT d.kobis_movie_cd)   AS movie_count,
            AVG(movie_totals.total_audi)        AS avg_total_audi,
            AVG(d.scrn_cnt)                    AS avg_screen_count
        FROM kobis_daily_boxoffice d
        JOIN kobis_movie_genres kmg ON d.kobis_movie_cd = kmg.kobis_movie_cd
        JOIN (
            SELECT kobis_movie_cd, MAX(audi_acc) AS total_audi
            FROM kobis_daily_boxoffice
            WHERE audi_cnt > 0
            GROUP BY kobis_movie_cd
        ) movie_totals ON d.kobis_movie_cd = movie_totals.kobis_movie_cd
        WHERE d.audi_cnt > 0
          AND kmg.genre_nm NOT IN {EXCLUDE_GENRES}
          {genre_where_base}
        GROUP BY kmg.genre_nm
        ORDER BY avg_total_audi DESC
    """)
    df = pd.read_sql(agg_query, db.bind, params=params)
    if df.empty:
        return {"genre": genre or "전체", "message": "데이터 없음"}

    # ── W2 잔존율 per genre ───────────────────────────────────
    ret_query = text(f"""
        SELECT
            kmg.genre_nm,
            d.kobis_movie_cd,
            FLOOR(DATEDIFF(
                STR_TO_DATE(d.target_dt, '%Y%m%d'),
                STR_TO_DATE(d.open_dt,   '%Y-%m-%d')
            ) / 7) + 1            AS week_number,
            SUM(d.audi_cnt)       AS week_audi,
            SUM(d.show_cnt)       AS week_shows
        FROM kobis_daily_boxoffice d
        JOIN kobis_movie_genres kmg ON d.kobis_movie_cd = kmg.kobis_movie_cd
        WHERE d.audi_cnt  > 0
          AND d.show_cnt  > 0
          AND NULLIF(d.open_dt, '') IS NOT NULL
          AND kmg.genre_nm NOT IN {EXCLUDE_GENRES}
          {genre_where_base}
        GROUP BY kmg.genre_nm, d.kobis_movie_cd, week_number
        HAVING week_number IN (1, 2)
    """)
    ret_raw = pd.read_sql(ret_query, db.bind, params=params)

    genre_retention_map: dict = {}
    if not ret_raw.empty:
        ret_raw['SE'] = ret_raw['week_audi'].astype(float) / ret_raw['week_shows'].astype(float).clip(lower=1)
        w1r = ret_raw[ret_raw['week_number'] == 1][['genre_nm', 'kobis_movie_cd', 'SE']].rename(columns={'SE': 'SE_w1'})
        w2r = ret_raw[ret_raw['week_number'] == 2][['kobis_movie_cd', 'SE']].rename(columns={'SE': 'SE_w2'})
        w12 = w1r.merge(w2r, on='kobis_movie_cd').dropna()
        if not w12.empty:
            w12['w2_retention'] = (w12['SE_w2'] / w12['SE_w1'].clip(lower=0.001) * 100).clip(0, 200)
            genre_retention_map = w12.groupby('genre_nm')['w2_retention'].mean().round(1).to_dict()

    strategies = []
    retention_list = []
    for _, row in df.iterrows():
        g         = row['genre_nm']
        retention = genre_retention_map.get(g, 60.0)
        retention_list.append(retention)

        # W2 잔존율 기준 전략 (임계: 40% / 70%)
        if retention >= 70:
            s_type  = "유지"
            s_desc  = "스크린 점유율 유지 · 마케팅 지속"
            ott_str = "개봉 4주 이후 OTT 전환"
        elif retention >= 40:
            s_type  = "점진 축소"
            s_desc  = "3주차부터 스크린 단계적 감소"
            ott_str = "개봉 3주 이후 OTT 전환 검토"
        else:
            s_type  = "조기 축소"
            s_desc  = "2주차부터 스크린 축소 · 2차 시장 전환 준비"
            ott_str = "개봉 2주 이후 OTT 조기 전환"

        avg_total_audi = float(row['avg_total_audi'])
        strategies.append({
            "genre_nm":          g,
            "movie_count":       int(row['movie_count']),
            "avg_total_audi":    round(avg_total_audi, 0),
            "avg_w2_retention":  round(float(retention), 1),
            "avg_screen_count":  round(float(row['avg_screen_count']), 0),
            "screen_strategy":   s_type,
            "screen_desc":       s_desc,
            "ott_strategy":      ott_str,
            # 레거시 호환 필드
            "avg_sedr_w12":      round(100 - float(retention), 1),
            "revenue_scenario": {
                "optimistic":   round(avg_total_audi * 14000 * 1.3 / 1e8, 1),
                "base":         round(avg_total_audi * 14000 / 1e8, 1),
                "conservative": round(avg_total_audi * 14000 * 0.7 / 1e8, 1),
            },
        })

    # 추천 장르 TOP 3: 총관객(60%) + 높은 잔존율(40%)
    df['retention_val'] = retention_list
    df['score'] = (
        df['avg_total_audi'].rank(pct=True) * 0.6 +
        df['retention_val'].rank(ascending=True, pct=True) * 0.4
    )
    top3 = df.nlargest(3, 'score')['genre_nm'].tolist()

    return {
        "genre":                  genre or "전체",
        "top_recommended_genres": top3,
        "strategies":             strategies,
        "analysis_period":        "전체 기간 (수집된 모든 일별 데이터 기반)",
        "analysis_basis":         "W2_retention = W2_SE / W1_SE × 100  (SE = audi/show_cnt)",
    }


# ─────────────────────────────────────────────────────────────
#  5.  장르×월 SE 히트맵 (2015~2025 고정)
# ─────────────────────────────────────────────────────────────
@router.get("/genre-month-heatmap")
def get_genre_month_heatmap(db: Session = Depends(get_db)):
    """
    장르별 × 개봉월별 평균 SE 히트맵 데이터 (2015-2025)

    반환값
      genres  : 장르 목록
      months  : 1~12
      heatmap : [{genre_nm, month, avg_se, movie_count}]
    """
    query = text(f"""
        SELECT
            kmg.genre_nm,
            MONTH(STR_TO_DATE(d.target_dt, '%Y%m%d'))  AS month,
            ROUND(
                SUM(d.audi_cnt) / NULLIF(SUM(d.show_cnt), 0),
            3)                                          AS avg_se,
            COUNT(DISTINCT d.kobis_movie_cd)            AS movie_count
        FROM kobis_daily_boxoffice d
        JOIN kobis_movie_genres kmg ON d.kobis_movie_cd = kmg.kobis_movie_cd
        WHERE d.audi_cnt > 0
          AND d.show_cnt > 0
          AND d.target_dt >= :cutoff_from
          AND d.target_dt <= :cutoff_to
          AND kmg.genre_nm IN ({TARGET_GENRES})
        GROUP BY kmg.genre_nm, month
        ORDER BY kmg.genre_nm, month
    """)
    rows = db.execute(query, {"cutoff_from": SINCE_2015, "cutoff_to": UNTIL_2025}).fetchall()

    heatmap = [
        {
            "genre_nm":    r[0],
            "month":       int(r[1]),
            "avg_se":      round(float(r[2]), 3) if r[2] else 0.0,
            "movie_count": int(r[3]),
        }
        for r in rows
    ]
    genres = sorted(set(r["genre_nm"] for r in heatmap))

    return {
        "genres":  genres,
        "months":  list(range(1, 13)),
        "heatmap": heatmap,
    }


# ─────────────────────────────────────────────────────────────
#  6.  전 장르 W1/W2 SE 비교 (슬로프 차트 + 4분면 매트릭스용)
# ─────────────────────────────────────────────────────────────
@router.get("/genre-weekly-comparison")
def get_genre_weekly_comparison(db: Session = Depends(get_db)):
    """
    장르별 W1/W2 평균 SE 비교 데이터

    반환값
      genres: [{
        genre_nm, avg_w1_se, avg_w2_se,
        retention_rate (= avg_w2_se/avg_w1_se×100),
        movie_count
      }]
    """
    query = text(f"""
        SELECT
            kmg.genre_nm,
            ROUND(AVG(ms.w1_se), 3) AS avg_w1_se,
            ROUND(AVG(ms.w2_se), 3) AS avg_w2_se,
            COUNT(DISTINCT ms.kobis_movie_cd) AS movie_count
        FROM (
            SELECT
                d.kobis_movie_cd,
                ROUND(
                    SUM(CASE WHEN DATEDIFF(
                        STR_TO_DATE(d.target_dt, '%Y%m%d'),
                        STR_TO_DATE(d.open_dt,   '%Y-%m-%d')
                    ) BETWEEN 0 AND 6 THEN d.audi_cnt ELSE 0 END)
                    / NULLIF(SUM(CASE WHEN DATEDIFF(
                        STR_TO_DATE(d.target_dt, '%Y%m%d'),
                        STR_TO_DATE(d.open_dt,   '%Y-%m-%d')
                    ) BETWEEN 0 AND 6 THEN d.show_cnt ELSE 0 END), 0),
                3) AS w1_se,
                ROUND(
                    SUM(CASE WHEN DATEDIFF(
                        STR_TO_DATE(d.target_dt, '%Y%m%d'),
                        STR_TO_DATE(d.open_dt,   '%Y-%m-%d')
                    ) BETWEEN 7 AND 13 THEN d.audi_cnt ELSE 0 END)
                    / NULLIF(SUM(CASE WHEN DATEDIFF(
                        STR_TO_DATE(d.target_dt, '%Y%m%d'),
                        STR_TO_DATE(d.open_dt,   '%Y-%m-%d')
                    ) BETWEEN 7 AND 13 THEN d.show_cnt ELSE 0 END), 0),
                3) AS w2_se
            FROM kobis_daily_boxoffice d
            WHERE d.audi_cnt > 0
              AND d.show_cnt > 0
              AND NULLIF(d.open_dt, '') IS NOT NULL
              AND d.target_dt >= :cutoff_from
              AND d.target_dt <= :cutoff_to
            GROUP BY d.kobis_movie_cd
            HAVING w1_se IS NOT NULL AND w1_se > 0
        ) ms
        JOIN kobis_movie_genres kmg ON ms.kobis_movie_cd = kmg.kobis_movie_cd
        WHERE kmg.genre_nm IN ({TARGET_GENRES})
        GROUP BY kmg.genre_nm
        ORDER BY avg_w1_se DESC
    """)
    rows = db.execute(query, {"cutoff_from": SINCE_2015, "cutoff_to": UNTIL_2025}).fetchall()

    genres = []
    for r in rows:
        w1 = float(r[1]) if r[1] else 0.0
        w2 = float(r[2]) if r[2] else 0.0
        retention = round((w2 / w1 * 100), 1) if w1 > 0 else 0.0
        genres.append({
            "genre_nm":       r[0],
            "avg_w1_se":      round(w1, 3),
            "avg_w2_se":      round(w2, 3),
            "retention_rate": retention,
            "movie_count":    int(r[3]),
        })

    return {"genres": genres}


# ─────────────────────────────────────────────────────────────
#  [NEW] A. 장르 선호도 10년 추이
# ─────────────────────────────────────────────────────────────
@router.get("/genre-preference")
def get_genre_preference(
    genre: Optional[str] = Query(None, description="장르명"),
    db: Session = Depends(get_db)
):
    """
    장르 선호도 = 특정 장르 연간 총관객 / 전체 연간 총관객 × 100  (2015~2025)
    + 연도별 TOP 영화 (스파이크 설명용)
    + 회귀분석 (기울기, R²)
    인사이트: 꾸준히 성장하는 장르는 없고, 대박 영화가 해당 장르 점유율을 좌우
    """
    # ── 장르별 캐시 (key: 장르명 또는 "__all__") ─────────────────────
    cache_key = genre if genre else "__all__"
    if cache_key in _CACHE.get("genre_preference", {}):
        return _CACHE["genre_preference"][cache_key]

    share_query = text(f"""
        SELECT
            YEAR(STR_TO_DATE(d.target_dt, '%Y%m%d')) AS year,
            kmg.genre_nm,
            SUM(d.audi_cnt) AS genre_audi
        FROM kobis_daily_boxoffice d
        JOIN kobis_movie_genres kmg ON d.kobis_movie_cd = kmg.kobis_movie_cd
        WHERE d.audi_cnt > 0
          AND d.target_dt >= :from_dt
          AND d.target_dt <= :to_dt
          AND kmg.genre_nm IN ({TARGET_GENRES})
        GROUP BY year, kmg.genre_nm
    """)
    df = pd.read_sql(share_query, db.bind, params={"from_dt": SINCE_2015, "to_dt": UNTIL_2025})
    if df.empty:
        return {"genre": genre or "전체", "years": [], "share_data": [],
                "all_genres_share": {}, "top_movies": []}

    df['genre_audi'] = df['genre_audi'].astype(float)
    df['year'] = df['year'].astype(int)

    year_total = df.groupby('year')['genre_audi'].sum().rename('year_total')
    df = df.join(year_total, on='year')
    df['share'] = (df['genre_audi'] / df['year_total'].clip(lower=1) * 100).round(2)

    years = sorted(df['year'].unique().tolist())

    all_genres_share: dict = {}
    for g_nm, gdf in df.groupby('genre_nm'):
        sm = dict(zip(gdf['year'], gdf['share']))
        all_genres_share[g_nm] = [round(sm.get(y, 0.0), 2) for y in years]

    selected_share: list = []
    regression_line: list = []
    trend_coef = 0.0
    r_squared = 0.0

    if genre:
        gdf = df[df['genre_nm'] == genre].sort_values('year')
        sm = dict(zip(gdf['year'].astype(int), gdf['share']))
        selected_share = [round(sm.get(y, 0.0), 2) for y in years]
        x_all = np.arange(len(years), dtype=float)
        y_sh = np.array(selected_share)
        mask = y_sh > 0
        if mask.sum() >= 3:
            sl, ic, r, _, _ = stats.linregress(x_all[mask], y_sh[mask])
            trend_coef = round(float(sl), 4)
            r_squared = round(float(r ** 2), 4)
            regression_line = [round(float(ic + sl * xi), 2) for xi in x_all]
        else:
            regression_line = [0.0] * len(years)

    gf = "AND kmg.genre_nm = :genre" if genre else f"AND kmg.genre_nm IN ({TARGET_GENRES})"
    tp: dict = {"from_dt": SINCE_2015, "to_dt": UNTIL_2025}
    if genre:
        tp["genre"] = genre

    # ── 연도별 TOP 영화: open_dt 기준 개봉 연도로 집계 ──────────
    # target_dt 기준이면 장기상영·재개봉 영화가 다음 해에도 1위로 잡히는 문제 발생
    top_q = text(f"""
        SELECT
            YEAR(STR_TO_DATE(MIN(d.open_dt), '%Y-%m-%d')) AS open_year,
            kmg.genre_nm,
            d.kobis_movie_cd,
            MIN(d.movie_nm)  AS movie_nm,
            MAX(d.audi_acc)  AS total_audi
        FROM kobis_daily_boxoffice d
        JOIN kobis_movie_genres kmg ON d.kobis_movie_cd = kmg.kobis_movie_cd
        WHERE d.audi_cnt > 0
          AND NULLIF(d.open_dt, '') IS NOT NULL
          AND d.target_dt >= :from_dt
          AND d.target_dt <= :to_dt
          {gf}
        GROUP BY kmg.genre_nm, d.kobis_movie_cd
        HAVING open_year BETWEEN 2015 AND 2025
        ORDER BY kmg.genre_nm, open_year, total_audi DESC
    """)
    top_df = pd.read_sql(top_q, db.bind, params=tp)
    top_movies: list = []
    if not top_df.empty:
        top_df['total_audi'] = top_df['total_audi'].astype(float)
        top_df['open_year']  = top_df['open_year'].astype(int)
        sl_lookup = df.set_index(['year', 'genre_nm'])['share'].to_dict()
        # 개봉 연도·장르별 TOP 1
        top1 = (
            top_df.sort_values(['open_year', 'genre_nm', 'total_audi'], ascending=[True, True, False])
                  .groupby(['open_year', 'genre_nm']).first().reset_index()
        )
        for _, row in top1.iterrows():
            y, g = int(row['open_year']), str(row['genre_nm'])
            top_movies.append({
                "year":       y,
                "genre_nm":   g,
                "movie_nm":   str(row['movie_nm']) if pd.notna(row['movie_nm']) else "-",
                "total_audi": int(row['total_audi']),
                "share":      round(float(sl_lookup.get((y, g), 0.0)), 2),
            })

    trend_label = "상승 추세 ↑" if trend_coef >= 0.1 else ("하락 추세 ↓" if trend_coef <= -0.1 else "불규칙 →")
    data_pattern = (
        "불규칙 (개별 대작 의존)" if r_squared < 0.3
        else ("약한 추세" if r_squared < 0.6 else "뚜렷한 추세")
    )

    # ── 중위값 기반 상대 효율 지수 ────────────────────────────────
    # median(선택장르 영화 누적관객, 연도) / median(전체 대상장르 영화 누적관객, 연도)
    # 1.0 = 시장 평균, >1.0 = 평균 이상 경쟁력, <1.0 = 평균 이하
    median_index:           list = []
    median_regression_line: list = []
    median_trend_coef_m   = 0.0
    median_r_squared_m    = 0.0

    if genre:
        med_q = text(f"""
            SELECT
                YEAR(STR_TO_DATE(MIN(d.open_dt), '%Y-%m-%d')) AS open_year,
                kmg.genre_nm,
                MAX(d.audi_acc) AS total_audi
            FROM kobis_daily_boxoffice d
            JOIN kobis_movie_genres kmg ON d.kobis_movie_cd = kmg.kobis_movie_cd
            WHERE d.audi_cnt > 0
              AND NULLIF(d.open_dt, '') IS NOT NULL
              AND d.target_dt >= :from_dt
              AND d.target_dt <= :to_dt
              AND kmg.genre_nm IN ({TARGET_GENRES})
            GROUP BY kmg.genre_nm, d.kobis_movie_cd
            HAVING open_year BETWEEN 2015 AND 2025
              AND total_audi >= 10000
        """)
        med_df = pd.read_sql(med_q, db.bind, params={"from_dt": SINCE_2015, "to_dt": UNTIL_2025})

        if not med_df.empty:
            med_df['total_audi'] = med_df['total_audi'].astype(float)
            med_df['open_year']  = med_df['open_year'].astype(int)

            all_med   = med_df.groupby('open_year')['total_audi'].median()
            genre_med = med_df[med_df['genre_nm'] == genre].groupby('open_year')['total_audi'].median()

            idx_vals: list = []
            for y in years:
                gm = genre_med.get(y)
                am = all_med.get(y)
                if gm is not None and am is not None and float(am) > 0:
                    idx_vals.append(round(float(gm) / float(am), 3))
                else:
                    idx_vals.append(None)
            median_index = idx_vals

            valid_pairs = [(i, v) for i, v in enumerate(idx_vals) if v is not None]
            if len(valid_pairs) >= 3:
                xr = np.array([p[0] for p in valid_pairs], dtype=float)
                yr = np.array([p[1] for p in valid_pairs], dtype=float)
                sl_m, ic_m, r_m, _, _ = stats.linregress(xr, yr)
                median_trend_coef_m = round(float(sl_m), 4)
                median_r_squared_m  = round(float(r_m ** 2), 4)
                median_regression_line = [
                    round(float(ic_m + sl_m * i), 3) for i in range(len(years))
                ]
            else:
                median_regression_line = [None] * len(years)

    result = {
        "genre": genre or "전체",
        "years": years,
        "share_data": selected_share,
        "regression_line": regression_line,
        "trend_coef": trend_coef,
        "r_squared": r_squared,
        "trend_label": trend_label,
        "data_pattern": data_pattern,
        "all_genres_share": all_genres_share,
        "top_movies": top_movies,
        "median_index":           median_index,
        "median_regression_line": median_regression_line,
        "median_trend_coef":      median_trend_coef_m,
        "median_r_squared":       median_r_squared_m,
    }

    # ── 결과 캐시 저장 ────────────────────────────────────────────
    if "genre_preference" not in _CACHE:
        _CACHE["genre_preference"] = {}
    _CACHE["genre_preference"][cache_key] = result
    return result


# ─────────────────────────────────────────────────────────────
#  [NEW] B. 주차별 관객 효율성
# ─────────────────────────────────────────────────────────────
@router.get("/weekly-audience")
def get_weekly_audience(db: Session = Depends(get_db)):
    """
    주차별 관객 효율성 분석
    - W1~W6 관객수가 누적 총관객의 몇%인지 (영화별 평균)
    - 입소문(WOM) 영화군 vs 일반 영화군 SE 감쇠 패턴 비교
    """
    if 'weekly_audience' in _CACHE: return _CACHE['weekly_audience']
    wk_q = text("""
        SELECT
            d.kobis_movie_cd,
            FLOOR(DATEDIFF(
                STR_TO_DATE(d.target_dt, '%Y%m%d'),
                STR_TO_DATE(d.open_dt,   '%Y-%m-%d')
            ) / 7) + 1             AS week_number,
            SUM(d.audi_cnt)        AS week_audi,
            SUM(d.show_cnt)        AS week_shows
        FROM kobis_daily_boxoffice d
        WHERE d.audi_cnt > 0
          AND d.show_cnt > 0
          AND NULLIF(d.open_dt, '') IS NOT NULL
          AND d.target_dt >= :from_dt
        GROUP BY d.kobis_movie_cd, week_number
        HAVING week_number BETWEEN 1 AND 8
    """)
    wk_df = pd.read_sql(wk_q, db.bind, params={"from_dt": SINCE_2015})

    tot_q = text("""
        SELECT kobis_movie_cd, MAX(audi_acc) AS total_audi
        FROM kobis_daily_boxoffice
        WHERE audi_acc > 0
          AND target_dt >= :from_dt
        GROUP BY kobis_movie_cd
    """)
    tot_df = pd.read_sql(tot_q, db.bind, params={"from_dt": SINCE_2015})

    if wk_df.empty or tot_df.empty:
        return {"total_movies": 0, "weekly_stats": [], "w1w2_pct": 0, "wom": {}, "normal": {}}

    wk_df['week_audi']  = wk_df['week_audi'].astype(float)
    wk_df['week_shows'] = wk_df['week_shows'].astype(float)
    wk_df['SE']         = (wk_df['week_audi'] / wk_df['week_shows'].clip(lower=1)).round(4)
    tot_df['total_audi'] = tot_df['total_audi'].astype(float)

    merged = wk_df.merge(tot_df, on='kobis_movie_cd')
    merged = merged[merged['total_audi'] >= 10000]
    merged['pct'] = (merged['week_audi'] / merged['total_audi'].clip(lower=1) * 100).clip(0, 100)

    total_movies = int(merged['kobis_movie_cd'].nunique())

    # ── 주차별 평균 관객 비중 (올바른 방식) ──────────────────────
    # 각 영화의 없는 주차를 0으로 채운 뒤 평균 → 합산 시 100% 수렴
    # 기존 방식(주차별 있는 영화만 평균)은 모집단이 달라 합산 시 100% 초과 발생
    all_movie_ids = merged['kobis_movie_cd'].unique()
    pct_pivot = (
        merged[merged['week_number'] <= 8]
        .pivot_table(index='kobis_movie_cd', columns='week_number', values='pct', aggfunc='sum')
        .reindex(index=all_movie_ids)
        .fillna(0)  # 데이터 없는 주차 → 0으로 처리
    )
    se_pivot = (
        merged[merged['week_number'] <= 8]
        .pivot_table(index='kobis_movie_cd', columns='week_number', values='SE', aggfunc='mean')
        .reindex(index=all_movie_ids)
        .fillna(0)
    )

    weekly_stats: list = []
    cum_pct = 0.0
    for wn in range(1, 7):  # W1~W6 표시
        if wn not in pct_pivot.columns:
            continue
        avg_pct = float(pct_pivot[wn].mean())
        cum_pct += avg_pct
        weekly_stats.append({
            "week_number": int(wn),
            "avg_pct": round(avg_pct, 1),
            "avg_se": round(float(se_pivot[wn][se_pivot[wn] > 0].mean()), 3),
            "avg_cumulative_pct": round(min(cum_pct, 100.0), 1),
            "movie_count": int((pct_pivot[wn] > 0).sum()),
        })

    # 7주차+ 버킷: 영화별 W1~W6 합산 후 나머지를 평균 → W1~W6 + 7주차+ = 100%
    w1_to_w6_cols = [c for c in range(1, 7) if c in pct_pivot.columns]
    w7plus_per_movie = (100 - pct_pivot[w1_to_w6_cols].sum(axis=1)).clip(lower=0)
    w7plus_avg = float(w7plus_per_movie.mean())
    cum_pct += w7plus_avg
    weekly_stats.append({
        "week_number": 99,          # 99 = "7주차+" 마커
        "avg_pct": round(w7plus_avg, 1),
        "avg_se": 0.0,
        "avg_cumulative_pct": round(min(cum_pct, 100.0), 1),
        "movie_count": int((w7plus_per_movie > 0).sum()),
    })

    w1w2_pct = round(sum(s['avg_pct'] for s in weekly_stats if s['week_number'] in (1, 2)), 1)

    # ── 입소문 분류: 멀티플라이어 상위 20% ───────────────────────
    # 멀티플라이어 = 총관객 / 1주차 관객 → 개봉 후 가장 많이 성장한 영화
    # 할리우드 box office 분석에서 실제로 사용하는 "leg(레그)" 개념
    w1_a  = merged[merged['week_number'] == 1][['kobis_movie_cd', 'week_audi']].rename(columns={'week_audi': 'W1_audi'})
    w12_a = w1_a.merge(tot_df, on='kobis_movie_cd')
    w12_a['multiplier'] = (
        w12_a['total_audi'] / w12_a['W1_audi'].clip(lower=1)
    ).clip(upper=50)

    # 상위 20% = 80th percentile 이상
    threshold_mult = float(np.percentile(w12_a['multiplier'].dropna(), 80))
    wom_ids    = set(w12_a[w12_a['multiplier'] >= threshold_mult]['kobis_movie_cd'].tolist())
    normal_ids = set(w12_a[w12_a['multiplier'] <  threshold_mult]['kobis_movie_cd'].tolist())

    def weekly_pattern(ids: set) -> dict:
        if not ids:
            return {"movie_count": 0, "pct_of_total": 0, "weekly_pattern": [], "avg_multiplier": 0.0}
        # 해당 그룹 영화의 pivot (없는 주차 0 처리)
        grp_pivot = pct_pivot.reindex(index=list(ids)).fillna(0)
        pattern = []
        for wn in range(1, 7):
            if wn not in grp_pivot.columns:
                break
            pattern.append({
                "week_number": int(wn),
                "avg_pct":     round(float(grp_pivot[wn].mean()), 1),
            })
        grp      = w12_a[w12_a['kobis_movie_cd'].isin(ids)]
        avg_mult = float(grp['multiplier'].mean()) if not grp.empty else 0.0
        return {
            "movie_count":    len(ids),
            "pct_of_total":   round(len(ids) / total_movies * 100, 1) if total_movies else 0,
            "weekly_pattern": pattern,
            "avg_multiplier": round(avg_mult, 2),
        }

    _CACHE['weekly_audience'] = {
        "total_movies":       total_movies,
        "weekly_stats":       weekly_stats,
        "w1w2_pct":           w1w2_pct,
        "wom_threshold_mult": round(threshold_mult, 2),
        "wom":    weekly_pattern(wom_ids),
        "normal": weekly_pattern(normal_ids),
    }
    return _CACHE['weekly_audience']


# ─────────────────────────────────────────────────────────────
#  [NEW] C. 개봉 요일 전략 분석
# ─────────────────────────────────────────────────────────────
@router.get("/opening-day")
def get_opening_day(db: Session = Depends(get_db)):
    """
    개봉 요일별 편수 분포 + W1 SE / 멀티플라이어 비교
    가설: 수/목 개봉이 관행인데, 실제로 효율적인가?
    """
    if 'opening_day' in _CACHE: return _CACHE['opening_day']
    q = text("""
        SELECT
            sub.open_dow,
            COUNT(*)                                                         AS movie_count,
            AVG(sub.w1_audi)                                                 AS avg_w1_audi,
            AVG(sub.total_audi)                                              AS avg_total_audi,
            AVG(sub.w1_audi / NULLIF(sub.w1_shows, 0))                       AS avg_w1_se,
            AVG(CASE WHEN sub.w1_audi > 0 THEN sub.total_audi / sub.w1_audi END) AS avg_multiplier
        FROM (
            SELECT
                d.kobis_movie_cd,
                DAYOFWEEK(STR_TO_DATE(MIN(d.open_dt), '%Y-%m-%d'))           AS open_dow,
                SUM(CASE WHEN DATEDIFF(
                    STR_TO_DATE(d.target_dt,'%Y%m%d'),
                    STR_TO_DATE(d.open_dt,  '%Y-%m-%d')
                ) BETWEEN 0 AND 6 THEN d.audi_cnt ELSE 0 END)               AS w1_audi,
                SUM(CASE WHEN DATEDIFF(
                    STR_TO_DATE(d.target_dt,'%Y%m%d'),
                    STR_TO_DATE(d.open_dt,  '%Y-%m-%d')
                ) BETWEEN 0 AND 6 THEN d.show_cnt ELSE 0 END)               AS w1_shows,
                MAX(d.audi_acc)                                              AS total_audi
            FROM kobis_daily_boxoffice d
            WHERE d.audi_cnt > 0
              AND NULLIF(d.open_dt, '') IS NOT NULL
              AND d.target_dt >= :from_dt
            GROUP BY d.kobis_movie_cd
            HAVING total_audi >= 10000 AND open_dow IS NOT NULL
        ) sub
        GROUP BY sub.open_dow
        ORDER BY sub.open_dow
    """)
    rows = db.execute(q, {"from_dt": SINCE_2015}).fetchall()

    if not rows:
        return {"total_movies": 0, "days": [], "insight": "데이터 없음"}

    total = sum(int(r[1]) for r in rows) or 1
    days = []
    for r in rows:
        dow  = int(r[0])
        cnt  = int(r[1])
        days.append({
            "open_dow":       dow,
            "day_name":       DAY_NAMES.get(dow, "?"),
            "movie_count":    cnt,
            "open_ratio":     round(cnt / total * 100, 1),
            "avg_w1_audi":    round(float(r[2]) if r[2] else 0, 0),
            "avg_total_audi": round(float(r[3]) if r[3] else 0, 0),
            "avg_w1_se":      round(float(r[4]) if r[4] else 0, 3),
            "avg_multiplier": round(float(r[5]) if r[5] else 0, 2),
        })

    dominant  = max(days, key=lambda x: x['movie_count'])
    best_se   = max(days, key=lambda x: x['avg_w1_se'])
    wed_thu_r = sum(d['open_ratio'] for d in days if d['open_dow'] in (4, 5))
    convention_proven = best_se['open_dow'] in (4, 5)

    if convention_proven:
        insight = (f"수/목 개봉 관행이 데이터로 증명됨 — "
                   f"{best_se['day_name']}요일 W1 SE({best_se['avg_w1_se']:.2f})가 가장 높음")
    else:
        insight = (f"수/목 개봉은 관행({wed_thu_r:.0f}%)이나, "
                   f"W1 효율은 {best_se['day_name']}요일({best_se['avg_w1_se']:.2f})이 더 높음")

    _CACHE['opening_day'] = {
        "total_movies":        total,
        "days":                days,
        "dominant_day":        dominant['day_name'],
        "dominant_day_dow":    dominant['open_dow'],
        "dominant_ratio":      dominant['open_ratio'],
        "wed_thu_ratio":       round(wed_thu_r, 1),
        "best_efficiency_day": best_se['day_name'],
        "best_efficiency_dow": best_se['open_dow'],
        "convention_proven":   convention_proven,
        "insight":             insight,
    }
    return _CACHE['opening_day']


# ─────────────────────────────────────────────────────────────
#  [NEW] D. 스크린 전략 변화 (코로나 전후 비교)
# ─────────────────────────────────────────────────────────────
@router.get("/screen-strategy")
def get_screen_strategy(db: Session = Depends(get_db)):
    """
    코로나 전(2015~2019) vs 코로나 후(2022~현재)
    스크린수 ↔ SE 상관관계 변화 분석
    가설: OTT 성장 이후 스크린 독과점 효율이 약화됐을 것
    """
    if 'screen_strategy' in _CACHE: return _CACHE['screen_strategy']
    q = text("""
        SELECT
            d.kobis_movie_cd,
            MIN(d.movie_nm)     AS movie_nm,
            MIN(d.open_dt)      AS open_dt,
            CASE
                WHEN MIN(d.open_dt) < '2020-01-01' THEN 'pre_covid'
                WHEN MIN(d.open_dt) >= '2022-01-01' THEN 'post_covid'
                ELSE 'covid'
            END                 AS era,
            ROUND(AVG(d.scrn_cnt), 0)                              AS avg_scrn,
            ROUND(SUM(d.audi_cnt) / NULLIF(SUM(d.show_cnt),0), 3) AS overall_se,
            MAX(d.audi_acc)     AS total_audi
        FROM kobis_daily_boxoffice d
        WHERE d.audi_cnt > 0
          AND d.show_cnt > 0
          AND NULLIF(d.open_dt, '') IS NOT NULL
          AND d.target_dt >= :from_dt
        GROUP BY d.kobis_movie_cd
        HAVING era != 'covid'
           AND avg_scrn    > 0
           AND total_audi  >= 10000
           AND overall_se  IS NOT NULL
    """)
    df = pd.read_sql(q, db.bind, params={"from_dt": SINCE_2015})
    if df.empty:
        return {"pre_covid": {}, "post_covid": {}, "insight": "데이터 없음"}

    df['avg_scrn']   = df['avg_scrn'].astype(float)
    df['overall_se'] = df['overall_se'].astype(float)
    df['total_audi'] = df['total_audi'].astype(float)

    # 아웃라이어 제거 (상위 1%)
    se_cap   = df['overall_se'].quantile(0.99)
    scrn_cap = df['avg_scrn'].quantile(0.99)
    df = df[(df['overall_se'] <= se_cap) & (df['avg_scrn'] <= scrn_cap)]

    def build_era(edf: pd.DataFrame, label: str) -> dict:
        if edf.empty:
            return {}
        corr_val, p_val = (
            stats.pearsonr(edf['avg_scrn'], edf['overall_se'])
            if len(edf) >= 5 else (0.0, 1.0)
        )
        bins       = [0, 100, 300, 600, 99999]
        labels_bin = ['~100', '101~300', '301~600', '600+']
        edf = edf.copy()
        edf['scrn_range'] = pd.cut(edf['avg_scrn'], bins=bins, labels=labels_bin)
        by_range = []
        for rng in labels_bin:
            sub = edf[edf['scrn_range'] == rng]
            if sub.empty:
                continue
            by_range.append({
                "range":       rng,
                "avg_se":      round(float(sub['overall_se'].mean()), 3),
                "movie_count": int(len(sub)),
            })
        sample_df = edf.sample(min(250, len(edf)), random_state=42).sort_values('avg_scrn')
        scatter = [
            {
                "scrn":     round(float(r['avg_scrn']), 0),
                "se":       round(float(r['overall_se']), 3),
                "movie_nm": str(r['movie_nm']) if pd.notna(r['movie_nm']) else "-",
            }
            for _, r in sample_df.iterrows()
        ]
        return {
            "era_label":   label,
            "movie_count": int(len(edf)),
            "correlation": round(float(corr_val), 3),
            "p_value":     round(float(p_val), 4),
            "avg_scrn":    round(float(edf['avg_scrn'].mean()), 0),
            "avg_se":      round(float(edf['overall_se'].mean()), 3),
            "by_range":    by_range,
            "scatter":     scatter,
        }

    pre_data  = build_era(df[df['era'] == 'pre_covid'],  "코로나 이전 (2015~2019)")
    post_data = build_era(df[df['era'] == 'post_covid'], "코로나 이후 (2022~현재)")

    corr_change = round(
        (post_data.get('correlation', 0) - pre_data.get('correlation', 0)), 3
    )
    if abs(corr_change) < 0.05:
        insight = "코로나 전후 스크린-효율 상관관계 변화 없음 — 스크린 전략은 여전히 유효"
    elif corr_change < 0:
        insight = (f"코로나 이후 스크린-효율 상관관계 약화 (Δ{corr_change:+.2f}) "
                   f"— 대규모 스크린 확보의 효율이 감소하는 추세")
    else:
        insight = (f"코로나 이후 스크린-효율 상관관계 강화 (Δ{corr_change:+.2f}) "
                   f"— 스크린 전략이 더욱 중요해진 추세")

    _CACHE['screen_strategy'] = {
        "pre_covid":         pre_data,
        "post_covid":        post_data,
        "correlation_change": corr_change,
        "insight":           insight,
    }
    return _CACHE['screen_strategy']


# ─────────────────────────────────────────────────────────────
#  [NEW] D-2. 스크린 전략 변화 (W1+W2 SE 기준)
# ─────────────────────────────────────────────────────────────
@router.get("/screen-strategy-w1w2")
def get_screen_strategy_w1w2(db: Session = Depends(get_db)):
    """
    코로나 전(2015~2019) vs 코로나 후(2022~현재)
    스크린수 ↔ W1+W2 SE 상관관계 변화 분석
    W1+W2 SE = 개봉 후 0~13일(2주차까지) 합산 SE
    """
    if 'screen_strategy_w1w2' in _CACHE: return _CACHE['screen_strategy_w1w2']
    q = text("""
        SELECT *
        FROM (
            SELECT
                d.kobis_movie_cd,
                MIN(d.movie_nm)     AS movie_nm,
                MIN(d.open_dt)      AS open_dt,
                CASE
                    WHEN MIN(d.open_dt) < '2020-01-01' THEN 'pre_covid'
                    WHEN MIN(d.open_dt) >= '2022-01-01' THEN 'post_covid'
                    ELSE 'covid'
                END                 AS era,
                ROUND(AVG(
                    CASE
                        WHEN DATEDIFF(
                            STR_TO_DATE(d.target_dt, '%Y%m%d'),
                            STR_TO_DATE(d.open_dt,   '%Y-%m-%d')
                        ) BETWEEN 0 AND 13 THEN d.scrn_cnt
                        ELSE NULL
                    END
                ), 0)               AS avg_scrn,
                ROUND(
                    SUM(CASE
                        WHEN DATEDIFF(
                            STR_TO_DATE(d.target_dt, '%Y%m%d'),
                            STR_TO_DATE(d.open_dt,   '%Y-%m-%d')
                        ) BETWEEN 0 AND 13 THEN d.audi_cnt
                        ELSE 0
                    END)
                    /
                    NULLIF(SUM(CASE
                        WHEN DATEDIFF(
                            STR_TO_DATE(d.target_dt, '%Y%m%d'),
                            STR_TO_DATE(d.open_dt,   '%Y-%m-%d')
                        ) BETWEEN 0 AND 13 THEN d.show_cnt
                        ELSE 0
                    END), 0)
                , 3)                AS w1w2_se,
                MAX(d.audi_acc)     AS total_audi
            FROM kobis_daily_boxoffice d
            WHERE d.audi_cnt > 0
              AND d.show_cnt > 0
              AND d.open_dt IS NOT NULL
              AND d.open_dt != ''
              AND d.target_dt >= :from_dt
            GROUP BY d.kobis_movie_cd
        ) t
        WHERE t.era != 'covid'
          AND t.avg_scrn    > 0
          AND t.total_audi  >= 10000
          AND t.w1w2_se     IS NOT NULL
    """)
    df = pd.read_sql(q, db.bind, params={"from_dt": SINCE_2015})
    if df.empty:
        return {"pre_covid": {}, "post_covid": {}, "insight": "데이터 없음"}

    df['avg_scrn'] = df['avg_scrn'].astype(float)
    df['w1w2_se']  = df['w1w2_se'].astype(float)
    df['total_audi'] = df['total_audi'].astype(float)

    # 아웃라이어 제거 (상위 1%)
    se_cap   = df['w1w2_se'].quantile(0.99)
    scrn_cap = df['avg_scrn'].quantile(0.99)
    df = df[(df['w1w2_se'] <= se_cap) & (df['avg_scrn'] <= scrn_cap)]

    def build_era(edf: pd.DataFrame, label: str) -> dict:
        if edf.empty:
            return {}
        corr_val, p_val = (
            stats.pearsonr(edf['avg_scrn'], edf['w1w2_se'])
            if len(edf) >= 5 else (0.0, 1.0)
        )
        bins       = [0, 100, 300, 600, 99999]
        labels_bin = ['~100', '101~300', '301~600', '600+']
        edf = edf.copy()
        edf['scrn_range'] = pd.cut(edf['avg_scrn'], bins=bins, labels=labels_bin)
        by_range = []
        for rng in labels_bin:
            sub = edf[edf['scrn_range'] == rng]
            if sub.empty:
                continue
            by_range.append({
                "range":       rng,
                "avg_se":      round(float(sub['w1w2_se'].mean()), 3),
                "movie_count": int(len(sub)),
            })
        sample_df = edf.sample(min(250, len(edf)), random_state=42).sort_values('avg_scrn')
        scatter = [
            {
                "scrn":     round(float(r['avg_scrn']), 0),
                "se":       round(float(r['w1w2_se']), 3),
                "movie_nm": str(r['movie_nm']) if pd.notna(r['movie_nm']) else "-",
            }
            for _, r in sample_df.iterrows()
        ]
        return {
            "era_label":   label,
            "movie_count": int(len(edf)),
            "correlation": round(float(corr_val), 3),
            "p_value":     round(float(p_val), 4),
            "avg_scrn":    round(float(edf['avg_scrn'].mean()), 0),
            "avg_se":      round(float(edf['w1w2_se'].mean()), 3),
            "by_range":    by_range,
            "scatter":     scatter,
        }

    pre_data  = build_era(df[df['era'] == 'pre_covid'],  "코로나 이전 (2015~2019)")
    post_data = build_era(df[df['era'] == 'post_covid'], "코로나 이후 (2022~현재)")

    corr_change = round(
        (post_data.get('correlation', 0) - pre_data.get('correlation', 0)), 3
    )
    if abs(corr_change) < 0.05:
        insight = "W1+W2 기준 코로나 전후 스크린-효율 상관관계 변화 없음"
    elif corr_change < 0:
        insight = (f"W1+W2 기준 코로나 이후 스크린-효율 상관관계 약화 (Δ{corr_change:+.2f})")
    else:
        insight = (f"W1+W2 기준 코로나 이후 스크린-효율 상관관계 강화 (Δ{corr_change:+.2f})")

    _CACHE['screen_strategy_w1w2'] = {
        "pre_covid":          pre_data,
        "post_covid":         post_data,
        "correlation_change": corr_change,
        "insight":            insight,
    }
    return _CACHE['screen_strategy_w1w2']


# ─────────────────────────────────────────────────────────────
#  [NEW] E. W1 내 요일별 관객 비중
# ─────────────────────────────────────────────────────────────
@router.get("/w1-day-pattern")
def get_w1_day_pattern(db: Session = Depends(get_db)):
    """
    개봉 첫 7일(W1) 내 요일별 관객 비중 분석
    - 각 영화의 W1(day_offset 0~6)을 잘라서 요일별 audi_cnt 집계
    - 영화별 W1 합계 대비 비중(%) 계산 후 평균
    - 주말(토·일) vs 평일(월~금) 비중 합산 반환
    """
    if 'w1_day_pattern' in _CACHE: return _CACHE['w1_day_pattern']
    q = text("""
        SELECT
            d.kobis_movie_cd,
            DAYOFWEEK(STR_TO_DATE(d.target_dt, '%Y%m%d')) AS dow,
            SUM(d.audi_cnt)                                AS day_audi
        FROM kobis_daily_boxoffice d
        WHERE d.open_dt IS NOT NULL AND d.open_dt != ''
          AND DATEDIFF(
                STR_TO_DATE(d.target_dt, '%Y%m%d'),
                STR_TO_DATE(d.open_dt,   '%Y-%m-%d')
              ) BETWEEN 0 AND 6
          AND d.audi_cnt > 0
          AND d.target_dt >= :from_dt
          AND d.target_dt <= :to_dt
        GROUP BY d.kobis_movie_cd,
                 DAYOFWEEK(STR_TO_DATE(d.target_dt, '%Y%m%d'))
    """)
    df = pd.read_sql(q, db.bind, params={"from_dt": SINCE_2015, "to_dt": UNTIL_2025})

    if df.empty:
        return {"day_stats": [], "weekend_pct": 0.0, "weekday_pct": 0.0, "total_movies": 0}

    # 영화별 W1 합계 → 요일별 비중(%)
    movie_totals = df.groupby('kobis_movie_cd')['day_audi'].sum().rename('w1_total')
    df = df.join(movie_totals, on='kobis_movie_cd')
    df['day_pct'] = df['day_audi'] / df['w1_total'].clip(lower=1) * 100

    # 월~일 순서로 집계
    DOW_ORDER = [2, 3, 4, 5, 6, 7, 1]   # 월화수목금토일
    day_stats = []
    for dow in DOW_ORDER:
        sub = df[df['dow'] == dow]
        if sub.empty:
            continue
        day_stats.append({
            "dow":        int(dow),
            "day_name":   DAY_NAMES[dow],
            "avg_pct":    round(float(sub['day_pct'].mean()), 1),
            "avg_audi":   round(float(sub['day_audi'].mean()), 0),
            "is_weekend": bool(dow in [1, 7]),
        })

    weekend_pct = sum(d["avg_pct"] for d in day_stats if d["dow"] in [1, 7])
    weekday_pct = sum(d["avg_pct"] for d in day_stats if d["dow"] not in [1, 7])

    _CACHE['w1_day_pattern'] = {
        "day_stats":    day_stats,
        "weekend_pct":  round(weekend_pct, 1),
        "weekday_pct":  round(weekday_pct, 1),
        "total_movies": int(df['kobis_movie_cd'].nunique()),
    }
    return _CACHE['w1_day_pattern']


# ─────────────────────────────────────────────────────────────
#  [NEW] F. W1 주말 관객 vs 최종 관객 (가설 검증 — 산점도 + 분위수)
# ─────────────────────────────────────────────────────────────
@router.get("/weekend-prediction")
def get_weekend_prediction(db: Session = Depends(get_db)):
    """
    가설 검증: '개봉 첫 주말(토·일) 관객수가 최종 누적 관객수를 결정한다'
    - W1 주말(dow=1 or 7, day_offset 0~6) 관객 합산
    - 최종 관객(MAX audi_acc)과 선형 회귀 → R² 계산
    - 산점도 데이터(최대 400샘플) + 분위수별 평균 반환
    """
    if 'weekend_prediction' in _CACHE: return _CACHE['weekend_prediction']
    q = text("""
        SELECT
            d.kobis_movie_cd,
            MIN(d.movie_nm) AS movie_nm,
            SUM(CASE
                    WHEN DAYOFWEEK(STR_TO_DATE(d.target_dt, '%Y%m%d')) IN (1, 7)
                     AND DATEDIFF(
                           STR_TO_DATE(d.target_dt, '%Y%m%d'),
                           STR_TO_DATE(d.open_dt,   '%Y-%m-%d')
                         ) BETWEEN 0 AND 6
                    THEN d.audi_cnt ELSE 0
                END)           AS w1_weekend_audi,
            MAX(d.audi_acc)    AS final_audi
        FROM kobis_daily_boxoffice d
        WHERE d.open_dt IS NOT NULL AND d.open_dt != ''
          AND d.audi_cnt > 0
          AND d.target_dt >= :from_dt
          AND d.target_dt <= :to_dt
        GROUP BY d.kobis_movie_cd
        HAVING w1_weekend_audi > 0 AND final_audi >= 10000
    """)
    df = pd.read_sql(q, db.bind, params={"from_dt": SINCE_2015, "to_dt": UNTIL_2025})

    if df.empty:
        return {"scatter": [], "r_squared": 0.0, "slope": 0.0, "intercept": 0.0,
                "regression_line": [], "quartiles": [], "total_movies": 0, "p_value": 1.0}

    df['w1_weekend_audi'] = df['w1_weekend_audi'].astype(float)
    df['final_audi']      = df['final_audi'].astype(float)

    # 극단 outlier 제거 (최종 관객 상위 0.5%)
    cap = float(df['final_audi'].quantile(0.995))
    df  = df[df['final_audi'] <= cap].copy()

    x = df['w1_weekend_audi'].values
    y = df['final_audi'].values

    slope, intercept, r_value, p_value, _ = stats.linregress(x, y)
    r_squared = float(r_value ** 2)

    # 회귀선 양 끝점 (1~99 percentile 범위)
    x_min = float(np.percentile(x, 1))
    x_max = float(np.percentile(x, 99))
    regression_line = [
        {"x": round(x_min), "y": max(0, round(float(slope * x_min + intercept)))},
        {"x": round(x_max), "y": round(float(slope * x_max + intercept))},
    ]

    # 산점도 샘플 (최대 400개)
    sample_df = df.sample(min(len(df), 400), random_state=42) if len(df) > 400 else df
    scatter = [
        {
            "x":    int(r['w1_weekend_audi']),
            "y":    int(r['final_audi']),
            "name": str(r['movie_nm']) if pd.notna(r['movie_nm']) else '-',
        }
        for _, r in sample_df.iterrows()
    ]

    # 분위수별 최종 관객 (Q1~Q4)
    df['quartile'] = pd.qcut(df['w1_weekend_audi'], q=4,
                              labels=['Q1\n하위 25%', 'Q2', 'Q3', 'Q4\n상위 25%'])
    q_stats = (
        df.groupby('quartile', observed=True)
          .agg(avg_final=('final_audi', 'mean'),
               med_final=('final_audi', 'median'),
               min_x    =('w1_weekend_audi', 'min'),
               max_x    =('w1_weekend_audi', 'max'),
               count    =('final_audi', 'count'))
          .reset_index()
    )
    quartiles = [
        {
            "label":     str(row['quartile']),
            "range":     f"{int(row['min_x']):,}~{int(row['max_x']):,}명",
            "avg_final": round(float(row['avg_final'])),
            "med_final": round(float(row['med_final'])),
            "count":     int(row['count']),
        }
        for _, row in q_stats.iterrows()
    ]

    _CACHE['weekend_prediction'] = {
        "scatter":          scatter,
        "r_squared":        round(r_squared, 4),
        "slope":            round(float(slope), 4),
        "intercept":        round(float(intercept), 0),
        "regression_line":  regression_line,
        "quartiles":        quartiles,
        "total_movies":     int(len(df)),
        "p_value":          float(p_value),
    }
    return _CACHE['weekend_prediction']

