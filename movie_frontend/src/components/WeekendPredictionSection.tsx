import React from 'react';
import {
  ScatterChart, Scatter, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer,
  BarChart, Bar, Cell,
} from 'recharts';
import type { WeekendPredictionResponse } from '../types/analysis';

interface Props {
  data:    WeekendPredictionResponse | null;
  loading: boolean;
}

const toMan = (n: number) => {
  const man = n / 10000;
  return man >= 10000 ? `${(man / 10000).toFixed(1)}억` : `${Math.round(man).toLocaleString()}만`;
};

const WeekendPredictionSection: React.FC<Props> = ({ data, loading }) => {
  if (loading) {
    return (
      <section className="analysis-section">
        <div style={{ textAlign: 'center', padding: '60px 0' }}>
          <div className="loading-spinner" />
          <p style={{ marginTop: 12, color: '#555' }}>가설 검증 데이터 분석 중...</p>
        </div>
      </section>
    );
  }
  if (!data) return null;

  const r2Pct      = Math.round(data.r_squared * 100);
  const isStrong   = data.r_squared >= 0.7;
  const isModerate = data.r_squared >= 0.4 && data.r_squared < 0.7;

  const r2Color  = isStrong ? '#0060F7' : isModerate ? '#f5a623' : '#dc2626';
  const r2Bg     = isStrong ? '#f0f5ff' : isModerate ? '#fffbf0' : '#fff0f0';
  const r2Border = isStrong ? 'rgba(0,96,247,0.2)' : isModerate ? 'rgba(245,166,35,0.3)' : 'rgba(220,38,38,0.2)';
  const r2Label  = isStrong ? '강한 상관관계' : isModerate ? '보통 상관관계' : '약한 상관관계';

  const ScatterTooltip = ({ active, payload }: any) => {
    if (!active || !payload?.length) return null;
    const pt = payload[0]?.payload;
    if (!pt) return null;
    return (
      <div style={{
        background: '#fff', border: '1px solid #e0e0e0', borderRadius: 10,
        padding: '12px 16px', fontSize: 13, boxShadow: '0 4px 16px rgba(0,0,0,0.1)',
        maxWidth: 220,
      }}>
        {pt.name && pt.name !== '-' && (
          <div style={{ fontWeight: 700, marginBottom: 6, color: '#111' }}>🎬 {pt.name}</div>
        )}
        <div style={{ color: '#0060F7' }}>
          첫 주말: <strong>{toMan(pt.x)}명</strong>
        </div>
        <div style={{ color: '#555', marginTop: 3 }}>
          최종: <strong>{toMan(pt.y)}명</strong>
        </div>
        {pt.x > 0 && (
          <div style={{ color: '#888', fontSize: 12, marginTop: 4 }}>
            멀티플라이어: {(pt.y / pt.x).toFixed(1)}x
          </div>
        )}
      </div>
    );
  };

  const QuartileTooltip = ({ active, payload, label }: any) => {
    if (!active || !payload?.length) return null;
    const q = data.quartiles.find(q => q.label === label);
    return (
      <div style={{
        background: '#fff', border: '1px solid #e0e0e0', borderRadius: 10,
        padding: '12px 16px', fontSize: 13, boxShadow: '0 4px 16px rgba(0,0,0,0.1)',
      }}>
        <div style={{ fontWeight: 700, marginBottom: 6 }}>{label}</div>
        <div>평균 최종 관객: <strong>{toMan(Number(payload[0]?.value))}명</strong></div>
        {q && (
          <div style={{ color: '#777', fontSize: 12, marginTop: 3 }}>
            개봉 1주차 주말 범위: {q.range}
          </div>
        )}
      </div>
    );
  };

  const quartileColors = ['#cbd5e1', '#93c5fd', '#3b82f6', '#0060F7'];

  return (
    <section className="analysis-section">
      <div className="section-header">
        <h2 className="section-title">가설 검증 — 개봉 첫 주말이 최종 성적을 결정한다</h2>
        <p className="section-desc">
          개봉 1주차 주말(토·일) 관객수 vs 최종 누적 관객수 · 선형 회귀 R² 분석
        </p>
      </div>

      {/* R² KPI */}
      <div style={{
        background: r2Bg, border: `1px solid ${r2Border}`,
        borderRadius: 14, padding: '28px 32px', marginBottom: 24,
        display: 'flex', alignItems: 'center', gap: 28,
      }}>
        <div>
          <div style={{ fontSize: 12, fontWeight: 600, color: r2Color, marginBottom: 8 }}>
            📐 결정계수 (R²)
          </div>
          <div style={{ fontSize: 56, fontWeight: 900, color: r2Color, lineHeight: 1 }}>
            {data.r_squared.toFixed(2)}
          </div>
          <div style={{ fontSize: 14, color: r2Color, fontWeight: 700, marginTop: 6 }}>
            {r2Label}
          </div>
        </div>
        <div style={{
          flex: 1, fontSize: 15, color: '#222', lineHeight: 1.8,
          borderLeft: `2px solid ${r2Border}`, paddingLeft: 28,
        }}>
          <strong>개봉 첫 주말(토·일) 관객수가</strong><br />
          최종 누적 관객수의&nbsp;
          <strong style={{ color: r2Color, fontSize: 18 }}>{r2Pct}%</strong>를 설명합니다.
          <div style={{ fontSize: 12, color: '#777', marginTop: 8 }}>
            분석 영화 {data.total_movies.toLocaleString()}편 ·&nbsp;
            기울기 {data.slope.toFixed(3)} ·&nbsp;
            p-value {data.p_value < 0.001 ? '< 0.001' : data.p_value.toFixed(4)}
          </div>
        </div>
      </div>

      {/* 산점도 */}
      <div style={{
        background: '#fff', border: '1px solid rgba(0,0,0,0.09)',
        borderRadius: 14, padding: '24px', marginBottom: 20,
      }}>
        <div style={{ fontSize: 15, fontWeight: 700, color: '#111', marginBottom: 4 }}>
          개봉 1주차 첫 주말(토·일) 관객 vs 최종 누적 관객 — 산점도
        </div>
        <div style={{ fontSize: 12, color: '#555', marginBottom: 20 }}>
          점 하나 = 영화 한 편 · 우측 상단으로 갈수록 첫 주말도 강하고 최종 성적도 높음
        </div>
        <ResponsiveContainer width="100%" height={360}>
          <ScatterChart margin={{ top: 10, right: 20, left: 10, bottom: 20 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
            <XAxis
              type="number" dataKey="x" name="개봉 1주차 주말 관객"
              tickFormatter={v => `${(v / 10000).toFixed(0)}만`}
              tick={{ fill: '#555', fontSize: 11 }}
              axisLine={false} tickLine={false}
              label={{ value: '개봉 1주차 첫 주말 관객수', position: 'insideBottom', offset: -10, fill: '#888', fontSize: 12 }}
            />
            <YAxis
              type="number" dataKey="y" name="최종 누적 관객"
              tickFormatter={v => `${(v / 10000).toFixed(0)}만`}
              tick={{ fill: '#555', fontSize: 11 }}
              axisLine={false} tickLine={false}
              label={{ value: '최종 누적 관객', angle: -90, position: 'insideLeft', offset: 10, fill: '#888', fontSize: 12 }}
            />
            <Tooltip content={<ScatterTooltip />} />
            <Scatter isAnimationActive={false} data={data.scatter} fill="#0060F7" opacity={0.45} r={4} />
          </ScatterChart>
        </ResponsiveContainer>
      </div>

      {/* 분위수 바차트 */}
      <div style={{
        background: '#fff', border: '1px solid rgba(0,0,0,0.09)',
        borderRadius: 14, padding: '24px',
      }}>
        <div style={{ fontSize: 15, fontWeight: 700, color: '#111', marginBottom: 4 }}>
          개봉 1주차 첫 주말 성적 구간별 평균 최종 관객
        </div>
        <div style={{ fontSize: 12, color: '#555', marginBottom: 20 }}>
          하위 25%(Q1)~상위 25%(Q4) · 첫 주말이 강할수록 최종 성적도 선형으로 상승
        </div>
        <ResponsiveContainer width="100%" height={240}>
          <BarChart
            data={data.quartiles}
            margin={{ top: 10, right: 20, left: 20, bottom: 0 }}
          >
            <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" vertical={false} />
            <XAxis
              dataKey="label"
              tick={{ fill: '#222', fontSize: 12, fontWeight: 600 }}
              axisLine={false} tickLine={false}
            />
            <YAxis
              tick={{ fill: '#555', fontSize: 11 }}
              axisLine={false} tickLine={false}
              tickFormatter={v => `${(v / 10000).toFixed(0)}만`}
            />
            <Tooltip content={<QuartileTooltip />} />
            <Bar isAnimationActive={false} dataKey="avg_final" name="평균 최종 관객" radius={[7,7,0,0]} maxBarSize={90}>
              {data.quartiles.map((_, i) => (
                <Cell key={i} fill={quartileColors[i] ?? '#0060F7'} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>

        <div style={{
          marginTop: 16, padding: '14px 18px',
          background: r2Bg, border: `1px solid ${r2Border}`,
          borderRadius: 10, fontSize: 13, color: '#222', lineHeight: 1.7,
        }}>
          💡 <strong>결론:</strong>&nbsp;
          R²={data.r_squared.toFixed(2)}으로&nbsp;
          <strong style={{ color: r2Color }}>개봉 첫 주말이 최종 성적의 {r2Pct}%를 결정</strong>합니다.
          분위수 차트에서도 Q1→Q4로 갈수록 최종 관객이 단계적으로 상승하여
          이 관계가 통계적으로 유의미함을 확인할 수 있습니다.
        </div>
      </div>
    </section>
  );
};

export default WeekendPredictionSection;
