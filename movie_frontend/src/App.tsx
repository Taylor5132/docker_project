// src/App.tsx
import MovieReportPage from './pages/MovieReportPage'; // 새로 만든 파일 임포트
import React from 'react'; // React 임포트 추가
import { Routes, Route } from 'react-router-dom';
import Header from './components/Header';
import Footer from './components/Footer';      // 🌟 점 하나(./)가 맞아!
import MainPage from './pages/MainPage';
import AnalysisPage from './pages/AnalysisPage';      

function App() {
  return (
    <div className="app-container">
      <Header />

      <main className="main-content">
        <Routes>
          <Route path="/" element={<MainPage />} />
          <Route path="/report/:id" element={<MovieReportPage />} />
	  <Route path="/analysis" element={<AnalysisPage />} />
          <Route path="*" element={<div style={{padding: "20px"}}>페이지를 찾을 수 없습니다.</div>} />
        </Routes>
      </main>

      <Footer />
    </div>
  );
}

export default App;
