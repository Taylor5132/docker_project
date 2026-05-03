from typing import Optional
import datetime
import decimal

from sqlalchemy import Column, DECIMAL, Date, ForeignKeyConstraint, Index, String, Table, Text, text
from sqlalchemy.dialects.mysql import BIGINT, INTEGER, TINYINT
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

class Base(DeclarativeBase):
    pass


class Collections(Base):
    __tablename__ = 'collections'

    collection_id: Mapped[int] = mapped_column(INTEGER(11), primary_key=True)
    collection_name: Mapped[str] = mapped_column(String(255), nullable=False)
    collection_poster_path: Mapped[Optional[str]] = mapped_column(String(255))

    movies: Mapped[list['Movies']] = relationship('Movies', back_populates='collection')


class Companies(Base):
    __tablename__ = 'companies'

    company_id: Mapped[int] = mapped_column(INTEGER(11), primary_key=True)
    company_name: Mapped[str] = mapped_column(String(255), nullable=False)

    movie: Mapped[list['Movies']] = relationship('Movies', secondary='movies_companies', back_populates='company')


class Countries(Base):
    __tablename__ = 'countries'

    country_id: Mapped[str] = mapped_column(String(10), primary_key=True)
    country_name: Mapped[str] = mapped_column(String(100), nullable=False)

    movie: Mapped[list['Movies']] = relationship('Movies', secondary='movies_countries', back_populates='country')


class Genres(Base):
    __tablename__ = 'genres'

    genre_id: Mapped[int] = mapped_column(INTEGER(11), primary_key=True)
    genre_name: Mapped[str] = mapped_column(String(100), nullable=False)

    movie: Mapped[list['Movies']] = relationship('Movies', secondary='movies_genres', back_populates='genre')


class Languages(Base):
    __tablename__ = 'languages'

    language_id: Mapped[str] = mapped_column(String(10), primary_key=True)
    english_name: Mapped[str] = mapped_column(String(100), nullable=False)
    native_name: Mapped[Optional[str]] = mapped_column(String(100))
    korean_name: Mapped[Optional[str]] = mapped_column(String(100))

    movies: Mapped[list['Movies']] = relationship('Movies', back_populates='language')
    movies_languages: Mapped[list['MoviesLanguages']] = relationship('MoviesLanguages', back_populates='language')


class Persons(Base):
    __tablename__ = 'persons'

    person_id: Mapped[int] = mapped_column(INTEGER(11), primary_key=True)
    person_name: Mapped[str] = mapped_column(String(255), nullable=False)
    gender: Mapped[Optional[int]] = mapped_column(TINYINT(4))
    birth_date: Mapped[Optional[datetime.date]] = mapped_column(Date)
    known_for_department: Mapped[Optional[str]] = mapped_column(String(50))
    profile_path: Mapped[Optional[str]] = mapped_column(String(255))

    movies_persons: Mapped[list['MoviesPersons']] = relationship('MoviesPersons', back_populates='person')


