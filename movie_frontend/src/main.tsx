import React from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
// 1. 데브툴 부품 가져오기 (추가)
import { ReactQueryDevtools } from '@tanstack/react-query-devtools'; 
import App from './App';
import './index.css'

const queryClient = new QueryClient();

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
      {/* 2. 데브툴 컴포넌트 넣기 (추가) */}
      {/* initialIsOpen={false}는 처음에 닫혀있게 설정하는 거예요 */}
      <ReactQueryDevtools initialIsOpen={false} /> 
    </QueryClientProvider>
  </React.StrictMode>
);
