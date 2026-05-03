import React from 'react';
import { Link } from 'react-router-dom'; // 👈 1. Link 컴포넌트 가져오기
import '../styles/Header.css';
import logo from '../assets/logo.png';

const Header: React.FC = () => {
  return (
    <header className="header-full-width">
      <div className="header-container">
        {/* 로고 영역 */}
        <div className="logo-area">
          {/* 👈 2. a 태그 대신 Link 사용, href 대신 to 사용 */}
          <Link to="/">
            {/* 로고 이미지가 있으면 이미지, 없으면 텍스트라도 나오게 */}
            <img src={logo} alt="MOVIE INDEX" className="logo-img" />
          </Link>
        </div>

        {/* 메뉴 영역 */}
        <nav className="nav-menu">
          {/* 👈 3. a 태그를 Link로 변경 */}
          <Link to="/analysis" className="nav-item">분석</Link>
        </nav>
      </div>
    </header>
  );
};

export default Header;
