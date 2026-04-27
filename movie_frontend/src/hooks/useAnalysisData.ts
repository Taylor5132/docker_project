import { useQuery } from '@tanstack/react-query';
import { analysisApi } from '../api/analysisApi';
import type { AnalysisDashboardData } from '../types/analysis';

// stats는 정적 값이므로 컴포넌트 외부에 고정
const STATIC_STATS = [
  { label: '데이터 소스', value: 'MariaDB' },
  { label: '분석 엔진',   value: 'Pandas'  },
];

export const useAnalysisData = () => {
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['directorRevenue'],
    queryFn:  () => analysisApi.getDirectorRevenue(),
    staleTime: 1000 * 60 * 10,  // 10분 캐시 — 실시간 데이터 아님
    refetchOnWindowFocus: false, // 탭 전환 시 불필요한 재요청 방지
  });

  const dashboardData: AnalysisDashboardData = {
    stats:  STATIC_STATS,
    charts: data ? [data] : [],
  };

  return {
    dashboardData,
    loading: isLoading,
    isError,
    refresh: refetch,
  };
};
