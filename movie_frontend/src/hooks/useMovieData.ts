import { useInfiniteQuery, keepPreviousData } from '@tanstack/react-query';
import { movieApi } from '../api/movieApi';
import type { Movie } from '../types/movie';

/**
 * 무한 스크롤 브라우징 훅 — 검색어 없을 때 사용
 * 검색어가 있을 때는 useMainPage에서 useSearchData로 전환됨
 */
export const useMovieData = () => {
  const limit = 20;

  return useInfiniteQuery<Movie[]>({
    queryKey: ['movies'],

    queryFn: async ({ pageParam = 0 }) => {
      // q 파라미터 제거 — 검색은 Elasticsearch에서 처리
      const response = await movieApi.getMovies(pageParam as number, limit);
      return response;
    },

    getNextPageParam: (lastPage, allPages) => {
      if (!lastPage || lastPage.length < limit) return undefined;
      return allPages.length * limit;
    },

    initialPageParam: 0,
    placeholderData: keepPreviousData,
    staleTime: 1000 * 60 * 5,
  });
};

