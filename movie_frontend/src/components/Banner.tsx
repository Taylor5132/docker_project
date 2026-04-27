import React from 'react';
import SearchBar from './SearchBar';
import '../styles/Banner.css';
import bannerImg from '../assets/main_banner.png'; // 배너 이미지 가져오기

// MainPage에서 관리하는 검색어 상태를 그대로 받아옵니다.
interface BannerProps {
  searchTerm: string;
  setSearchTerm: (value: string) => void;
}

const Banner: React.FC<BannerProps> = ({ searchTerm, setSearchTerm }) => {
  return (
    <section
      className="main-banner"
      style={{ backgroundImage: `url(${bannerImg})` }}
    >
      <div className="banner-content">
        <h2 className="banner-title">MOVIE INDEX</h2>
        {/* 배너 안에 SearchBar를 넣고, MainPage의 상태와 연결! */}
        <SearchBar
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
        />
      </div>
    </section>
  );
};

export default Banner;
