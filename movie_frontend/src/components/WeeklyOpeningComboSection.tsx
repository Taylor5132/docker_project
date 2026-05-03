import React from 'react';
import {
  BarChart, Bar, XAxis, YAxis,
  CartesianGrid, Tooltip, ResponsiveContainer, Cell,
} from 'recharts';
import type { WeeklyAudienceResponse, OpeningDayResponse } from '../types/analysis';

interface Props {
  weeklyData:      WeeklyAudienceResponse | null;
  openingDistData: OpeningDayResponse | null;
  loading:         boolean;
}

const DOW_ORDER = [2, 3, 4, 5, 6, 7, 1]; // 월~일

const WeeklyOpeningComboSection: React.FC<Props> = ({ weeklyData, openingDistData, loading }) => {
  if (loading) {
    return (
      <section className="analysis-section">
        <div style={{ textAlign: 'center', padding: '60px 0' }}>
          <div className="loading-spinner" />
          <p style={{ marginTop: 12, color: '#555' }}>주차별 관객 및 개봉 요일 데이터 분석 중...</p>
        </div>
      </section>
    );
  }
  if (!weeklyData || !openingDistData) return null;

  // ── 주차별 차트 데이터
  const weeklyBar = weeklyData.weekly_stats.map(s => ({
    week:        s.week_number === 99 ? '7주차+' : `${s.week_number}주차`,
    pct:         s.avg_pct,
    cumulative:  s.avg_cumulative_pct,
    isRemainder: s.week_number === 99,
    weekNum:     s.week_number,
  }));

  const WeeklyTooltip = ({ active, payload, label }: any) => {
    if (!active || !payload?.length) return null;
    const entry = weeklyBar.find(d => d.week === label);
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

  // ── 개봉 요일 차트 데이터
  const openingBar = DOW_ORDER
    .map(dow => openingDistData.days.find(d => d.open_dow === dow))
    .filter(Boolean)
    .map(d => ({
      day:      d!.day_name,
      ratio:    d!.open_ratio,
      count:    d!.movie_count,
      isWedThu: d!.open_dow === 4 || d!.open_dow === 5,
    }));

  const OpeningTooltip = ({ active, payload, label }: any) => {
    if (!active || !payload?.length) return null;
    const entry = openingBar.find(d => d.day === label);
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
      {/* ── 공통 KPI 3개 한 줄 */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 14, marginBottom: 24 }}>

        {/* KPI 1 — 1·2주차 집중도 */}
        <div style={{
          background: '#fff0f0', border: '1px solid rgba(220,38,38,0.2)',
          borderRadius: 12, padding: '20px 22px',
        }}>
          <div style={{ fontSize: 12, fontWeight: 600, color: '#dc2626', marginBottom: 8 }}>
            🔥 1·2주차 집중도
          </div>
          <div style={{ fontSize: 38, fontWeight: 800, color: '#991b1b', lineHeight: 1 }}>
            {weeklyData.w1w2_pct.toFixed(0)}%
          </div>
          <div style={{ fontSize: 12, color: '#555', marginTop: 6 }}>
            전체 관객의 {weeklyData.w1w2_pct.toFixed(0)}%가 1~2주차에 집중
          </div>
        </div>

        {/* KPI 2 — 수·목 개봉 비율 */}
        <div style={{
          background: '#f0f5ff', border: '1px solid rgba(0,96,247,0.2)',
          borderRadius: 12, padding: '20px 22px',
        }}>
          <div style={{ fontSize: 12, fontWeight: 600, color: '#0060F7', marginBottom: 8 }}>
            📅 수·목요일 개봉 비율
          </div>
          <div style={{ fontSize: 38, fontWeight: 800, color: '#0044cc', lineHeight: 1 }}>
            {openingDistData.wed_thu_ratio.toFixed(0)}%
          </div>
          <div style={{ fontSize: 12, color: '#555', marginTop: 6 }}>
            10편 중 {Math.round(openingDistData.wed_thu_ratio / 10)}편은 수·목요일 개봉
          </div>
        </div>

        {/* KPI 3 — 최다 개봉 요일 */}
        <div style={{
          background: '#f9f5ff', border: '1px solid rgba(124,58,237,0.18)',
          borderRadius: 12, padding: '20px 22px',
        }}>
          <div style={{ fontSize: 12, fontWeight: 600, color: '#7c3aed', marginBottom: 8 }}>
            🏆 최다 개봉 요일
          </div>
          <div style={{ fontSize: 38, fontWeight: 800, color: '#5b21b6', lineHeight: 1 }}>
            {openingDistData.dominant_day}요일
          </div>
          <div style={{ fontSize: 12, color: '#555', marginTop: 6 }}>
            전체 개봉의 {openingDistData.dominant_ratio.toFixed(1)}% 차지
          </div>
        </div>
      </div>

      {/* ── 차트 2개 나란히 */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>

        {/* 왼쪽 — 주차별 관객 비중 */}
        <div style={{
          background: '#fff', border: '1px solid rgba(0,0,0,0.09)',
          borderRadius: 14, padding: '24px',
        }}>
          <div style={{ fontSize: 14, fontWeight: 700, color: '#111', marginBottom: 3 }}>
            주차별 관객 비중
          </div>
          <div style={{ fontSize: 11, color: '#555', marginBottom: 18 }}>
            누적 관객 대비 주차별 % · 합계 = 100%
          </div>

          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={weeklyBar} margin={{ top: 6, right: 10, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" vertical={false} />
              <XAxis
                dataKey="week"
                tick={{ fill: '#222', fontSize: 11, fontWeight: 600 }}
                axisLine={false} tickLine={false}
              />
              <YAxis
                tick={{ fill: '#999', fontSize: 10 }}
                axisLine={false} tickLine={false}
                tickFormatter={v => `${v}%`}
                width={32}
              />
              <Tooltip content={<WeeklyTooltip />} />
              <Bar isAnimationActive={false} dataKey="pct" radius={[6, 6, 0, 0]} maxBarSize={60}>
                {weeklyBar.map((d, i) => (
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

          <div style={{ display: 'flex', gap: 14, marginTop: 10, paddingLeft: 2 }}>
            {[
              { color: '#0060F7', label: '1·2주차' },
              { color: '#b8ccf8', label: '3~6주차' },
              { color: '#e2e8f0', label: '7주차+' },
            ].map(item => (
              <div key={item.label} style={{ display: 'flex', alignItems: 'center', gap: 4, fontSize: 10, color: '#666' }}>
                <div style={{ width: 8, height: 8, borderRadius: 2, background: item.color }} />
                {item.label}
              </div>
            ))}
          </div>

          <div style={{
            marginTop: 12, padding: '12px 16px',
            background: '#fff5f0', border: '1px solid rgba(217,119,6,0.25)',
            borderRadius: 10, fontSize: 12, color: '#333', lineHeight: 1.6,
          }}>
            💡 전체 관객의 <strong style={{ color: '#0060F7' }}>{weeklyData.w1w2_pct.toFixed(0)}%</strong>가
            개봉 1~2주차에 집중됩니다.
          </div>
        </div>

        {/* 오른쪽 — 개봉 요일 분포 */}
        <div style={{
          background: '#fff', border: '1px solid rgba(0,0,0,0.09)',
          borderRadius: 14, padding: '24px',
        }}>
          <div style={{ fontSize: 14, fontWeight: 700, color: '#111', marginBottom: 3 }}>
            영화 개봉 요일 분포
          </div>
          <div style={{ fontSize: 11, color: '#555', marginBottom: 18 }}>
            한국 박스오피스 개봉 기준 · 요일별 개봉 비율 (%)
          </div>

          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={openingBar} margin={{ top: 6, right: 10, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" vertical={false} />
              <XAxis
                dataKey="day"
                tick={{ fill: '#222', fontSize: 11, fontWeight: 600 }}
                axisLine={false} tickLine={false}
                tickFormatter={v => `${v}`}
              />
              <YAxis
                tick={{ fill: '#999', fontSize: 10 }}
                axisLine={false} tickLine={false}
                tickFormatter={v => `${v}%`}
                width={32}
              />
              <Tooltip content={<OpeningTooltip />} />
              <Bar isAnimationActive={false} dataKey="ratio" radius={[6, 6, 0, 0]} maxBarSize={60}>
                {openingBar.map((d, i) => (
                  <Cell key={i} fill={d.isWedThu ? '#0060F7' : '#cbd5e1'} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>

          <div style={{ display: 'flex', gap: 14, marginTop: 10, paddingLeft: 2 }}>
            {[
              { color: '#0060F7', label: '수·목요일' },
              { color: '#cbd5e1', label: '기타 요일' },
            ].map(item => (
              <div key={item.label} style={{ display: 'flex', alignItems: 'center', gap: 4, fontSize: 10, color: '#666' }}>
                <div style={{ width: 8, height: 8, borderRadius: 2, background: item.color }} />
                {item.label}
              </div>
            ))}
          </div>

          <div style={{
            marginTop: 12, padding: '12px 16px',
            background: '#f0f5ff', border: '1px solid rgba(0,96,247,0.2)',
            borderRadius: 10, fontSize: 12, color: '#333', lineHeight: 1.6,
          }}>
            💡 영화의 <strong style={{ color: '#0060F7' }}>{openingDistData.wed_thu_ratio.toFixed(0)}%</strong>가
            수·목요일 개봉 → 첫 주말(토·일)까지 2~3일, <strong>1주차는 구조적으로 첫 주말로 압축</strong>됩니다.
          </div>
        </div>

      </div>
    </section>
  );
};

export default WeeklyOpeningComboSection;
