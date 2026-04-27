import React from 'react';
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, Cell,
} from 'recharts';
import type { OpeningDayResponse } from '../types/analysis';

interface Props {
  data:    OpeningDayResponse | null;
  loading: boolean;
}

const OpeningDayDistSection: React.FC<Props> = ({ data, loading }) => {
  if (loading) {
    return (
      <section className="analysis-section">
        <div style={{ textAlign: 'center', padding: '60px 0' }}>
          <div className="loading-spinner" />
          <p style={{ marginTop: 12, color: '#555' }}>개봉 요일 데이터 분석 중...</p>
        </div>
      </section>
    );
  }
  if (!data) return null;

  // 월(2)~일(1) 순서로 정렬
  const DOW_ORDER = [2, 3, 4, 5, 6, 7, 1];
  const chartData = DOW_ORDER
    .map(dow => data.days.find(d => d.open_dow === dow))
    .filter(Boolean)
    .map(d => ({
      day:       d!.day_name,
      ratio:     d!.open_ratio,
      count:     d!.movie_count,
      dow:       d!.open_dow,
      isWedThu:  d!.open_dow === 4 || d!.open_dow === 5,  // 수=4, 목=5
    }));

  const DayTooltip = ({ active, payload, label }: any) => {
    if (!active || !payload?.length) return null;
    const entry = chartData.find(d => d.day === label);
    return (
      <div style={{
        background: '#fff', border: '1px solid #e0e0e0', borderRadius: 10,
        padding: '12px 16px', fontSize: 13, boxShadow: '0 4px 16px rgba(0,0,0,0.1)',
      }}>
        <div style={{ fontWeight: 700, marginBottom: 6 }}>{label}요일 개봉</div>
        <div>비율: <strong>{Number(payload[0]?.value).toFixed(1)}%</strong></div>
        {entry && (
          <div style={{ color: '#777', fontSize: 12, marginTop: 3 }}>
            {entry.count.toLocaleString()}편
          </div>
        )}
      </div>
    );
  };

  return (
    <section className="analysis-section">
      <div className="section-header">
        <h2 className="section-title">영화 개봉 요일 분포</h2>
        <p className="section-desc">
          한국 박스오피스 개봉 영화 기준 · 어느 요일에 가장 많이 개봉하는가
        </p>
      </div>

      {/* KPI 2개 */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14, marginBottom: 24 }}>
        <div style={{
          background: '#f0f5ff', border: '1px solid rgba(0,96,247,0.2)',
          borderRadius: 12, padding: '20px 22px',
        }}>
          <div style={{ fontSize: 12, fontWeight: 600, color: '#0060F7', marginBottom: 8 }}>
            📅 수·목요일 개봉 비율
          </div>
          <div style={{ fontSize: 38, fontWeight: 800, color: '#0044cc', lineHeight: 1 }}>
            {data.wed_thu_ratio.toFixed(0)}%
          </div>
          <div style={{ fontSize: 12, color: '#555', marginTop: 6 }}>
            10편 중 {Math.round(data.wed_thu_ratio / 10)}편은 수요일 또는 목요일 개봉
          </div>
        </div>
        <div style={{
          background: '#f9f5ff', border: '1px solid rgba(124,58,237,0.18)',
          borderRadius: 12, padding: '20px 22px',
        }}>
          <div style={{ fontSize: 12, fontWeight: 600, color: '#7c3aed', marginBottom: 8 }}>
            🏆 최다 개봉 요일
          </div>
          <div style={{ fontSize: 38, fontWeight: 800, color: '#5b21b6', lineHeight: 1 }}>
            {data.dominant_day}요일
          </div>
          <div style={{ fontSize: 12, color: '#555', marginTop: 6 }}>
            전체 개봉의 {data.dominant_ratio.toFixed(1)}% 차지
          </div>
        </div>
      </div>

      {/* 바차트 */}
      <div style={{
        background: '#fff', border: '1px solid rgba(0,0,0,0.09)',
        borderRadius: 14, padding: '24px',
      }}>
        <div style={{ fontSize: 15, fontWeight: 700, color: '#111', marginBottom: 4 }}>
          요일별 개봉 비율 (%)
        </div>
        <div style={{ fontSize: 12, color: '#555', marginBottom: 20 }}>
          파란색 = 수·목요일 (주요 개봉일) · 회색 = 나머지 요일
        </div>

        <ResponsiveContainer width="100%" height={260}>
          <BarChart data={chartData} margin={{ top: 10, right: 20, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" vertical={false} />
            <XAxis
              dataKey="day"
              tick={{ fill: '#222', fontSize: 14, fontWeight: 600 }}
              axisLine={false} tickLine={false}
              tickFormatter={v => `${v}`}
            />
            <YAxis
              tick={{ fill: '#222', fontSize: 11 }}
              axisLine={false} tickLine={false}
              tickFormatter={v => `${v}%`}
            />
            <Tooltip content={<DayTooltip />} />
            <Bar isAnimationActive={false} dataKey="ratio" name="개봉 비율" radius={[7, 7, 0, 0]} maxBarSize={70}>
              {chartData.map((d, i) => (
                <Cell key={i} fill={d.isWedThu ? '#0060F7' : '#cbd5e1'} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>

        {/* 범례 */}
        <div style={{ display: 'flex', gap: 18, marginTop: 12, paddingLeft: 4 }}>
          {[
            { color: '#0060F7', label: '수·목요일 (주요 개봉일)' },
            { color: '#cbd5e1', label: '기타 요일' },
          ].map(item => (
            <div key={item.label} style={{ display: 'flex', alignItems: 'center', gap: 5, fontSize: 11, color: '#555' }}>
              <div style={{ width: 10, height: 10, borderRadius: 2, background: item.color }} />
              {item.label}
            </div>
          ))}
        </div>

        <div style={{
          marginTop: 14, padding: '14px 18px',
          background: '#f0f5ff', border: '1px solid rgba(0,96,247,0.2)',
          borderRadius: 10, fontSize: 13, color: '#222', lineHeight: 1.7,
        }}>
          💡 <strong>인사이트:</strong>&nbsp;
          영화의 <strong style={{ color: '#0060F7' }}>{data.wed_thu_ratio.toFixed(0)}%</strong>가
          수·목요일에 개봉합니다. 수요일 개봉 기준 첫 주말(토·일)까지 3~4일,
          목요일 개봉 기준 2~3일이 남습니다.
          즉 <strong>1주차 관객의 대부분은 첫 주말에 집중</strong>될 수밖에 없는 구조입니다.
        </div>
      </div>
    </section>
  );
};

export default OpeningDayDistSection;
