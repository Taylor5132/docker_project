// types/movie.ts

// AnalysisStats 컴포넌트용 (레거시 호환)
export interface AnalysisStat {
  label: string;
  value: string | number;
}

export interface Movie {
  movie_id: number | null;       // kobis 전용 영화는 TMDB 매핑 없어 null 가능
  imdb_id: string | null;
  title: string;                 // kobis_movie_detail.movie_nm
  original_title: string | null; // movie_nm_og → movie_nm_en 우선순위
  tagline: string | null;
  overview: string | null;
  release_date: string | null;   // open_dt(YYYYMMDD→변환) → movies.release_date 폴백
  status: string | null;         // prdt_stat_nm
  runtime: number | null;        // show_tm
  revenue: number | null;
  budget: number | null;
  popularity: number | null;
  vote_count: number | null;
  vote_average: number | null;
  adult: boolean;
  poster_path: string | null;    // movies.poster_path (LEFT JOIN)
  backdrop_path: string | null;
  collection_id: number | null;
  language_id: string | null;
}
