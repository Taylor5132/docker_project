/**
 * [분석 도메인 타입 정의 v3]
 * 배급 전략 분석 API 응답 타입
 *
 * 핵심 지표 변경 이력
 *   v2: NSE = N_W1 / scrn_cnt  (정규화 스크린 효율, W1 보정 적용)
 *   v3: SE  = audi_cnt / show_cnt  (상영당 관객수, 독과점 구조 무관)
 */

// ─── 1. 장르 트렌드 분석 (시장 건강도) ──────────────────────
export interface GenreSummary {
  genre_nm:         string;
  rank:             number;
  total_audience:   number;
  avg_share:        number;        // 연평균 시장 점유율 (%)
  share_trend_coef: number;        // 점유율 트렌드 계수 (pp/year)
  total_movies:     number;
  avg_se:           number;        // 평균 상영당 관객수 (SE = audi/show_cnt)
  trend_coef:       number;        // SE 트렌드 계수 (기울기)
  r_squared:        number;        // 회귀 적합도
  latest_yoy?:      number | null; // 최근 연도 YoY 성장률 (%)
  // 하위호환
  avg_nse_w1?:      number;
  demand_supply_ratio?: number;
}

export interface GenreChartData {
  genre_nm:             string;
  // 연도별 지표 (v4 — 10년 연간)
  yearly_shares:        number[];           // 연도별 관객 점유율 (%)
  yearly_yoy:           (number | null)[];  // 연도별 YoY 성장률 (%)
  yearly_se:            number[];           // 연도별 SE
  yearly_movie_counts:  number[];           // 연도별 개봉 편수
  regression_share:     number[];           // 점유율 회귀선
  // 하위호환
  se_values?:           number[];
  regression_line?:     number[];
  shares?:              number[];
  movie_counts?:        number[];
  nse_w1_values?:       number[];
}

export interface GenreTrendResponse {
  years:      number[];            // [2015, 2016, ..., 2024]
  genres:     GenreSummary[];
  top_genres: string[];
  chart_data: GenreChartData[];
  // 하위호환
  months?:    string[];
}

// ─── 2. 최적 개봉 시기 ───────────────────────────────────────
export interface QuarterDistributionItem {
  quarter:           number;
  movie_count:       number;
  avg_total_audi:    number;       // 영화당 평균 총관객
  avg_w1_se:         number;       // 평균 W1 SE
  open_ratio:        number;       // 개봉 편수 비율 (%)
  competition_score: number;       // avg_total_audi / movie_count
  ocean_type:        string;       // 'blue'|'red'|'niche'|'avoid'
  // 하위호환
  avg_efficiency?:   number;
}

export interface MonthInBestQuarterItem {
  open_month:        number;
  quarter:           number;
  movie_count:       number;
  avg_total_audi:    number;
  avg_w1_se:         number;
  open_ratio:        number;
  competition_score: number;
  ocean_type:        string;
  // 하위호환
  avg_efficiency?:   number;
  avg_n_w1?:         number;
  avg_w1_screens?:   number;
  month?:            number;
}

export interface DayDistributionItem {
  open_dow:           number;
  day_name:           string;
  genre_open_count:   number;
  genre_open_ratio:   number;
  avg_total_audi:     number;
  avg_w1_se:          number;
  overall_avg_w1_se?: number;  // 전체 장르 요일별 avg W1 SE (비교 기준선)
  competition_score:  number;
  ocean_type:         string;
  // 하위호환
  day_of_week?:       number;
  total_movies?:      number;
  avg_efficiency?:    number;
  avg_n_w1?:          number;
  genre_efficiency?:  number;
}

export interface YearMonthItem {
  open_year:     number;
  open_month:    number;
  movie_count:   number;
  avg_w1_se:     number;
  avg_total_audi: number;
}

export interface CompetitionPeriod {
  period_label:      string;
  avg_total_audi:    number;
  movie_count:       number;
  competition_score: number;
  ocean_type:        string;
  // 하위호환
  avg_nse?:          number;
}

export interface ValidationData {
  competition_matrix: {
    quarters:             CompetitionPeriod[];
    months:               CompetitionPeriod[];
    audi_median_quarter:  number;
    count_median_quarter: number;
    audi_median_month:    number;
    count_median_month:   number;
    // 하위호환
    nse_median_quarter?:  number;
    count_median_month?:  number;
  };
}

