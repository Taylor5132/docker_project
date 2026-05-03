import React from 'react';
import Banner from '../components/Banner';
import RankingBox from '../components/RankingBox';
import SimilarMoviesBox from '../components/SimilarMoviesBox';
import MovieCard from '../components/MovieCard';
import { useMainPage } from '../hooks/useMainPage';
import '../styles/MainPage.css';

const MainPage = () => {
  // ── All hook calls must be inside the component function ──────────
  const {
    searchTerm,
    setSearchTerm,
    allMovies,
    isLoading,
    isFetchingNextPage,
    hasNextPage,
    lastElementRef,
    isSearching,   // debounced — from the hook, don't recompute below
    searchTotal,
  } = useMainPage();

  // Only show full-page spinner on the very first load (no data yet).
  // Must NOT trigger during search mode — isSearchLoading is true for ~300ms
  // while ES fetches, which would unmount Banner and steal cursor focus.
  if (isLoading && allMovies.length === 0 && !isSearching) {
    return (
      <div style={{ color: 'white', backgroundColor: '#141414', height: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
        로딩 중...
      </div>
    );
  }

  const hasResults = allMovies.length > 0;

  return (
    <div className="main-container">
      {/* 검색창이 있는 배너 */}
      <Banner searchTerm={searchTerm} setSearchTerm={setSearchTerm} />

      {/* 검색어가 없을 때만 랭킹 박스 표시 */}
      {!isSearching && <RankingBox />}

      {/* 검색했는데 결과가 없을 때 */}
      {isSearching && !hasResults ? (
        <div className="no-results-section" style={{ padding: '50px', textAlign: 'center', color: 'white' }}>
          <h2>'{searchTerm}' 검색 결과가 없습니다. 😭</h2>
          <p style={{ marginTop: '20px', color: '#888' }}>대신 지금 핫한 영화들을 추천해 드릴게요!</p>
          <RankingBox title="HOT 🔥" customClass="hot-box-style" />
        </div>
      ) : (
        /* 검색 결과가 있거나, 평소 브라우징 상태 */
        <main className="movie-grid">
          {allMovies.map((movie, index) => (
            <MovieCard
              key={`${movie.movie_id}-${index}`}
              movie={movie}
              isLast={allMovies.length === index + 1}
              innerRef={lastElementRef}
            />
          ))}
        </main>
      )}

      {/* 검색 결과가 있을 때 유사 영화 섹션 */}
      {isSearching && hasResults && (
        <SimilarMoviesBox
          movieId={allMovies[0]?.movie_id || (allMovies[0] as any)?.id}
          searchTerm={searchTerm}
        />
      )}

      {/* 무한 스크롤 로딩 바 */}
      {isFetchingNextPage && <div className="loading-bar">추가 로딩 중...</div>}
    </div>
  );
};

export default MainPage;

