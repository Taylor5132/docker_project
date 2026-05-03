import React from 'react';
import { Link } from 'react-router-dom';
import type { Movie } from '../types/movie';
import '../styles/MovieCard.css';

// 기본 이미지 불러오기
import defaultImg from '../assets/img.png';

interface MovieCardProps {
  movie: Movie;
  isLast?: boolean;
  innerRef?: (node: HTMLDivElement | null) => void;
}

const MovieCard: React.FC<MovieCardProps> = ({ movie, isLast, innerRef }) => {
  // TMDB 포스터 이미지 베이스 URL
  const posterBaseUrl = "https://image.tmdb.org/t/p/w200";

  // 포스터 이미지 경로 설정
  const posterUrl = movie?.poster_path
    ? `${posterBaseUrl}${movie.poster_path}`
    : defaultImg;

  // 날짜 형식 변환
  const formatDate = (dateStr: string | null | undefined) => {
    if (!dateStr) return "개봉일 정보 없음";
    const date = new Date(dateStr);
    return `${date.getMonth() + 1}월 ${date.getDate()}, ${date.getFullYear()}`;
  };

  const cardContent = (
    <>
      <div className="poster-wrapper">
        <img
          src={posterUrl}
          alt={movie?.title || '영화 포스터'}
          className="poster-img"
          onError={(e) => {
            e.currentTarget.src = defaultImg;
          }}
        />
      </div>
      <div className="movie-info">
        <h3 className="movie-title">{movie?.title}</h3>
        <p className="movie-date">{formatDate(movie?.release_date)}</p>
      </div>
    </>
  );

  return (
    <div
      className="movie-card"
      ref={isLast && innerRef ? innerRef : null}
    >
      {movie?.movie_id != null ? (
        <Link to={`/report/${movie.movie_id}`} className="movie-link">
          {cardContent}
        </Link>
      ) : (
        <div className="movie-link movie-link--no-detail">
          {cardContent}
        </div>
      )}
    </div>
  );
};

export default MovieCard;