export interface ReleaseTimingResponse {
  genre:                  string;
  analysis_basis:         string;
  total_movies_analyzed:  number;
  recommendations: {
    quarter:              number;
    quarter_label:        string;
    quarter_avg_audi:     number;
    quarter_competition:  number;
    ocean_type:           string;
    month:                number;
    month_avg_audi:       number;
    month_competition:    number;
    day:                  string;
    day_of_week:          number;
    day_reason:           'both' | 'efficiency';
    genre_popular_day:    string;
    day_ocean_type:       string;
    is_blue_ocean:        boolean;
    // 하위호환
    quarter_efficiency?:  number;
    month_efficiency?:    number;
    day_efficiency?:      number;
  };
  quarter_distribution:  QuarterDistributionItem[];
  month_in_best_quarter: MonthInBestQuarterItem[];
  day_distribution:      DayDistributionItem[];
  year_month_matrix?:    YearMonthItem[];        // 연도×월 SE 히트맵 데이터
  validation:            ValidationData;
}

// ─── 3. 주차별 SE 잔존율 + 스크린 전략 ──────────────────────
// W2_retention = W2_SE / W1_SE × 100  (잔존율, 높을수록 좋음)
export interface WeeklyAvgItem {
  week_number:   number;
  avg_audience:  number;
  avg_SE:        number;           // 주차별 평균 SE (상영당 관객수)
  avg_show_cnt?: number;           // 주차별 평균 상영 횟수 (show_cnt)
  avg_scrn_cnt:  number;
  movie_count:   number;
  // 하위호환
  avg_NSE?:      number;
  avg_SEDR?:     number;
}

export interface DropRateResponse {
  genre:          string;
  analysis_basis?: string;
  sample_movies:  number;
  weekly_avg:     WeeklyAvgItem[];
  correlation: {
    coefficient:    number | null;
    p_value:        number | null;
    is_significant: boolean;
    interpretation?: string;
  };
  threshold_analysis: {
    avg_retention_when_reduced:    number | null;   // 스크린 축소 시 평균 W2 잔존율
    avg_retention_when_maintained: number | null;   // 스크린 유지 시 평균 W2 잔존율
    percentile_30_threshold:       number;          // 하위 30% 잔존율 임계값
    percentile_70_threshold:       number;          // 상위 30% 잔존율 임계값
    screen_reduce_count:           number;
    screen_maintain_count:         number;
    // 하위호환
    avg_sedr_when_reduced?:    number | null;
    avg_sedr_when_maintained?: number | null;
    percentile_30_threshold?:  number;
    percentile_70_threshold?:  number;
  };
  strategies: {
    maintain_screen: { condition: string; threshold: number; action: string; ott_transition: string; interpretation?: string };
    gradual_reduce:  { condition: string; threshold: number; action: string; ott_transition: string; interpretation?: string };
    early_reduce:    { condition: string; threshold: number; action: string; ott_transition: string; interpretation?: string };
  };
}

// ─── 4. 최종 배급 전략 ───────────────────────────────────────
export interface RevenueScenario {
  optimistic:   number;
  base:         number;
  conservative: number;
}

export interface DistributionStrategyItem {
  genre_nm:          string;
  movie_count:       number;
  avg_total_audi:    number;       // 영화당 평균 총관객
  avg_w2_retention:  number;       // 평균 W2 SE 잔존율 (%)
  avg_screen_count:  number;
  screen_strategy:   '유지' | '점진 축소' | '조기 축소';
  screen_desc:       string;
  ott_strategy:      string;
  revenue_scenario:  RevenueScenario;
  // 하위호환
  avg_sedr_w12?:     number;
}

export interface DistributionStrategyResponse {
  genre:                  string;
  top_recommended_genres: string[];
  strategies:             DistributionStrategyItem[];
  analysis_period:        string;
  analysis_basis?:        string;
}

// ─── 5. 장르×월 SE 히트맵 ─────────────────────────────────────
export interface GenreMonthHeatmapItem {
  genre_nm:    string;
  month:       number;   // 1~12
  avg_se:      number;
  movie_count: number;
}

export interface GenreMonthHeatmapResponse {
  genres:  string[];
  months:  number[];   // [1,2,...,12]
  heatmap: GenreMonthHeatmapItem[];
}

// ─── 6. 전 장르 W1/W2 SE 비교 (슬로프 차트 + 4분면) ──────────
export interface GenreWeeklyItem {
  genre_nm:       string;
  avg_w1_se:      number;
  avg_w2_se:      number;
  retention_rate: number;   // W2/W1 × 100
  movie_count:    number;
}

