import React, { useEffect, useState } from 'react';
import axios from 'axios';
import MovieCard from './MovieCard';
import '../styles/RankingBox.css';

// 🌟 프롭스 타입 정의 (제목이랑 커스텀 클래스!)
interface RankingBoxProps {
  title?: string;
  customClass?: string;
}

const RankingBox: React.FC<RankingBoxProps> = ({ title = "RANKING", customClass = "" }) => {
  const [ranks, setRanks] = useState<any[]>([]);

  useEffect(() => {
    const fetchRanking = async () => {
      try {
        const response = await axios.get('/api/movies/ranking');
        setRanks(response.data);
      } catch (error) {
        console.error("랭킹 데이터 로드 실패ㅠ:", error);
      }
    };
    fetchRanking();
  }, []);

  return (
    /* 🌟 `ranking-full-bg` 뒤에 한 칸 띄우고 `customClass`가 붙게 처리함! */
    <div className={`ranking-full-bg ${customClass}`}>
      <div className="ranking-container-inner">
        <h2 className="ranking-title">{title}</h2>

        <div className="ranking-scroll-wrapper">
          <div className="ranking-scroll-area">
            {ranks.map((movie, index) => {
              // ⭐ 네가 준 이미지 조립 로직
              const posterBaseUrl = "https://image.tmdb.org/t/p/w200";
              const posterUrl = movie.poster_path
                ? `${posterBaseUrl}${movie.poster_path}`
                : "https://via.placeholder.com/500x750?text=No+Image";

              return (
                <div key={movie.movie_id || index} className="ranking-item">
                  <MovieCard
                    movie={{
                      movie_id: movie.movie_id || movie.id,
                      title: movie.title,
                      release_date: movie.release_date || movie.date || null,
                      poster_path: posterUrl,
                      imdb_id: null, original_title: null, tagline: null, overview: null,
                      status: null, runtime: null, revenue: null, budget: null,
                      popularity: null, vote_count: null, vote_average: null,
                      adult: false, backdrop_path: null, collection_id: null, language_id: null,
                    }}
                    isLast={false} 
                    innerRef={() => {}} 
                  />
                </div>
              );
            })}
          </div>
          <div className="ranking-gradient"></div>
        </div>
      </div>
    </div>
  );
};

export default RankingBox;
