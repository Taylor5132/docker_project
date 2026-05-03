import React, { useState, useCallback } from 'react';
import { useQuery } from '@tanstack/react-query'; // 다시 추가된 리액트 쿼리
import { analysisApi } from '../api/analysisApi';
import GenrePreferenceSection   from '../components/GenrePreferenceSection';
import WeeklyOpeningSection     from '../components/WeeklyOpeningSection';
import OpeningDaySection        from '../components/OpeningDaySection';
import ScreenStrategySection    from '../components/ScreenStrategySection';
import ConclusionSection        from '../components/ConclusionSection';
import type {
  GenrePreferenceResponse,
  WeeklyAudienceResponse,
  W1DayPatternResponse,
  WeekendPredictionResponse,
  ScreenStrategyResponse,
  OpeningDayResponse,
} from '../types/analysis';
import '../styles/Analysis.css';

const AnalysisPage: React.FC = () => {
  // 상태 관리는 선택된 장르 하나만 남깁니다. (나머지는 리액트 쿼리가 알아서 관리)
  const [selectedGenre, setSelectedGenre] = useState<string | null>(null);

  // 1. 장르 무관 데이터 로드 (팀장님의 allSettled 로직 + 10분 캐싱 결합)
  const { data: globalData, isLoading: globalLoading } = useQuery({
    queryKey: ['globalAnalysis'],
    queryFn: async () => {
      const results = await Promise.allSettled([
        analysisApi.getWeeklyAudience(),
        analysisApi.getOpeningDay(),
        analysisApi.getW1DayPattern(),
        analysisApi.getWeekendPrediction(),
        analysisApi.getScreenStrategy(),
        analysisApi.getScreenStrategyW1W2(), // 새로 추가된 API
      ]);

      // 콘솔 에러 로직 유지 및 성공한 데이터만 매핑해서 반환
      if (results[0].status === 'rejected') console.error('[weekly] fetch 실패:', results[0].reason);
      if (results[1].status === 'rejected') console.error('[openingDist] fetch 실패:', results[1].reason);
      if (results[2].status === 'rejected') console.error('[w1Day] fetch 실패:', results[2].reason);
      if (results[3].status === 'rejected') console.error('[weekend] fetch 실패:', results[3].reason);
      if (results[4].status === 'rejected') console.error('[screen] fetch 실패:', results[4].reason);
      if (results[5].status === 'rejected') console.error('[screenW1W2] fetch 실패:', results[5].reason);

      return {
        weekly: results[0].status === 'fulfilled' ? results[0].value : null,
        openingDist: results[1].status === 'fulfilled' ? results[1].value : null,
        w1Day: results[2].status === 'fulfilled' ? results[2].value : null,
        weekend: results[3].status === 'fulfilled' ? results[3].value : null,
        screen: results[4].status === 'fulfilled' ? results[4].value : null,
        screenW1W2: results[5].status === 'fulfilled' ? results[5].value : null,
      };
    },
    staleTime: 1000 * 60 * 10, // 10분 캐싱
    refetchOnWindowFocus: false, // 탭 전환 시 무거운 분석 쿼리 재호출 방지
  });

  // 2. 장르 선택 데이터 로드 (조건부 페칭 + 10분 캐싱 복구)
  const { data: genrePrefData, isLoading: genrePrefLoading } = useQuery({
    queryKey: ['genrePreference', selectedGenre],
    queryFn: () => analysisApi.getGenrePreference(selectedGenre!),
    enabled: !!selectedGenre, // 장르가 선택되었을 때만 실행
    staleTime: 1000 * 60 * 10,
    refetchOnWindowFocus: false,
  });

  const handleGenreSelect = useCallback((genre: string) => {
    setSelectedGenre(genre);
  }, []);

  return (
    <div className="analysis-page">
      {/* 헤더 */}
      <div className="analysis-header-wrap">
        <div className="analysis-badge-tag">INVESTMENT INTELLIGENCE</div>
        <h1 className="analysis-title">배급 전략 분석</h1>
        <p className="analysis-subtitle">
          10년간 박스오피스 데이터 기반&nbsp;·&nbsp;비즈니스 인사이트 도출
          {selectedGenre && (
            <span className="analysis-genre-inline">
              &nbsp;·&nbsp;
              <span className="analysis-genre-name">{selectedGenre}</span>
              &nbsp;분석 중
            </span>
          )}
        </p>
      </div>

      {/* 섹션들 */}
      <div className="analysis-sections">
        <GenrePreferenceSection
          data={genrePrefData ?? null}
          genre={selectedGenre}
          loading={genrePrefLoading}
          onGenreSelect={handleGenreSelect}
        />

        <WeeklyOpeningSection
          weeklyData={globalData?.weekly ?? null}
          openingData={globalData?.openingDist ?? null}
          loading={globalLoading}
        />

        <OpeningDaySection
          data={globalData?.w1Day ?? null}
          weekendData={globalData?.weekend ?? null}
          loading={globalLoading}
        />

        <ScreenStrategySection
          data={globalData?.screen ?? null}
          w1w2Data={globalData?.screenW1W2 ?? null}
          loading={globalLoading}
        />

        <ConclusionSection />
      </div>
    </div>
  );
};

export default AnalysisPage;
