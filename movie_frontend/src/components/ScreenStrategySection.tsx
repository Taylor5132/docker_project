import React from 'react';
import {
  ScatterChart, Scatter, XAxis, YAxis, CartesianGrid,
  Tooltip, Legend, ResponsiveContainer,
  BarChart, Bar, Cell,
} from 'recharts';
import type { ScreenStrategyResponse } from '../types/analysis';

interface Props {
  data:       ScreenStrategyResponse | null;
  w1w2Data?:  ScreenStrategyResponse | null;
  loading:    boolean;
}

const ScreenStrategySection: React.FC<Props> = ({ data, w1w2Data, loading }) => {
  if (loading) {
    return (
      <section className="analysis-section">
        <div style={{ textAlign: 'center', padding: '60px 0' }}>
          <div className="loading-spinner" />
          <p style={{ marginTop: 12, color: '#555' }}>스크린 전략 데이터 분석 중...</p>
        </div>
      </section>
    );
  }
  if (!data) return null;

  const pre  = data.pre_covid;
  const post = data.post_covid;

  const corrChange    = data.correlation_change;
  const corrColor     = corrChange < -0.1 ? '#dc2626' : corrChange > 0.1 ? '#16a34a' : '#555';
  const corrChangeBg  = corrChange < -0.1 ? '#fff0f0' : corrChange > 0.1 ? '#f0faf3' : '#f9f9f9';

  const ScatterTooltip = ({ active, payload }: any) => {
    if (!active || !payload?.length) return null;
    const pt = payload[0]?.payload;
    if (!pt) return null;
    return (
      <div style={{
        background: '#fff', border: '1px solid #e0e0e0', borderRadius: 10,
        padding: '10px 14px', fontSize: 12, boxShadow: '0 4px 16px rgba(0,0,0,0.1)',
        maxWidth: 200,
      }}>
        {pt.movie_nm && <div style={{ fontWeight: 700, marginBottom: 4 }}>🎬 {pt.movie_nm}</div>}
        <div>스크린: <strong>{pt.scrn?.toLocaleString()}개</strong></div>
        <div>SE: <strong>{Number(pt.se).toFixed(1)}</strong></div>
      </div>
    );
  };

  const BarTooltip = ({ active, payload, label }: any) => {
    if (!active || !payload?.length) return null;
    return (
      <div style={{
        background: '#fff', border: '1px solid #e0e0e0', borderRadius: 10,
        padding: '10px 14px', fontSize: 12, boxShadow: '0 4px 16px rgba(0,0,0,0.1)',
      }}>
        <div style={{ fontWeight: 700, marginBottom: 6 }}>{label} 스크린</div>
        {payload.map((p: any) => (
          <div key={p.name} style={{ color: p.fill, marginBottom: 2 }}>
            {p.name}: <strong>{Number(p.value).toFixed(1)}</strong>
          </div>
        ))}
      </div>
    );
  };

  // by_range 데이터를 grouped bar 형태로 병합
  const rangeMap: Record<string, { range: string; pre: number; post: number }> = {};
  pre.by_range.forEach(r => {
    if (!rangeMap[r.range]) rangeMap[r.range] = { range: r.range, pre: 0, post: 0 };
    rangeMap[r.range].pre = r.avg_se;
  });
  post.by_range.forEach(r => {
    if (!rangeMap[r.range]) rangeMap[r.range] = { range: r.range, pre: 0, post: 0 };
    rangeMap[r.range].post = r.avg_se;
  });
  const barData = Object.values(rangeMap);

  return (
    <section className="analysis-section">
      <div className="section-header">
        <h2 className="section-title">스크린 전략 변화</h2>
        <p className="section-desc">
          코로나 이전(2015~2019) vs 코로나 이후(2022~현재)&nbsp;·&nbsp;스크린수 ↔ SE 상관관계 변화
        </p>
      </div>

      {/* KPI 4개 */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4,1fr)', gap: 14, marginBottom: 24 }}>
        {/* 코로나 이전 상관계수 */}
        <div style={{
          background: '#f0f5ff', border: '1px solid rgba(0,96,247,0.2)',
          borderRadius: 12, padding: '18px 20px',
        }}>
          <div style={{ fontSize: 11, fontWeight: 600, color: '#0060F7', marginBottom: 6 }}>
            📊 코로나 이전 상관계수
          </div>
          <div style={{ fontSize: 32, fontWeight: 800, color: '#0044cc', lineHeight: 1 }}>
            {pre.correlation.toFixed(2)}
          </div>
          <div style={{ fontSize: 11, color: '#555', marginTop: 4 }}>
            {pre.movie_count.toLocaleString()}편 분석
          </div>
        </div>

        {/* 코로나 이후 상관계수 */}
        <div style={{
          background: post.correlation < 0 ? '#fff5f0' : '#f0faf3',
          border: `1px solid ${post.correlation < 0 ? 'rgba(220,38,38,0.2)' : 'rgba(22,163,74,0.2)'}`,
          borderRadius: 12, padding: '18px 20px',
        }}>
          <div style={{ fontSize: 11, fontWeight: 600, color: post.correlation < 0 ? '#dc2626' : '#16a34a', marginBottom: 6 }}>
            📊 코로나 이후 상관계수
          </div>
          <div style={{ fontSize: 32, fontWeight: 800, color: post.correlation < 0 ? '#991b1b' : '#15803d', lineHeight: 1 }}>
            {post.correlation.toFixed(2)}
          </div>
          <div style={{ fontSize: 11, color: '#555', marginTop: 4 }}>
            {post.movie_count.toLocaleString()}편 분석
          </div>
        </div>

        {/* 상관계수 변화 */}
        <div style={{
          background: corrChangeBg,
          border: `1px solid ${corrChange < -0.1 ? 'rgba(220,38,38,0.2)' : 'rgba(0,0,0,0.1)'}`,
          borderRadius: 12, padding: '18px 20px',
        }}>
          <div style={{ fontSize: 11, fontWeight: 600, color: corrColor, marginBottom: 6 }}>
            📉 상관계수 변화
          </div>
          <div style={{ fontSize: 32, fontWeight: 800, color: corrColor, lineHeight: 1 }}>
            {corrChange >= 0 ? '+' : ''}{corrChange.toFixed(2)}
          </div>
          <div style={{ fontSize: 11, color: '#555', marginTop: 4 }}>
            {Math.abs(corrChange) < 0.05 ? '큰 변화 없음' : corrChange < 0 ? '약화 추세' : '강화 추세'}
          </div>
        </div>

        {/* 평균 스크린수 */}
        <div style={{
          background: '#f9f9f9', border: '1px solid rgba(0,0,0,0.1)',
          borderRadius: 12, padding: '18px 20px',
        }}>
          <div style={{ fontSize: 11, fontWeight: 600, color: '#333', marginBottom: 6 }}>
            🖥 평균 스크린수
          </div>
          <div style={{ fontSize: 26, fontWeight: 800, color: '#111', lineHeight: 1.1 }}>
            {Math.round(pre.avg_scrn)}&nbsp;
            <span style={{ fontSize: 18, color: '#777' }}>→</span>&nbsp;
            {Math.round(post.avg_scrn)}
          </div>
          <div style={{ fontSize: 11, color: '#555', marginTop: 4 }}>
            이전 → 이후 (개)
          </div>
        </div>
      </div>

      {/* 산점도 */}
      <div style={{
        background: '#fff', border: '1px solid rgba(0,0,0,0.09)',
        borderRadius: 14, padding: '24px', marginBottom: 20,
      }}>
        <div style={{ fontSize: 15, fontWeight: 700, color: '#111', marginBottom: 4 }}>
          스크린수 × SE 산점도 — 코로나 전후 비교
        </div>
        <div style={{ fontSize: 12, color: '#555', marginBottom: 20 }}>
          x축: 영화별 평균 스크린수 · y축: 전체 SE · 상관관계가 높을수록 스크린수가 많을수록 효율도 높아짐
        </div>

        <ResponsiveContainer width="100%" height={320}>
          <ScatterChart margin={{ top: 10, right: 20, left: 0, bottom: 20 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
            <XAxis
              type="number" dataKey="scrn" name="평균 스크린수"
              tick={{ fill: '#555', fontSize: 11 }}
              axisLine={false} tickLine={false}
              label={{ value: '평균 스크린수', position: 'insideBottom', offset: -10, fill: '#888', fontSize: 11 }}
            />
            <YAxis
              type="number" dataKey="se" name="SE"
              tick={{ fill: '#555', fontSize: 11 }}
              axisLine={false} tickLine={false}
            />
            <Tooltip content={<ScatterTooltip />} />
            <Legend
              formatter={(value) => (
                <span style={{ fontSize: 12, color: '#333' }}>{value}</span>
              )}
            />
            <Scatter isAnimationActive={false}
              name={`코로나 이전 (r=${pre.correlation.toFixed(2)})`}
              data={pre.scatter}
              fill="#0060F7"
              opacity={0.5}
              r={4}
            />
            <Scatter isAnimationActive={false}
              name={`코로나 이후 (r=${post.correlation.toFixed(2)})`}
              data={post.scatter}
              fill="#f5a623"
              opacity={0.5}
              r={4}
            />
          </ScatterChart>
        </ResponsiveContainer>
      </div>

      {/* W1+W2 SE 산점도 */}
      <div style={{
        background: '#fff', border: '1px solid rgba(0,0,0,0.09)',
        borderRadius: 14, padding: '24px', marginBottom: 20,
      }}>
        <div style={{ fontSize: 15, fontWeight: 700, color: '#111', marginBottom: 4 }}>
          스크린수 × SE 산점도 — 개봉 1+2주차 기준 (개봉 후 2주까지)
        </div>
        <div style={{ fontSize: 12, color: '#555', marginBottom: 20 }}>
          전체 상영 기간 SE 대비 비교 · 초기 2주 집중 효율이 스크린수와 어떤 관계인지 확인
        </div>

        {w1w2Data && w1w2Data.pre_covid && w1w2Data.post_covid ? (
          <ResponsiveContainer width="100%" height={320}>
            <ScatterChart margin={{ top: 10, right: 20, left: 0, bottom: 20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
              <XAxis
                type="number" dataKey="scrn" name="평균 스크린수"
                tick={{ fill: '#555', fontSize: 11 }}
                axisLine={false} tickLine={false}
                label={{ value: '평균 스크린수 (개봉 1+2주차)', position: 'insideBottom', offset: -10, fill: '#888', fontSize: 11 }}
              />
              <YAxis
                type="number" dataKey="se" name="개봉 1+2주차 SE"
                tick={{ fill: '#555', fontSize: 11 }}
                axisLine={false} tickLine={false}
              />
              <Tooltip content={<ScatterTooltip />} />
              <Legend
                formatter={(value) => (
                  <span style={{ fontSize: 12, color: '#333' }}>{value}</span>
                )}
              />
              <Scatter isAnimationActive={false}
                name={`코로나 이전 개봉 1+2주차 (r=${w1w2Data.pre_covid.correlation.toFixed(2)})`}
                data={w1w2Data.pre_covid.scatter}
                fill="#0060F7"
                opacity={0.5}
                r={4}
              />
              <Scatter isAnimationActive={false}
                name={`코로나 이후 개봉 1+2주차 (r=${w1w2Data.post_covid.correlation.toFixed(2)})`}
                data={w1w2Data.post_covid.scatter}
                fill="#f5a623"
                opacity={0.5}
                r={4}
              />
            </ScatterChart>
          </ResponsiveContainer>
        ) : (
          <div style={{
            height: 320, display: 'flex', flexDirection: 'column',
            alignItems: 'center', justifyContent: 'center', gap: 8,
          }}>
            <div style={{ fontSize: 22 }}>⚠️</div>
            <div style={{ color: '#888', fontSize: 13 }}>개봉 1+2주차 데이터를 불러오지 못했습니다</div>
            <div style={{ color: '#bbb', fontSize: 11 }}>백엔드 서버 재시작 후 새로고침 해주세요</div>
          </div>
        )}

        {/* 상관계수 변화 요약 */}
        {w1w2Data && w1w2Data.pre_covid && w1w2Data.post_covid && (
          <div style={{
            display: 'flex', gap: 12, marginTop: 16,
            padding: '14px 18px', background: '#f9f9f9',
            borderRadius: 10, fontSize: 12,
          }}>
            <div style={{ color: '#555' }}>
              코로나 이전 상관계수:&nbsp;
              <strong style={{ color: '#0060F7' }}>{w1w2Data.pre_covid.correlation.toFixed(2)}</strong>
            </div>
            <div style={{ color: '#aaa' }}>→</div>
            <div style={{ color: '#555' }}>
              코로나 이후 상관계수:&nbsp;
              <strong style={{ color: '#f5a623' }}>{w1w2Data.post_covid.correlation.toFixed(2)}</strong>
            </div>
            <div style={{ color: '#aaa' }}>|</div>
            <div style={{ color: '#555' }}>
              변화:&nbsp;
              <strong style={{ color: w1w2Data.correlation_change < -0.05 ? '#dc2626' : w1w2Data.correlation_change > 0.05 ? '#16a34a' : '#555' }}>
                {w1w2Data.correlation_change >= 0 ? '+' : ''}{w1w2Data.correlation_change.toFixed(2)}
              </strong>
            </div>
          </div>
        )}
      </div>

      {/* 스크린 구간별 평균 SE 비교 */}
      <div style={{
        background: '#fff', border: '1px solid rgba(0,0,0,0.09)',
        borderRadius: 14, padding: '24px',
      }}>
        <div style={{ fontSize: 15, fontWeight: 700, color: '#111', marginBottom: 4 }}>
          스크린 구간별 평균 SE 비교
        </div>
        <div style={{ fontSize: 12, color: '#555', marginBottom: 20 }}>
          스크린 수를 그룹 구간으로 나눠 평균 SE 비교 — 스크린이 많을수록 효율이 높아지나?
        </div>

        <div style={{ display: 'flex', gap: 16, marginBottom: 16 }}>
          {[
            { color: '#0060F7', label: pre.era_label },
            { color: '#f5a623', label: post.era_label },
          ].map(item => (
            <div key={item.label} style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, color: '#333' }}>
              <div style={{ width: 12, height: 12, borderRadius: 3, background: item.color }} />
              {item.label}
            </div>
          ))}
        </div>

        <ResponsiveContainer width="100%" height={240}>
          <BarChart data={barData} margin={{ top: 10, right: 20, left: 0, bottom: 0 }} barGap={4} barCategoryGap="30%">
            <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" vertical={false} />
            <XAxis
              dataKey="range"
              tick={{ fill: '#222', fontSize: 12, fontWeight: 600 }}
              axisLine={false} tickLine={false}
              tickFormatter={v => `${v}개`}
            />
            <YAxis
              tick={{ fill: '#555', fontSize: 11 }}
              axisLine={false} tickLine={false}
              tickFormatter={v => v.toFixed(1)}
            />
            <Tooltip content={<BarTooltip />} />
            <Bar isAnimationActive={false} dataKey="pre"  name={pre.era_label}  fill="#0060F7" radius={[5,5,0,0]} maxBarSize={50} />
            <Bar isAnimationActive={false} dataKey="post" name={post.era_label} fill="#f5a623" radius={[5,5,0,0]} maxBarSize={50} />
          </BarChart>
        </ResponsiveContainer>

      </div>
    </section>
  );
};

export default ScreenStrategySection;
