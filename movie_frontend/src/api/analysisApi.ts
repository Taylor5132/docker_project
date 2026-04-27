import instance from './instance';
import type {
  GenreTrendResponse,
  ReleaseTimingResponse,
  DropRateResponse,
  DistributionStrategyResponse,
  GenreMonthHeatmapResponse,
  GenreWeeklyComparisonResponse,
  GenrePreferenceResponse,
  WeeklyAudienceResponse,
  OpeningDayResponse,
  ScreenStrategyResponse,
  W1DayPatternResponse,
  WeekendPredictionResponse,
} from '../types/analysis';
// ScreenStrategyResponse is reused for W1+W2 endpoint (same shape)

export const analysisApi = {
  // 1. 장르 트렌드 분석
  getGenreTrend: async (): Promise<GenreTrendResponse> => {
    const response = await instance.get('/analysis/genre-trend');
    return response.data;
  },

  // 2. 최적 개봉 시기
  getReleaseTiming: async (genre: string): Promise<ReleaseTimingResponse> => {
    const response = await instance.get('/analysis/release-timing', {
      params: { genre },
    });
    return response.data;
  },

  // 3. 드롭률 기반 스크린 전략
  getDropRate: async (genre: string): Promise<DropRateResponse> => {
    const response = await instance.get('/analysis/drop-rate', {
      params: { genre },
    });
    return response.data;
  },

  // 4. 최종 배급 전략 종합
  getDistributionStrategy: async (genre: string): Promise<DistributionStrategyResponse> => {
    const response = await instance.get('/analysis/distribution-strategy', {
      params: { genre },
    });
    return response.data;
  },

  // 5. 장르×월 SE 히트맵 (2015~2025, 장르 선택 무관)
  getGenreMonthHeatmap: async (): Promise<GenreMonthHeatmapResponse> => {
    const response = await instance.get('/analysis/genre-month-heatmap');
    return response.data;
  },

  // 6. 전 장르 W1/W2 SE 비교 (슬로프 차트 + 4분면 매트릭스)
  getGenreWeeklyComparison: async (): Promise<GenreWeeklyComparisonResponse> => {
    const response = await instance.get('/analysis/genre-weekly-comparison');
    return response.data;
  },

  // [NEW] A. 장르 선호도 10년 추이
  getGenrePreference: async (genre: string): Promise<GenrePreferenceResponse> => {
    const response = await instance.get('/analysis/genre-preference', { params: { genre } });
    return response.data;
  },

  // [NEW] B. 주차별 관객 효율성
  // 무거운 DB 집계 엔드포인트 — 첫 요청(캐시 미스) 시 시간이 걸릴 수 있어 90초 설정
  // 두 번째 요청부터는 캐시에서 즉시 반환
  getWeeklyAudience: async (): Promise<WeeklyAudienceResponse> => {
    const response = await instance.get('/analysis/weekly-audience', { timeout: 90000 });
    return response.data;
  },

  // [NEW] C. 개봉 요일 전략
  getOpeningDay: async (): Promise<OpeningDayResponse> => {
    const response = await instance.get('/analysis/opening-day', { timeout: 90000 });
    return response.data;
  },

  // [NEW] D. 스크린 전략 변화
  getScreenStrategy: async (): Promise<ScreenStrategyResponse> => {
    const response = await instance.get('/analysis/screen-strategy', { timeout: 90000 });
    return response.data;
  },

  // [NEW] E. W1 요일별 관객 비중
  getW1DayPattern: async (): Promise<W1DayPatternResponse> => {
    const response = await instance.get('/analysis/w1-day-pattern', { timeout: 90000 });
    return response.data;
  },

  // [NEW] F. W1 주말 관객 vs 최종 관객 (가설 검증)
  getWeekendPrediction: async (): Promise<WeekendPredictionResponse> => {
    const response = await instance.get('/analysis/weekend-prediction', { timeout: 90000 });
    return response.data;
  },

  // [NEW] D-2. 스크린 전략 변화 (W1+W2 SE 기준)
  getScreenStrategyW1W2: async (): Promise<ScreenStrategyResponse> => {
    const response = await instance.get('/analysis/screen-strategy-w1w2', { timeout: 90000 });
    return response.data;
  },
};
