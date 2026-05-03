// api/instance.ts
import axios from 'axios';

const instance = axios.create({
  // Nginx 리버스 프록시 설정 덕분에 포트 번호를 적지 않아도 됩니다.
  // 브라우저는 현재 접속한 주소(192.168.56.101) 뒤에 자동으로 /api를 붙여 요청합니다.
  baseURL: '/api', 
  headers: {
    'Content-Type': 'application/json',
  },
  // 일반 API: 10초. 분석 엔드포인트는 analysisApi에서 per-request로 오버라이드
  timeout: 10000,
});

export default instance;
