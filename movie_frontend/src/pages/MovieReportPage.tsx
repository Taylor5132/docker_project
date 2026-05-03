import React, { useEffect, useRef, useState } from 'react';
import { useParams } from 'react-router-dom';
import '../styles/MovieReportPage.css';
import MovieReportPoster from '../components/MovieReportPoster';
import MovieReportContent from '../components/MovieReportContent';
import { useMovieReport } from '../hooks/useMovieReport';
import { movieApi } from '../api/movieApi';

// ──────────────────────────────────────────────────────────
// 오른쪽에 띄울 '비교 대상 영화' 전용 섹션
// ──────────────────────────────────────────────────────────
const CompareMovieSection: React.FC<{ movieId: number; onClose: () => void }> = ({ movieId, onClose }) => {
  const { movieDetail, boxoffice, comparables, isLoading, isError } = useMovieReport(movieId);

  if (isLoading) return <div className="compare-loading-box">비교 데이터를 불러오는 중... ⏳</div>;
  if (isError || !movieDetail) return <div className="compare-loading-box">데이터를 불러오지 못했습니다.</div>;

  return (
    <div className="compare-movie-wrapper">
      <MovieReportContent 
        boxoffice={boxoffice ?? null} 
        comparables={comparables ?? null} 
        isCompareMode={true} 
        compareTitle={movieDetail.title} 
        onCloseCompare={onClose} 
      />
    </div>
  );
};

// ──────────────────────────────────────────────────────────
// 메인 컴포넌트
// ──────────────────────────────────────────────────────────
const MovieReportPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const movieId = Number(id);

  const scrollRef = useRef<HTMLElement>(null);
  const { movieDetail, boxoffice, comparables, isLoading, isError } = useMovieReport(movieId);

  const [compareMovieId, setCompareMovieId] = useState<number | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<any[]>([]);

  useEffect(() => {
    // setTimeout 제거: 50ms 딜레이가 현재 페이지를 맨 위로 스크롤 후
    // 새 페이지가 로드되는 것처럼 보이는 시각적 점프 현상 방지
    window.scrollTo(0, 0);
    document.documentElement.scrollTop = 0;
    document.body.scrollTop = 0;

    const wrapper = document.querySelector('.movieReportWrapper');
    if (wrapper) wrapper.scrollTop = 0;

    if (scrollRef.current) scrollRef.current.scrollTop = 0;
  }, [movieId]);

  // 🌟 진짜 백엔드 API 연동 완료된 검색 함수!
  const handleSearch = async () => {
    if (!searchQuery.trim()) return;
    
    try {
      // 1. movieApi에 정의된 searchMovies 호출 (파라미터 q로 전송됨)
      const res = await movieApi.searchMovies(searchQuery); 
      
      // 2. SearchResponse 타입에 맞춰 results 배열 가져오기
      const results = res.results || [];
      
      // 3. movie_id가 null이 아닌 안전한 결과만 필터링 (드롭다운 에러 방지)
      const validResults = results.filter(m => m.movie_id !== null);
      
      if (validResults.length === 0) {
        alert(`'${searchQuery}' 검색 결과가 없습니다.`);
        setSearchResults([]);
      } else {
        setSearchResults(validResults);
      }
    } catch (err) {
      console.error("검색 API 실패:", err);
      alert("검색 중 오류가 발생했습니다. 서버 상태를 확인해 주세요.");
      setSearchResults([]);
    }
  };

  const handleSelectCompare = (selectedId: number) => {
    if (selectedId === movieId) {
      alert("현재 보고 있는 영화입니다!");
      return;
    }
    setCompareMovieId(selectedId);
    setSearchResults([]);
    setSearchQuery(''); // 검색창 초기화
  };

  if (isLoading) return <div className="loading-screen">데이터를 불러오는 중...</div>;
  if (isError || !movieDetail) return <div className="loading-screen">영화 정보를 불러오지 못했습니다.</div>;

  return (
    <div className={`movieReportWrapper ${compareMovieId ? 'is-comparing' : ''}`}>
      <div className="movieReportContainer">
        
        <aside className="movieReportLeft">
          <MovieReportPoster
            movieDetail={movieDetail}
            boxofficeMetrics={boxoffice?.metrics ?? null}
            targetGenres={comparables?.target_genres ?? []}
          />
        </aside>

        <main ref={scrollRef} className="movieReportRight">
          
          <div className="compare-layout-grid">
            <div className="original-content">
              <MovieReportContent
                boxoffice={boxoffice ?? null}
                comparables={comparables ?? null}
                isCompareMode={!!compareMovieId}
                searchQuery={searchQuery}
                onSearchQueryChange={setSearchQuery}
                onSearch={handleSearch}
                searchResults={searchResults}
                onSelectCompare={handleSelectCompare}
              />
            </div>

            {compareMovieId && (
              <div className="compared-content">
                <CompareMovieSection 
                  movieId={compareMovieId} 
                  onClose={() => setCompareMovieId(null)} 
                />
              </div>
            )}
          </div>

        </main>
      </div>
    </div>
  );
};

export default MovieReportPage;
