import React from 'react';
import {
  BarChart, Bar, XAxis, YAxis,
  CartesianGrid, Tooltip, ResponsiveContainer, Cell,
} from 'recharts';
import type { WeeklyAudienceResponse, OpeningDayResponse } from '../types/analysis';

interface Props {
  weeklyData:  WeeklyAudienceResponse | null;
  openingData: OpeningDayResponse | null;
  loading:     boolean;
}

const WeeklyOpeningSection: React.FC<Props> = ({ weeklyData, openingData, loading }) => {
  if (loading) {
    return (
      <section className="analysis-section">
        <div style={{ textAlign: 'center', padding: '60px 0' }}>
          <div className="loading-spinner" />
          <p style={{ marginTop: 12, color: '#555' }}>관객 집중도 데이터 분석 중...</p>
        </div>
      </section>
    );
  }
  if (!weeklyData || !openingData) return null;

  const barData = weeklyData.weekly_stats.map(s => ({
    week:    s.week_number === 99 ? '7주차+' : `${s.week_number}주차`,
    pct:     s.avg_pct,
    weekNum: s.week_number,
  }));

  const DOW_ORDER = [2, 3, 4, 5, 6, 7, 1];
  const openingChartData = DOW_ORDER
    .map(dow => openingData.days.find(d => d.open_dow === dow))
    .filter(Boolean)
    .map(d => ({
      day:      d!.day_name,
      ratio:    d!.open_ratio,
      isWedThu: d!.open_dow === 4 || d!.open_dow === 5,
    }));

  const WeeklyTooltip = ({ active, payload, label }: any) => {
    if (!active || !payload?.length) return null;
    const entry = barData.find(d => d.week === label);
    return (
      <div style={{
        background: '#fff', border: '1px solid #e0e0e0', borderRadius: 10,
        padding: '12px 16px', fontSize: 13, boxShadow: '0 4px 16px rgba(0,0,0,0.1)',
      }}>
        <div style={{ fontWeight: 700, marginBottom: 6 }}>{label}</div>
        <div>평균 관객 비중: <strong>{Number(payload[0]?.value).toFixed(1)}%</strong></div>
      </div>
    );
  };

  const OpeningTooltip = ({ active, payload, label }: any) => {
    if (!active || !payload?.length) return null;
    return (
      <div style={{
        background: '#fff', border: '1px solid #e0e0e0', borderRadius: 10,
        padding: '12px 16px', fontSize: 13, boxShadow: '0 4px 16px rgba(0,0,0,0.1)',
      }}>
        <div style={{ fontWeight: 700, marginBottom: 6 }}>{label}요일 개봉</div>
        <div>비율: <strong>{Number(payload[0]?.value).toFixed(1)}%</strong></div>
      </div>
    );
  };

  return (
    <section className="analysis-section">
      <div className="section-header">
        <h2 className="section-title">관객 집중도 & 개봉 요일 구조</h2>
        <p className="section-desc">
          주차별 관객 비중 · 개봉 요일 분포 · 한국 박스오피스 10년 평균
        </p>
      </div>

      {/* KPI 3개 한 줄 */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 14, marginBottom: 24 }}>
        <div style={{
          background: '#fff5f0', border: '1px solid rgba(220,38,38,0.2)',
          borderRadius: 12, padding: '18px 20px',
        }}>
          <div style={{ fontSize: 12, fontWeight: 600, color: '#dc2626', marginBottom: 6 }}>
            🔥 1·2주차 집중도
          </div>
          <div style={{ fontSize: 34, fontWeight: 800, color: '#991b1b', lineHeight: 1 }}>
            {weeklyData.w1w2_pct.toFixed(0)}%
          </div>
          <div style={{ fontSize: 12, color: '#555', marginTop: 5 }}>
            전체 관객의 {weeklyData.w1w2_pct.toFixed(0)}%가 1~2주차에 집중
          </div>
        </div>
        <div style={{
          background: '#f0f5ff', border: '1px solid rgba(0,96,247,0.2)',
          borderRadius: 12, padding: '18px 20px',
        }}>
          <div style={{ fontSize: 12, fontWeight: 600, color: '#0060F7', marginBottom: 6 }}>
            📅 수·목요일 개봉 비율
          </div>
          <div style={{ fontSize: 34, fontWeight: 800, color: '#0044cc', lineHeight: 1 }}>
            {openingData.wed_thu_ratio.toFixed(0)}%
          </div>
          <div style={{ fontSize: 12, color: '#555', marginTop: 5 }}>
            10편 중 {Math.round(openingData.wed_thu_ratio / 10)}편은 수·목요일 개봉
          </div>
        </div>
        <div style={{
          background: '#f9f5ff', border: '1px solid rgba(124,58,237,0.18)',
          borderRadius: 12, padding: '18px 20px',
        }}>
          <div style={{ fontSize: 12, fontWeight: 600, color: '#7c3aed', marginBottom: 6 }}>
            🏆 최다 개봉 요일
          </div>
          <div style={{ fontSize: 34, fontWeight: 800, color: '#5b21b6', lineHeight: 1 }}>
            {openingData.dominant_day}요일
          </div>
          <div style={{ fontSize: 12, color: '#555', marginTop: 5 }}>
            전체 개봉의 {openingData.dominant_ratio.toFixed(1)}% 차지
          </div>
        </div>
      </div>

      {/* 차트 2개 나란히 */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
        {/* 주차별 관객 비중 */}
        <div style={{
          background: '#fff', border: '1px solid rgba(0,0,0,0.09)',
          borderRadius: 14, padding: '20px',
        }}>
          <div style={{ fontSize: 14, fontWeight: 700, color: '#111', marginBottom: 4 }}>
            주차별 관객 비중 (%)
          </div>
          <div style={{ fontSize: 11, color: '#555', marginBottom: 16 }}>
            파란색 = 1·2주차 (사활 구간) · 합계 = 100%
          </div>
          <ResponsiveContainer width="100%" height={230}>
            <BarChart data={barData} margin={{ top: 5, right: 10, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" vertical={false} />
              <XAxis
                dataKey="week"
                tick={{ fill: '#222', fontSize: 12, fontWeight: 600 }}
                axisLine={false} tickLine={false}
              />
              <YAxis
                tick={{ fill: '#555', fontSize: 10 }}
                axisLine={false} tickLine={false}
                tickFormatter={v => `${v}%`}
              />
              <Tooltip content={<WeeklyTooltip />} />
              <Bar isAnimationActive={false} dataKey="pct" name="관객 비중" radius={[6, 6, 0, 0]} maxBarSize={64}>
                {barData.map((d, i) => (
                  <Cell
                    key={i}
                    fill={
                      d.weekNum === 99 ? '#e2e8f0'
                      : d.weekNum <= 2  ? '#0060F7'
                      : '#b8ccf8'
                    }
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
          <div style={{ display: 'flex', gap: 14, marginTop: 10, paddingLeft: 2 }}>
            {[
              { color: '#0060F7', label: '1·2주차 (사활 구간)' },
              { color: '#b8ccf8', label: '3~6주차' },
              { color: '#e2e8f0', label: '7주차 이후' },
            ].map(item => (
              <div key={item.label} style={{ display: 'flex', alignItems: 'center', gap: 4, fontSize: 11, color: '#555' }}>
                <div style={{ width: 9, height: 9, borderRadius: 2, background: item.color }} />
                {item.label}
              </div>
            ))}
          </div>
        </div>

        {/* 개봉 요일 분포 */}
        <div style={{
          background: '#fff', border: '1px solid rgba(0,0,0,0.09)',
          borderRadius: 14, padding: '20px',
        }}>
          <div style={{ fontSize: 14, fontWeight: 700, color: '#111', marginBottom: 4 }}>
            요일별 개봉 비율 (%)
          </div>
          <div style={{ fontSize: 11, color: '#555', marginBottom: 16 }}>
            파란색 = 수·목요일 (주요 개봉일) · 회색 = 나머지 요일
          </div>
          <ResponsiveContainer width="100%" height={230}>
            <BarChart data={openingChartData} margin={{ top: 5, right: 10, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" vertical={false} />
              <XAxis
                dataKey="day"
                tick={{ fill: '#222', fontSize: 13, fontWeight: 600 }}
                axisLine={false} tickLine={false}
              />
              <YAxis
                tick={{ fill: '#555', fontSize: 10 }}
                axisLine={false} tickLine={false}
                tickFormatter={v => `${v}%`}
              />
              <Tooltip content={<OpeningTooltip />} />
              <Bar isAnimationActive={false} dataKey="ratio" name="개봉 비율" radius={[6, 6, 0, 0]} maxBarSize={64}>
                {openingChartData.map((d, i) => (
                  <Cell key={i} fill={d.isWedThu ? '#0060F7' : '#cbd5e1'} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
          <div style={{ display: 'flex', gap: 14, marginTop: 10, paddingLeft: 2 }}>
            {[
              { color: '#0060F7', label: '수·목요일 (주요 개봉일)' },
              { color: '#cbd5e1', label: '기타 요일' },
            ].map(item => (
              <div key={item.label} style={{ display: 'flex', alignItems: 'center', gap: 4, fontSize: 11, color: '#555' }}>
                <div style={{ width: 9, height: 9, borderRadius: 2, background: item.color }} />
                {item.label}
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
};

export default WeeklyOpeningSection;
