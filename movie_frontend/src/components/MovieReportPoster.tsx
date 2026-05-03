// components/MovieReportPoster.tsx
import React from 'react';
import placeholderImg from '../assets/img.png';
import '../styles/MovieReportPoster.css';
import type { Movie } from '../types/movie';
import type { BoxofficeMetrics } from '../api/movieApi';

interface MovieReportPosterProps {
  movieDetail:      Movie;
  boxofficeMetrics: BoxofficeMetrics | null;
  targetGenres:     string[];
}

// ── Formatters ─────────────────────────────────────────────────────────
const formatAudi = (n: number | null | undefined): string => {
  if (n == null) return '-';
  const man = n / 10000;
  return man >= 100
    ? `${Math.round(man).toLocaleString()}만`
    : `${man.toFixed(1)}만`;
};

const formatRate = (r: number | null | undefined): string => {
  if (r == null) return '-';
  return `${(r * 100).toFixed(1)}%`;
};

const formatDate = (dateStr: string | null | undefined): string => {
  if (!dateStr) return '개봉일 정보 없음';
  const normalized =
    dateStr.length === 8
      ? `${dateStr.slice(0, 4)}-${dateStr.slice(4, 6)}-${dateStr.slice(6, 8)}`
      : dateStr;
  const date = new Date(normalized);
  if (isNaN(date.getTime())) return '개봉일 정보 없음';
  return `${date.getFullYear()}.${String(date.getMonth() + 1).padStart(2, '0')}.${String(date.getDate()).padStart(2, '0')}`;
};

const getReleaseQuarter = (dateStr: string | null | undefined): string => {
  if (!dateStr) return '-';
  try {
    const month = parseInt(dateStr.slice(5, 7), 10);
    const q = Math.ceil(month / 3);
    const days = ['일', '월', '화', '수', '목', '금', '토'];
    const date = new Date(dateStr);
    return `Q${q} / ${days[date.getDay()]}요일`;
  } catch {
    return '-';
  }
};

// ── Component ──────────────────────────────────────────────────────────
const MovieReportPoster: React.FC<MovieReportPosterProps> = ({
  movieDetail,
  boxofficeMetrics,
  targetGenres,
}) => {
  const posterBaseUrl = 'https://image.tmdb.org/t/p/w780';
  const posterUrl = movieDetail?.poster_path
    ? `${posterBaseUrl}${movieDetail.poster_path}`
    : placeholderImg;

  const isReleased = !!boxofficeMetrics?.opening_week_audience;

  const genreDisplay =
    targetGenres.length > 0
      ? targetGenres.slice(0, 3).join(' · ')
      : movieDetail?.status ?? '-';

  return (
    <aside className="movie-poster-container">
      {/* Poster image */}
      <div className="poster-image-wrapper">
        <img
          src={posterUrl}
          alt={movieDetail?.title || '영화 포스터'}
          className="poster-img"
          onError={(e) => { e.currentTarget.src = placeholderImg; }}
        />
      </div>

      {/* Title */}
      <h1 className="movie-title">{movieDetail?.title ?? '제목 없음'}</h1>
      {movieDetail?.original_title && (
        <p className="sub-title">
          {movieDetail.original_title}
        </p>
      )}

      {/* Info cards */}
      <div className="info-cards-container">
        <div className="info-card">
          <span className="info-label">장르</span>
          <span className="info-value">{genreDisplay}</span>
        </div>

        <div className="info-card">
          <span className="info-label">개봉일</span>
          <span className="info-value">{formatDate(movieDetail?.release_date)}</span>
        </div>

        <div className="info-card">
          <span className="info-label">개봉 시기</span>
          <span className="info-value">{getReleaseQuarter(movieDetail?.release_date)}</span>
        </div>

        {isReleased ? (
          <>
            {/* Week 1 audience */}
            <div className="info-card highlight-card primary">
              <span className="info-label">1주차 관객수</span>
              <div className="info-value-group">
                <span className="info-value big">
                  {formatAudi(boxofficeMetrics?.opening_week_audience)}
                </span>
              </div>
            </div>

            {/* Week 2 audience — derived from opening × (1 - drop rate) */}
            <div className="info-card highlight-card secondary">
              <span className="info-label">누적 관객수</span>
              <div className="info-value-group">
                <span className="info-value big">
                  {formatAudi(boxofficeMetrics?.total_audience)}
                </span>
              </div>
            </div>
          </>
        ) : (
          <div className="info-card">
            <span className="info-label">박스오피스</span>
            <span className="info-value">개봉 전 작품</span>
          </div>
        )}
      </div>
    </aside>
  );
};

export default MovieReportPoster;
