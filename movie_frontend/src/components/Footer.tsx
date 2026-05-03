import React from 'react';
import logo from '../assets/logo.png'; // 🌟 import 경로 수정
import '../styles/Footer.css';

const Footer: React.FC = () => {
  return (
    <footer className="footer-full-bg">
      <div className="footer-container-inner">
        {/* 1. 로고 영역 */}
        <div className="footer-logo-area">
          {/* src 부분을 새로운 변수명 logo로 변경 */}
          <img src={logo} alt="MOVIE INDEX" className="footer-logo-img" />
        </div>

        {/* 2. 회사 정보 영역 */}
        <div className="footer-info-area">
          <p className="footer-info-line">
            COMPANY MOVIE INDEX · OWNER 김봉수 · BUSINESS LICENSE 111-22-33333 · ONLINE SALES LICENSE 제 2026-서울-9999호
          </p>
          <p className="footer-info-line">
            ADDRESS 서울특별시 종로구 인사동길 12 15층 · MAIL movie_index@gmail.com · CALL CENTER 1234-1234 ·
          </p>
          <p className="footer-copyright">
            Copyright© 2026 CineLog. All rights reserved.
          </p>
        </div>
      </div>
    </footer>
  );
};

export default Footer;
