import React, { useEffect, useState } from 'react';
import axios from 'axios';
import MovieCard from './MovieCard';
import '../styles/SimilarMoviesBox.css';

// 🌟 [여기가 제일 중요!] tree 구조에 있는 assets 폴더에서 이미지를 가져옵니다.
import defaultImg from '../assets/img.png'; 

interface SimilarProps {
  movieId: number;
  searchTerm: string;
}

const SimilarMoviesBox: React.FC<SimilarProps> = ({ movieId, searchTerm }) => {
  const [similarMovies, setSimilarMovies] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!movieId) return;

    const fetchSimilar = async () => {
      setLoading(true);
      try {
        const response = await axios.get(`/api/movies/${movieId}/similar`);
        
        let movieArray = [];
        if (Array.isArray(response.data)) {
          movieArray = response.data;
        } else if (response.data) {
          // 서버 데이터 보따리에서 'similar' 리스트를 찾아옵니다.
          movieArray = response.data.similar || response.data.results || response.data.movies || [];
        }

        setSimilarMovies(movieArray);
      } catch (error) {
        console.error("❌ 유사 영화 로드 실패:", error);
      } finally {
        setLoading(false);
      }
    };

    fetchSimilar();
  }, [movieId]);

  // 로딩 중이어도 기존 카드 목록을 유지 → 높이 변화로 인한 스크롤 점프 방지
  // 처음 로딩(카드 없을 때)만 로딩 텍스트 표시
  if (loading && similarMovies.length === 0) return <div className="similar-loading">🎬 찾는 중...</div>;
  if (!loading && (!similarMovies || similarMovies.length === 0)) return null;

  return (
    <div className="similar-full-bg">
      <div className="similar-container-inner">
        <h2 className="similar-title">SIMILAR MOVIES</h2>
        <div className="similar-scroll-wrapper">
          <div className="similar-scroll-area">
            {similarMovies.map((movie, index) => {
              const posterBaseUrl = "https://image.tmdb.org/t/p/w200";
              
              // 🌟 [이미지 결정 로직]
              // poster_path가 있으면 TMDB 주소를 쓰고, 없으면 import한 defaultImg를 쓴다!
              const posterUrl = movie.poster_path 
                ? `${posterBaseUrl}${movie.poster_path}` 
                : defaultImg; 

              return (
                <div key={movie.movie_id || movie.id || index} className="similar-item">
                  <MovieCard 
                    movie={{ 
                      ...movie, 
                      movie_id: movie.movie_id || movie.id, 
                      poster_path: posterUrl 
                    }} 
                  />
                </div>
              );
            })}
          </div>
          <div className="similar-gradient"></div>
        </div>
      </div>
    </div>
  );
};

export default SimilarMoviesBox;