export interface GenreWeeklyComparisonResponse {
  genres: GenreWeeklyItem[];
}

// ─── [NEW] A. 장르 선호도 10년 추이 ─────────────────────────
export interface TopMovieItem {
  year:       number;
  genre_nm:   string;
  movie_nm:   string;
  total_audi: number;
  share:      number;
}

export interface GenrePreferenceResponse {
  genre:                   string;
  years:                   number[];
  share_data:              number[];
  regression_line:         number[];
  trend_coef:              number;
  r_squared:               number;
  trend_label:             string;
  data_pattern:            string;
  all_genres_share:        Record<string, number[]>;
  top_movies:              TopMovieItem[];
  // 중위값 상대 효율 지수
  median_index?:           (number | null)[];
  median_regression_line?: (number | null)[];
  median_trend_coef?:      number;
  median_r_squared?:       number;
}

// ─── [NEW] B. 주차별 관객 효율성 ────────────────────────────
export interface WeeklyStatItem {
  week_number:        number;
  avg_pct:            number;
  avg_se:             number;
  avg_cumulative_pct: number;
  movie_count:        number;
}

export interface WomPatternItem {
  week_number: number;
  avg_pct:     number;   // 누적 총관객 대비 해당 주차 관객 비중 (%)
}

export interface WomGroup {
  movie_count:    number;
  pct_of_total:   number;
  weekly_pattern: WomPatternItem[];
  avg_multiplier: number;  // 총관객 / 1주차 관객 평균 배수
}

export interface WeeklyAudienceResponse {
  total_movies:       number;
  weekly_stats:       WeeklyStatItem[];
  w1w2_pct:           number;
  wom_threshold_mult: number;  // 입소문 분류 기준: 멀티플라이어 80th percentile 값
  wom:                WomGroup;
  normal:             WomGroup;
}

// ─── [NEW] C. 개봉 요일 전략 ────────────────────────────────
export interface OpeningDayItem {
  open_dow:        number;
  day_name:        string;
  movie_count:     number;
  open_ratio:      number;
  avg_w1_audi:     number;
  avg_total_audi:  number;
  avg_w1_se:       number;
  avg_multiplier:  number;
}

export interface OpeningDayResponse {
  total_movies:        number;
  days:                OpeningDayItem[];
  dominant_day:        string;
  dominant_day_dow:    number;
  dominant_ratio:      number;
  wed_thu_ratio:       number;
  best_efficiency_day: string;
  best_efficiency_dow: number;
  convention_proven:   boolean;
  insight:             string;
}

// ─── [NEW] E. W1 요일별 관객 비중 ────────────────────────────
export interface W1DayStatItem {
  dow:        number;
  day_name:   string;
  avg_pct:    number;
  avg_audi:   number;
  is_weekend: boolean;
}

export interface W1DayPatternResponse {
  day_stats:    W1DayStatItem[];
  weekend_pct:  number;
  weekday_pct:  number;
  total_movies: number;
}

// ─── [NEW] F. W1 주말 관객 vs 최종 관객 (가설 검증) ─────────
export interface PredictionScatterPoint {
  x:    number;
  y:    number;
  name: string;
}

export interface QuartileItem {
  label:     string;
  range:     string;
  avg_final: number;
  med_final: number;
  count:     number;
}

export interface WeekendPredictionResponse {
  scatter:         PredictionScatterPoint[];
  r_squared:       number;
  slope:           number;
  intercept:       number;
  regression_line: { x: number; y: number }[];
  quartiles:       QuartileItem[];
  total_movies:    number;
  p_value:         number;
}

// ─── [NEW] D. 스크린 전략 변화 ──────────────────────────────
export interface ScatterPoint {
  scrn:     number;
  se:       number;
  movie_nm: string;
}

export interface ByRangeItem {
  range:       string;
  avg_se:      number;
  movie_count: number;
}

export interface EraData {
  era_label:   string;
  movie_count: number;
  correlation: number;
  p_value:     number;
  avg_scrn:    number;
  avg_se:      number;
  by_range:    ByRangeItem[];
  scatter:     ScatterPoint[];
}

export interface ScreenStrategyResponse {
  pre_covid:          EraData;
  post_covid:         EraData;
  correlation_change: number;
  insight:            string;
}