class Movies(Base):
    __tablename__ = 'movies'
    __table_args__ = (
        ForeignKeyConstraint(['collection_id'], ['collections.collection_id'], name='movies_ibfk_1'),
        ForeignKeyConstraint(['language_id'], ['languages.language_id'], name='movies_ibfk_2'),
        Index('collection_id', 'collection_id'),
        Index('language_id', 'language_id')
    )

    movie_id: Mapped[int] = mapped_column(INTEGER(11), primary_key=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    adult: Mapped[int] = mapped_column(TINYINT(1), nullable=False, server_default=text('0'))
    imdb_id: Mapped[Optional[str]] = mapped_column(String(20))
    original_title: Mapped[Optional[str]] = mapped_column(String(500))
    tagline: Mapped[Optional[str]] = mapped_column(String(500))
    overview: Mapped[Optional[str]] = mapped_column(Text)
    release_date: Mapped[Optional[datetime.date]] = mapped_column(Date)
    status: Mapped[Optional[str]] = mapped_column(String(50))
    runtime: Mapped[Optional[int]] = mapped_column(INTEGER(11))
    revenue: Mapped[Optional[int]] = mapped_column(BIGINT(20))
    budget: Mapped[Optional[int]] = mapped_column(BIGINT(20))
    popularity: Mapped[Optional[decimal.Decimal]] = mapped_column(DECIMAL(10, 3))
    vote_count: Mapped[Optional[int]] = mapped_column(INTEGER(11))
    vote_average: Mapped[Optional[decimal.Decimal]] = mapped_column(DECIMAL(3, 1))
    poster_path: Mapped[Optional[str]] = mapped_column(String(255))
    backdrop_path: Mapped[Optional[str]] = mapped_column(String(255))
    collection_id: Mapped[Optional[int]] = mapped_column(INTEGER(11))
    language_id: Mapped[Optional[str]] = mapped_column(String(10))

    company: Mapped[list['Companies']] = relationship('Companies', secondary='movies_companies', back_populates='movie')
    country: Mapped[list['Countries']] = relationship('Countries', secondary='movies_countries', back_populates='movie')
    genre: Mapped[list['Genres']] = relationship('Genres', secondary='movies_genres', back_populates='movie')
    collection: Mapped[Optional['Collections']] = relationship('Collections', back_populates='movies')
    language: Mapped[Optional['Languages']] = relationship('Languages', back_populates='movies')
    movies_languages: Mapped[list['MoviesLanguages']] = relationship('MoviesLanguages', back_populates='movie')
    movies_persons: Mapped[list['MoviesPersons']] = relationship('MoviesPersons', back_populates='movie')


t_movies_companies = Table(
    'movies_companies', Base.metadata,
    Column('movie_id', INTEGER(11), primary_key=True),
    Column('company_id', INTEGER(11), primary_key=True),
    ForeignKeyConstraint(['company_id'], ['companies.company_id'], name='movies_companies_ibfk_2'),
    ForeignKeyConstraint(['movie_id'], ['movies.movie_id'], name='movies_companies_ibfk_1'),
    Index('company_id', 'company_id')
)


t_movies_countries = Table(
    'movies_countries', Base.metadata,
    Column('movie_id', INTEGER(11), primary_key=True),
    Column('country_id', String(10), primary_key=True),
    ForeignKeyConstraint(['country_id'], ['countries.country_id'], name='movies_countries_ibfk_2'),
    ForeignKeyConstraint(['movie_id'], ['movies.movie_id'], name='movies_countries_ibfk_1'),
    Index('country_id', 'country_id')
)


t_movies_genres = Table(
    'movies_genres', Base.metadata,
    Column('movie_id', INTEGER(11), primary_key=True),
    Column('genre_id', INTEGER(11), primary_key=True),
    ForeignKeyConstraint(['genre_id'], ['genres.genre_id'], name='movies_genres_ibfk_2'),
    ForeignKeyConstraint(['movie_id'], ['movies.movie_id'], name='movies_genres_ibfk_1'),
    Index('genre_id', 'genre_id')
)


class MoviesLanguages(Base):
    __tablename__ = 'movies_languages'
    __table_args__ = (
        ForeignKeyConstraint(['language_id'], ['languages.language_id'], name='movies_languages_ibfk_2'),
        ForeignKeyConstraint(['movie_id'], ['movies.movie_id'], name='movies_languages_ibfk_1'),
        Index('language_id', 'language_id')
    )

    movie_id: Mapped[int] = mapped_column(INTEGER(11), primary_key=True)
    language_id: Mapped[str] = mapped_column(String(10), primary_key=True)
    is_original: Mapped[int] = mapped_column(TINYINT(1), nullable=False, server_default=text('0'))

    language: Mapped['Languages'] = relationship('Languages', back_populates='movies_languages')
    movie: Mapped['Movies'] = relationship('Movies', back_populates='movies_languages')


class MoviesPersons(Base):
    __tablename__ = 'movies_persons'
    __table_args__ = (
        ForeignKeyConstraint(['movie_id'], ['movies.movie_id'], name='movies_persons_ibfk_1'),
        ForeignKeyConstraint(['person_id'], ['persons.person_id'], name='movies_persons_ibfk_2'),
        Index('person_id', 'person_id')
    )

    movie_id: Mapped[int] = mapped_column(INTEGER(11), primary_key=True)
    person_id: Mapped[int] = mapped_column(INTEGER(11), primary_key=True)
    staff_role: Mapped[str] = mapped_column(String(100), primary_key=True)
    department: Mapped[Optional[str]] = mapped_column(String(50))
    character_name: Mapped[Optional[str]] = mapped_column(String(255))
    billing_order: Mapped[Optional[int]] = mapped_column(INTEGER(11))

    movie: Mapped['Movies'] = relationship('Movies', back_populates='movies_persons')
    person: Mapped['Persons'] = relationship('Persons', back_populates='movies_persons')
