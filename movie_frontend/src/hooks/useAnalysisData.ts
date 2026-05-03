import { useQuery } from '@tanstack/react-query';
import { analysisApi } from '../api/analysisApi';

const STATIC_STATS = [
  { label: '데이터 소스', value: 'MariaDB' },
  { label: '분석 엔진',   value: 'Pandas'  },
];

export const useAnalysisData = () => {
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['genreTrend'],
    queryFn:  () => analysisApi.getGenreTrend(),
    staleTime: 1000 * 60 * 10,
    refetchOnWindowFocus: false,
  });

  return {
    dashboardData: {
      stats:  STATIC_STATS,
      charts: data ? [data] : [],
    },
    loading: isLoading,
    isError,
    refresh: refetch,
  };
};
