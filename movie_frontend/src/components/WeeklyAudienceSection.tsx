import React from 'react';
import {
  BarChart, Bar, XAxis, YAxis,
  CartesianGrid, Tooltip, ResponsiveContainer, Cell,
} from 'recharts';
import type { WeeklyAudienceResponse } from '../types/analysis';

interface Props {
  data:    WeeklyAudienceResponse | null;
  loading: boolean;
}

const WeeklyAudienceSection: React.FC<Props> = ({ data, loading }) => {
  if (loading) {
    return (
      <section className="analysis-section">
        <div style={{ textAlign: 'center', padding: '60px 0' }}>
          <div className="loading-spinner" />
          <p style={{ marginTop: 12, color: '#555' }}>주차별 관객 데이터 분석 중...</p>
        </div>
      </section>
    );
  }
  if (!data) return null;

  const barData = data.weekly_stats.map(s => ({
    week:        s.week_number === 99 ? '7주차+' : `${s.week_number}주차`,
    pct:         s.avg_pct,
    cumulative:  s.avg_cumulative_pct,
    isRemainder: s.week_number === 99,
    weekNum:     s.week_number,
  }));

  const BarTooltip = ({ active, payload, label }: any) => {
    if (!active || !payload?.length) return null;
    const entry = barData.find(d => d.week === label);
    return (
      <div style={{
        background: '#fff', border: '1px solid #e0e0e0', borderRadius: 10,
        padding: '12px 16px', fontSize: 13, boxShadow: '0 4px 16px rgba(0,0,0,0.1)',
      }}>
        <div style={{ fontWeight: 700, marginBottom: 6 }}>{label}</div>
        <div>평균 관객 비중: <strong>{Number(payload[0]?.value).toFixed(1)}%</strong></div>
        <div style={{ color: '#777', fontSize: 12, marginTop: 3 }}>
          누적: {entry?.cumulative?.toFixed(1)}%
        </div>
      </div>
    );
  };

  return (
    <section className="analysis-section">
      <div className="section-header">
        <h2 className="section-title">주차별 관객 비중</h2>
        <p className="section-desc">
          누적 관객 대비 주차별 관객 비중 · 개봉 1~6주차 + 7주차+ 합계 = 100%
        </p>
      </div>

      {/* KPI */}
      <div style={{
        display: 'inline-flex', alignItems: 'center', gap: 16,
        background: '#fff0f0', border: '1px solid rgba(220,38,38,0.2)',
        borderRadius: 12, padding: '18px 26px', marginBottom: 24,
      }}>
        <div style={{ fontSize: 12, fontWeight: 600, color: '#dc2626' }}>🔥 1·2주차 집중도</div>
        <div style={{ fontSize: 38, fontWeight: 800, color: '#991b1b', lineHeight: 1 }}>
          {data.w1w2_pct.toFixed(0)}%
        </div>
        <div style={{ fontSize: 12, color: '#555', maxWidth: 180, lineHeight: 1.5 }}>
          평균적으로 전체 관객의<br />
          <strong>{data.w1w2_pct.toFixed(0)}%</strong>가 1~2주차에 관람
        </div>
      </div>

      {/* 바차트 */}
      <div style={{
        background: '#fff', border: '1px solid rgba(0,0,0,0.09)',
        borderRadius: 14, padding: '24px',
      }}>
        <div style={{ fontSize: 15, fontWeight: 700, color: '#111', marginBottom: 4 }}>
          전체 평균 — 주차별 관객 비중 (누적 관객 대비 %)
        </div>
        <div style={{ fontSize: 12, color: '#555', marginBottom: 20 }}>
          1·2주차(파란색)가 사활 구간 · 합계 = 100%
        </div>

        <ResponsiveContainer width="100%" height={260}>
          <BarChart data={barData} margin={{ top: 10, right: 20, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" vertical={false} />
            <XAxis
              dataKey="week"
              tick={{ fill: '#222', fontSize: 13, fontWeight: 600 }}
              axisLine={false} tickLine={false}
            />
            <YAxis
              tick={{ fill: '#222', fontSize: 11 }}
              axisLine={false} tickLine={false}
              tickFormatter={v => `${v}%`}
            />
            <Tooltip content={<BarTooltip />} />
            <Bar isAnimationActive={false} dataKey="pct" name="관객 비중" radius={[7, 7, 0, 0]} maxBarSize={80}>
              {barData.map((d, i) => (
                <Cell
                  key={i}
                  fill={
                    d.isRemainder ? '#e2e8f0'
                    : d.weekNum <= 2 ? '#0060F7'
                    : '#b8ccf8'
                  }
                />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>

        <div style={{ display: 'flex', gap: 18, marginTop: 12, paddingLeft: 4 }}>
          {[
            { color: '#0060F7', label: '1·2주차 (사활 구간)' },
            { color: '#b8ccf8', label: '3~6주차' },
            { color: '#e2e8f0', label: '7주차 이후' },
          ].map(item => (
            <div key={item.label} style={{ display: 'flex', alignItems: 'center', gap: 5, fontSize: 11, color: '#555' }}>
              <div style={{ width: 10, height: 10, borderRadius: 2, background: item.color }} />
              {item.label}
            </div>
          ))}
        </div>

        <div style={{
          marginTop: 14, padding: '14px 18px',
          background: '#fff5f0', border: '1px solid rgba(217,119,6,0.25)',
          borderRadius: 10, fontSize: 13, color: '#222', lineHeight: 1.7,
        }}>
          💡 <strong>인사이트:</strong>&nbsp;
          한국 박스오피스 평균 <strong style={{ color: '#0060F7' }}>{data.w1w2_pct.toFixed(0)}%</strong>가
          개봉 1~2주차에 집중됩니다. 그렇다면 1주차 안에서 어느 시점이 핵심일까요?
        </div>
      </div>
    </section>
  );
};

export default WeeklyAudienceSection;
