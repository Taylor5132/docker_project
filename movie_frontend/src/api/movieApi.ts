// api/movieApi.ts
import instance from './instance';
import type { Movie } from '../types/movie';

// Search result shape returned by /api/search (Elasticsearch)
export interface SearchResult {
  movie_id:        number | null;
  kobis_movie_cd:  string;
  title:           string | null;
  title_en:        string | null;
  original_title:  string | null;
  poster_path:     string | null;
  directors:       string[];
  genres:          string[];
  nations:         string[];
  prdt_stat_nm:    string | null;
  open_dt:         string | null;
  has_distributor: boolean;
  is_unreleased:   boolean;
  distributor_nm:  string | null;
  score:           number;
}

export interface SearchResponse {
  query:   string;
  total:   number;
  results: SearchResult[];
}

// ── Box office types ───────────────────────────────────────────────────
export interface BoxofficeWeek {
  week_number:   number;
  week_start_dt: string;
  audi_cnt:      number | null;
  scrn_cnt:      number | null;
  show_cnt:      number | null;
  audi_acc:      number | null;
  rank:          number | null;
}

export interface BoxofficeMetrics {
  opening_week_audience: number | null;
  total_audience:        number | null;
  multiplier:            number | null;
  week2_drop_rate:       number | null;
  peak_screens:          number | null;
  screen_efficiency:     number | null;
  weeks_in_top10:        number | null;
}

export interface BoxofficeResponse {
  movie_id:               number;
  kobis_movie_cd:         string | null;
  is_rerelease:           boolean;   // true = entire curve is from a re-release run
  is_rerelease_truncated: boolean;   // true = multi-run data was found and truncated
  curve:                  BoxofficeWeek[];
  metrics:                BoxofficeMetrics;
}

// ── Comparables types ──────────────────────────────────────────────────
export interface ProjectionRange {
  floor:   number;
  median:  number;
  ceiling: number;
}

export interface ComparableFilm {
  movie_id:       number | null;
  kobis_movie_cd: string;
  title:          string;
  release_date:   string | null;
  genres:         string[];
  nation:         string | null;
  match_score:    number;
  is_collection:  boolean;   // true = same franchise, always shown first
  metrics:        BoxofficeMetrics;
  weekly_curve:   BoxofficeWeek[];
}

export interface ComparablesResponse {
  movie_id:        number;
  title:           string | null;
  match_basis:     string;
  collection_name: string | null;  // franchise name if applicable
  target_genres:  string[];
  target_nation:  string | null;
  target_scale:   string | null;
  target_metrics: (BoxofficeMetrics & { weekly_curve: BoxofficeWeek[] }) | null;
  comparables:    ComparableFilm[];
  projection: {
    opening_week_audience: ProjectionRange | null;
    total_audience:        ProjectionRange | null;
    multiplier:            ProjectionRange | null;
    week2_drop_rate:       ProjectionRange | null;
    peak_screens:          ProjectionRange | null;
    screen_efficiency:     ProjectionRange | null;
  } | null;
}

export const movieApi = {
  /**
   * 영화 목록 조회 — 무한 스크롤 브라우징 (MariaDB)
   * 검색어 없을 때 사용
   */
  getMovies: async (skip: number = 0, limit: number = 20): Promise<Movie[]> => {
    try {
      const response = await instance.get<Movie[]>('/movies', {
        params: { skip, limit },
      });
      return response.data;
    } catch (error) {
      console.error('영화 목록을 불러오는 중 에러 발생:', error);
      throw error;
    }
  },

  /**
   * Elasticsearch 검색 — 검색어 있을 때 사용
   * 퍼지 매칭 + 한국어 nori 분석기 적용
   */
  searchMovies: async (q: string, size: number = 20): Promise<SearchResponse> => {
    try {
      const response = await instance.get<SearchResponse>('/search', {
        params: { q, size },
      });
      return response.data;
    } catch (error) {
      console.error('검색 중 에러 발생:', error);
      throw error;
    }
  },

  // 특정 영화 상세 정보
  getMovieDetail: async (movieId: number): Promise<Movie> => {
    const response = await instance.get<Movie>(`/movies/${movieId}`);
    return response.data;
  },

  // 주차별 박스오피스 커브 (weekGb=1 weekend data)
  getMovieBoxoffice: async (movieId: number): Promise<BoxofficeResponse> => {
    try {
      const response = await instance.get<BoxofficeResponse>(`/movies/${movieId}/boxoffice`);
      return response.data;
    } catch (error) {
      console.error(`박스오피스 데이터 오류 (movie_id=${movieId}):`, error);
      throw error;
    }
  },

  // 유사 작품 + 예상 성과 범위
  getMovieComparables: async (movieId: number): Promise<ComparablesResponse> => {
    try {
      const response = await instance.get<ComparablesResponse>(`/movies/${movieId}/comparables`);
      return response.data;
    } catch (error) {
      console.error(`유사 작품 데이터 오류 (movie_id=${movieId}):`, error);
      throw error;
    }
  },
};
