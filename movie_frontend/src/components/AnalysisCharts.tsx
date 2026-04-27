import React from 'react';
import { Bar, Line, Pie, Doughnut, Radar, PolarArea, Bubble, Scatter } from 'react-chartjs-2';
import { Chart as ChartJS, registerables } from 'chart.js';

ChartJS.register(...registerables);

interface AnalysisChartsProps {
  configs: {
    type: string;
    chartData: any;
  }[];
}

const AnalysisCharts: React.FC<AnalysisChartsProps> = ({ configs }) => {
  const renderChart = (config: any) => {
    const { type, chartData } = config;
    
    // 🛡️ 방어 코드: 데이터가 없으면 에러 대신 메시지 출력
    if (!chartData || !chartData.datasets) {
      return <div className="p-4 text-gray-500 text-center">데이터 로드 실패</div>;
    }

    const options = {
      responsive: true,
      maintainAspectRatio: false,
      animation: { duration: 1000 }, // 💡 애니메이션 활성화
      plugins: { legend: { position: 'top' as const } }
    };

    switch (type) {
      case 'bar': return <Bar data={chartData} options={options} />;
      case 'line': return <Line data={chartData} options={options} />;
      case 'pie': return <Pie data={chartData} options={options} />;
      case 'doughnut': return <Doughnut data={chartData} options={options} />;
      case 'radar': return <Radar data={chartData} options={options} />;
      case 'polarArea': return <PolarArea data={chartData} options={options} />;
      case 'bubble': return <Bubble data={chartData} options={options} />;
      case 'scatter': return <Scatter data={chartData} options={options} />;
      default: return <Bar data={chartData} options={options} />;
    }
  };

  return <>{configs.map((c, idx) => <div key={idx} style={{height: '100%'}}>{renderChart(c)}</div>)}</>;
};

export default AnalysisCharts;
