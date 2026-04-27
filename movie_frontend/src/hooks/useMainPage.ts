import { useState, useEffect, useCallback, useRef } from 'react';
import { useQuery, keepPreviousData } from '@tanstack/react-query';
import { useMovieData } from './useMovieData';
import { movieApi } from '../api/movieApi';
import type { Movie } from '../types/movie';

export const useMainPage = () => {
  const [searchTerm, setSearchTerm]       = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");

  // 1. 검색어 디바운스 (300ms)
  useEffect(() => {
    const timer = setTimeout(() => setDebouncedSearch(searchTerm), 300);
    return () => clearTimeout(timer);
  }, [searchTerm]);

  const isSearching = debouncedSearch.trim().length > 0;

  // ── Mode A: 검색어 없음 → 무한 스크롤 브라우징 (MariaDB) ────────
  const {
    data: browseData,
    fetchNextPage,
    hasNextPage,
    isFetchingNextPage,
    isLoading: isBrowseLoading,
  } = useMovieData();

  // ── Mode B: 검색어 있음 → Elasticsearch 검색 ─────────────────────
  const {
    data: searchData,
    isLoading: isSearchLoading,
  } = useQuery({
    queryKey:  ['search', debouncedSearch],
    queryFn:   () => movieApi.searchMovies(debouncedSearch, 50),
    enabled:   isSearching,          // 검색어 있을 때만 실행
    staleTime: 1000 * 60 * 2,        // 2분 캐시
    placeholderData: keepPreviousData,
  });

  // 3. 무한 스크롤 감지 (브라우징 모드에서만 동작)
  const observer = useRef<IntersectionObserver | null>(null);
  const lastElementRef = useCallback((node: HTMLDivElement | null) => {
    if (isSearching) return;                              // 검색 중엔 비활성화
    if (isBrowseLoading || isFetchingNextPage || !hasNextPage) return;
    if (observer.current) observer.current.disconnect();

    observer.current = new IntersectionObserver(entries => {
      if (entries[0].isIntersecting) fetchNextPage();
    });
    if (node) observer.current.observe(node);
  }, [isSearching, isBrowseLoading, isFetchingNextPage, hasNextPage, fetchNextPage]);

  // 4. 현재 모드에 따라 표시할 영화 목록 결정
  const allMovies: Movie[] = isSearching
    ? (searchData?.results ?? []).map(r => ({
        // SearchResult → Movie 타입 매핑
        // 핵심 식별 필드
        movie_id:       r.movie_id ?? null,
        imdb_id:        null,
        // 제목
        title:          r.title ?? '',
        original_title: r.original_title ?? null,
        // 포스터 / 배경
        poster_path:    r.poster_path ?? null,
        backdrop_path:  null,
        // 개봉 정보
        release_date:   r.open_dt ?? null,
        status:         r.prdt_stat_nm ?? null,
        runtime:        null,
        // 수익 정보 — 상세 페이지에서 movie_id로 다시 로드됨
        revenue:        null,
        budget:         null,
        // 평점 — ES 점수를 popularity 대신 사용
        popularity:     r.score,
        vote_count:     null,
        vote_average:   null,
        // 기타
        tagline:        null,
        overview:       null,
        adult:          false,
        collection_id:  null,
        language_id:    null,
      } as Movie))
    : browseData?.pages.flat() ?? [];

  const isLoading = isSearching ? isSearchLoading : isBrowseLoading;

  return {
    searchTerm,
    setSearchTerm,
    allMovies,
    isLoading,
    isFetchingNextPage: isSearching ? false : isFetchingNextPage,
    hasNextPage:        isSearching ? false : hasNextPage,
    lastElementRef,
    isSearching,                        // 검색 모드 여부 — UI에서 힌트 표시에 사용 가능
    searchTotal: searchData?.total ?? 0, // 전체 검색 결과 수
  };
};

