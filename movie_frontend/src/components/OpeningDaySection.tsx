import React from 'react';
import {
  PieChart, Pie, Cell, Tooltip as PieTooltip,
  ScatterChart, Scatter, XAxis, YAxis, CartesianGrid,
  Tooltip as ScatterTooltip, ResponsiveContainer, Legend,
} from 'recharts';
import type { W1DayPatternResponse, WeekendPredictionResponse } from '../types/analysis';

interface Props {
  data:        W1DayPatternResponse | null;
  weekendData: WeekendPredictionResponse | null;
  loading:     boolean;
}

const toMan = (n: number) => {
  const man = n / 10000;
  return man >= 10000 ? `${(man / 10000).toFixed(1)}억` : `${Math.round(man).toLocaleString()}만`;
};

const DOW_ORDER = [2, 3, 4, 5, 6, 7, 1];
const WEEKDAY_COLORS = ['#e2e8f0', '#cbd5e1', '#b0bec5', '#94a3b8', '#78909c'];
const WEEKEND_COLOR  = '#0060F7';

const OpeningDaySection: React.FC<Props> = ({ data, weekendData, loading }) => {
  if (loading) {
    return (
      <section className="analysis-section">
        <div style={{ textAlign: 'center', padding: '60px 0' }}>
          <div className="loading-spinner" />
          <p style={{ marginTop: 12, color: '#555' }}>1주차 요일별 데이터 분석 중...</p>
        </div>
      </section>
    );
  }
  if (!data) return null;

  const sorted = DOW_ORDER
    .map(dow => data.day_stats.find(d => d.dow === dow))
    .filter(Boolean) as typeof data.day_stats;

  const totalAudi = sorted.reduce((sum, d) => sum + d.avg_audi, 0);
  const audiPct   = (audi: number) => parseFloat((audi / totalAudi * 100).toFixed(1));

  let weekdayIdx = 0;
  const chartData = sorted.map(d => ({
    name:      `${d.day_name}요일`,
    value:     audiPct(d.avg_audi),
    audi:      d.avg_audi,
    isWeekend: d.is_weekend,
    color:     d.is_weekend ? WEEKEND_COLOR : WEEKDAY_COLORS[weekdayIdx++ % WEEKDAY_COLORS.length],
  }));

  const weekendPct = parseFloat(
    chartData.filter(d => d.isWeekend).reduce((s, d) => s + d.value, 0).toFixed(0)
  );
  const peakDay = [...data.day_stats].sort((a, b) => b.avg_audi - a.avg_audi)[0];

  const r2Pct    = weekendData ? Math.round(weekendData.r_squared * 100) : null;
  const r2Color  = weekendData && weekendData.r_squared >= 0.7 ? '#7c3aed' : '#f5a623';
  const r2Bg     = weekendData && weekendData.r_squared >= 0.7 ? '#f5f0ff' : '#fffbf0';
  const r2Border = weekendData && weekendData.r_squared >= 0.7 ? 'rgba(124,58,237,0.2)' : 'rgba(245,166,35,0.3)';

  const DonutTooltip = ({ active, payload }: any) => {
    if (!active || !payload?.length) return null;
    const entry = payload[0]?.payload;
    return (
      <div style={{
        background: '#fff', border: '1px solid #e0e0e0', borderRadius: 10,
        padding: '12px 16px', fontSize: 13, boxShadow: '0 4px 16px rgba(0,0,0,0.1)',
      }}>
        <div style={{ fontWeight: 700, marginBottom: 6 }}>{entry.name}</div>
        <div>1주차 비중: <strong>{entry.value.toFixed(1)}%</strong></div>
        <div style={{ color: '#777', fontSize: 12, marginTop: 3 }}>
          평균 관객: {toMan(entry.audi)}명
        </div>
      </div>
    );
  };

  const ScatterTip = ({ active, payload }: any) => {
    if (!active || !payload?.length) return null;
    const pt = payload[0]?.payload;
    if (!pt) return null;
    return (
      <div style={{
        background: '#fff', border: '1px solid #e0e0e0', borderRadius: 10,
        padding: '12px 16px', fontSize: 13, boxShadow: '0 4px 16px rgba(0,0,0,0.1)',
        maxWidth: 200,
      }}>
        {pt.name && pt.name !== '-' && (
          <div style={{ fontWeight: 700, marginBottom: 6, color: '#111' }}>🎬 {pt.name}</div>
        )}
        <div style={{ color: '#0060F7' }}>첫 주말: <strong>{toMan(pt.x)}명</strong></div>
        <div style={{ color: '#555', marginTop: 3 }}>최종: <strong>{toMan(pt.y)}명</strong></div>
        {pt.x > 0 && (
          <div style={{ color: '#888', fontSize: 12, marginTop: 4 }}>
            멀티플: {(pt.y / pt.x).toFixed(1)}x
          </div>
        )}
      </div>
    );
  };

  return (
    <section className="analysis-section">
      <div className="section-header">
        <h2 className="section-title">1주차 요일 집중도 & 첫 주말 결정력</h2>
        <p className="section-desc">
          1주차 내 요일별 관객 비중 · 개봉 1주차 첫 주말 vs 최종 누적 관객 회귀 분석
        </p>
      </div>

      {/* KPI 3개 */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 14, marginBottom: 24 }}>
        <div style={{
          background: '#f0f5ff', border: '1px solid rgba(0,96,247,0.2)',
          borderRadius: 12, padding: '18px 20px',
        }}>
          <div style={{ fontSize: 12, fontWeight: 600, color: '#0060F7', marginBottom: 6 }}>
            📅 주말(토·일) 1주차 비중
          </div>
          <div style={{ fontSize: 34, fontWeight: 800, color: '#0044cc', lineHeight: 1 }}>
            {weekendPct}%
          </div>
          <div style={{ fontSize: 12, color: '#555', marginTop: 5 }}>
            1주차 관객이 토·일에 집중
          </div>
        </div>
        <div style={{
          background: '#f0faf3', border: '1px solid rgba(22,163,74,0.2)',
          borderRadius: 12, padding: '18px 20px',
        }}>
          <div style={{ fontSize: 12, fontWeight: 600, color: '#16a34a', marginBottom: 6 }}>
            🏆 1주차 최고 관객 요일
          </div>
          <div style={{ fontSize: 34, fontWeight: 800, color: '#15803d', lineHeight: 1 }}>
            {peakDay?.day_name}요일
          </div>
          <div style={{ fontSize: 12, color: '#555', marginTop: 5 }}>
            1주차 내 평균 {audiPct(peakDay?.avg_audi ?? 0)}% 비중
          </div>
        </div>
        <div style={{
          background: r2Bg, border: `1px solid ${r2Border}`,
          borderRadius: 12, padding: '18px 20px',
        }}>
          <div style={{ fontSize: 12, fontWeight: 600, color: r2Color, marginBottom: 6 }}>
            📐 결정계수 (R²)
          </div>
          <div style={{ fontSize: 34, fontWeight: 800, color: r2Color, lineHeight: 1 }}>
            {weekendData ? weekendData.r_squared.toFixed(2) : '—'}
          </div>
          <div style={{ fontSize: 12, color: '#555', marginTop: 5 }}>
            첫 주말이 최종 성적의 {r2Pct ?? '—'}%를 결정
          </div>
        </div>
      </div>

      {/* 도넛(왼쪽) + 산점도(오른쪽) */}
      <div style={{ display: 'grid', gridTemplateColumns: '380px 1fr', gap: 16 }}>

        {/* 도넛 차트 */}
        <div style={{
          background: '#fff', border: '1px solid rgba(0,0,0,0.09)',
          borderRadius: 14, padding: '20px',
        }}>
          <div style={{ fontSize: 14, fontWeight: 700, color: '#111', marginBottom: 4 }}>
            요일별 1주차 관객 비중 (%)
          </div>
          <div style={{ fontSize: 11, color: '#555', marginBottom: 12 }}>
            파란색 = 주말(토·일) · 회색 계열 = 평일
          </div>
          <div style={{ position: 'relative', width: 340, height: 290, margin: '0 auto' }}>
            <PieChart width={340} height={290}>
              <Pie isAnimationActive={false}
                data={chartData}
                cx={170}
                cy={145}
                innerRadius={82}
                outerRadius={110}
                paddingAngle={2}
                dataKey="value"
                labelLine={false}
                label={({ value, cx: pcx, cy: pcy, midAngle, outerRadius: or }) => {
                  const RADIAN = Math.PI / 180;
                  const radius = or + 24;
                  const x = pcx + radius * Math.cos(-(midAngle ?? 0) * RADIAN);
                  const y = pcy + radius * Math.sin(-(midAngle ?? 0) * RADIAN);
                  if (value < 4) return null;
                  return (
                    <text
                      x={x} y={y}
                      textAnchor={x > pcx ? 'start' : 'end'}
                      dominantBaseline="central"
                      fontSize={11} fill="#444" fontWeight={600}
                    >
                      {`${value}%`}
                    </text>
                  );
                }}
              >
                {chartData.map((entry, index) => (
                  <Cell key={`cell-${index}`} fill={entry.color} />
                ))}
              </Pie>
              <PieTooltip content={<DonutTooltip />} />
            </PieChart>
            {/* 중앙 라벨 */}
            <div style={{
              position: 'absolute', top: '50%', left: '50%',
              transform: 'translate(-50%, -50%)',
              textAlign: 'center', pointerEvents: 'none',
            }}>
              <div style={{ fontSize: 28, fontWeight: 900, color: '#0060F7', lineHeight: 1 }}>
                {weekendPct}%
              </div>
              <div style={{ fontSize: 11, fontWeight: 600, color: '#555', marginTop: 4 }}>주말(토·일)</div>
              <div style={{ fontSize: 10, color: '#888', marginTop: 2 }}>1주차 집중도</div>
            </div>
          </div>
        </div>

        {/* 산점도 */}
        <div style={{
          background: '#fff', border: '1px solid rgba(0,0,0,0.09)',
          borderRadius: 14, padding: '20px',
        }}>
          <div style={{ fontSize: 14, fontWeight: 700, color: '#111', marginBottom: 4 }}>
            개봉 1주차 첫 주말 관객 vs 최종 누적 관객
          </div>
          <div style={{ fontSize: 11, color: '#555', marginBottom: 16 }}>
            점 하나 = 영화 한 편 · 우측 상단으로 갈수록 첫 주말도 강하고 최종 성적도 높음
          </div>
          {weekendData ? (
            <ResponsiveContainer width="100%" height={290}>
              <ScatterChart margin={{ top: 10, right: 20, left: 10, bottom: 30 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                <XAxis
                  type="number" dataKey="x" name="개봉 1주차 주말 관객"
                  tickFormatter={v => `${(v / 10000).toFixed(0)}만`}
                  tick={{ fill: '#555', fontSize: 11 }}
                  axisLine={false} tickLine={false}
                  label={{ value: '개봉 1주차 첫 주말 관객수', position: 'insideBottom', offset: -18, fill: '#888', fontSize: 11 }}
                />
                <YAxis
                  type="number" dataKey="y" name="최종 누적 관객"
                  tickFormatter={v => `${(v / 10000).toFixed(0)}만`}
                  tick={{ fill: '#555', fontSize: 11 }}
                  axisLine={false} tickLine={false}
                  label={{ value: '최종 누적 관객', angle: -90, position: 'insideLeft', offset: 10, fill: '#888', fontSize: 11 }}
                />
                <ScatterTooltip content={<ScatterTip />} />
                <Legend verticalAlign="top" height={28} formatter={(v) => <span style={{ fontSize: 11, color: '#333' }}>{v}</span>} />
                <Scatter isAnimationActive={false}
                  name="영화별 데이터"
                  data={weekendData.scatter}
                  fill="#0060F7" opacity={0.45} r={4}
                />
                <Scatter isAnimationActive={false}
                  name={`회귀선 (R²=${weekendData.r_squared.toFixed(2)})`}
                  data={weekendData.regression_line}
                  line={{ stroke: '#dc2626', strokeWidth: 2 }}
                  lineType="joint"
                  fill="none"
                  r={0}
                  legendType="line"
                />
              </ScatterChart>
            </ResponsiveContainer>
          ) : (
            <div style={{ height: 290, display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#aaa', fontSize: 13 }}>
              데이터 로딩 중...
            </div>
          )}
        </div>
      </div>
    </section>
  );
};

export default OpeningDaySection;
