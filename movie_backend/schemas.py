# schemas.py
from typing import List
from pydantic import BaseModel
from typing import Optional
from datetime import date
from decimal import Decimal

class MovieResponse(BaseModel):
    movie_id: Optional[int] = None        # kobis 전용 영화는 TMDB 매핑 없어 NULL 가능
    imdb_id: Optional[str] = None
    title: str
    original_title: Optional[str] = None
    tagline: Optional[str] = None
    overview: Optional[str] = None
    release_date: Optional[str] = None   # kobis open_dt → '%Y-%m-%d' string 반환
    status: Optional[str] = None
    runtime: Optional[int] = None
    revenue: Optional[int] = None
    budget: Optional[int] = None
    popularity: Optional[Decimal] = None
    vote_count: Optional[int] = None
    vote_average: Optional[Decimal] = None
    adult: bool = False                   # movies LEFT JOIN 미매칭 시 기본값
    poster_path: Optional[str] = None
    backdrop_path: Optional[str] = None
    collection_id: Optional[int] = None
    language_id: Optional[str] = None

class SimilarMovie(BaseModel):
    movie_id: int
    title: Optional[str] = "제목 없음" # 기본값 설정 가능
    release_date: Optional[str] = None
    vote_average: Optional[float] = 0.0
    popularity: Optional[float] = 0.0
    poster_path: Optional[str] = None

class SimilarResponse(BaseModel):
    movie_id: int
    imdb_id: Optional[str] = None
    count: int
    similar: List[SimilarMovie]

    class Config:
        from_attributes = True

