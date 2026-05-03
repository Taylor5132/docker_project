// hooks/useMovieReport.ts
import { useQuery } from '@tanstack/react-query';
import { movieApi } from '../api/movieApi';
import type { Movie } from '../types/movie';
import type { BoxofficeResponse, ComparablesResponse } from '../api/movieApi';

export const useMovieReport = (movieId: number) => {
  const isValid = !!movieId && !isNaN(movieId) && movieId > 0;

  // TMDB movie detail (poster, title, overview, release_date)
  const detailQuery = useQuery<Movie>({
    queryKey:  ['movie', movieId],
    queryFn:   () => movieApi.getMovieDetail(movieId),
    enabled:   isValid,
    staleTime: 1000 * 60 * 10,
  });

  // Weekly box office curve + metrics
  const boxofficeQuery = useQuery<BoxofficeResponse>({
    queryKey:  ['boxoffice', movieId],
    queryFn:   () => movieApi.getMovieBoxoffice(movieId),
    enabled:   isValid,
    staleTime: 1000 * 60 * 10,
  });

  // Comparable films + projection range
  const comparablesQuery = useQuery<ComparablesResponse>({
    queryKey:  ['comparables', movieId],
    queryFn:   () => movieApi.getMovieComparables(movieId),
    enabled:   isValid,
    staleTime: 1000 * 60 * 10,
  });

  return {
    movieDetail:  detailQuery.data,
    boxoffice:    boxofficeQuery.data,
    comparables:  comparablesQuery.data,

    // True while any of the three requests is still in flight
    isLoading: detailQuery.isLoading || boxofficeQuery.isLoading || comparablesQuery.isLoading,

    // Individual loading states — useful for progressive rendering
    isDetailLoading:      detailQuery.isLoading,
    isBoxofficeLoading:   boxofficeQuery.isLoading,
    isComparablesLoading: comparablesQuery.isLoading,

    isError: detailQuery.isError || boxofficeQuery.isError || comparablesQuery.isError,
  };
};

