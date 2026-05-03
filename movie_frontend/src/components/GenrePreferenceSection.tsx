import React from 'react';
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, ReferenceLine,
} from 'recharts';
import type { GenrePreferenceResponse } from '../types/analysis';

const GENRE_COLORS: Record<string, string> = {
  '액션':       '#e63946',
  '드라마':     '#1d6ae5',
  '스릴러':     '#7b2ff7',
  'SF':         '#0ab4b0',
  '코미디':     '#f5a623',
  '멜로/로맨스': '#e8317a',
  '범죄':       '#e07b00',
  '애니메이션':  '#20b050',
  '어드벤처':   '#d4621a',
  '판타지':     '#3b82c4',
};

const GENRES = [
  { name: '액션',       icon: '💥' },
  { name: '드라마',     icon: '🎭' },
  { name: '스릴러',     icon: '🔪' },
  { name: 'SF',         icon: '🚀' },
  { name: '코미디',     icon: '😂' },
  { name: '멜로/로맨스', icon: '💕' },
  { name: '범죄',       icon: '🕵️' },
  { name: '애니메이션', icon: '🎨' },
  { name: '어드벤처',   icon: '🗺️' },
  { name: '판타지',     icon: '🧙' },
];

interface Props {
  data:           GenrePreferenceResponse | null;
  genre:          string | null;
  loading:        boolean;
  onGenreSelect:  (g: string) => void;
}

const toMan = (n: number) => {
  const man = n / 10000;
  return man >= 10000 ? `${(man / 10000).toFixed(0)}억` : `${Math.round(man).toLocaleString()}만`;
};

const GenrePreferenceSection: React.FC<Props> = ({ data, genre, loading, onGenreSelect }) => {
  const genreColor = genre ? (GENRE_COLORS[genre] ?? '#0060F7') : '#0060F7';

  const chartData = data
    ? data.years.map((y, i) => {
        const topMovie = data.top_movies.find(m => m.year === y);
        return {
          year:       y,
          share:      data.share_data[i] ?? 0,
          regression: data.regression_line[i] ?? 0,
          movieNm:    topMovie?.movie_nm ?? '',
          movieAudi:  topMovie?.total_audi ?? 0,
        };
      })
    : [];

  const medianData = (data && data.median_index)
    ? data.years.map((y, i) => ({
        year:       y,
        index:      data.median_index![i] ?? null,
        regression: data.median_regression_line?.[i] ?? null,
      }))
    : [];

  const MedianTooltip = ({ active, payload, label }: any) => {
    if (!active || !payload?.length) return null;
    const idxEntry = payload.find((p: any) => p.dataKey === 'index');
    const val = idxEntry ? Number(idxEntry.value) : null;
    return (
      <div style={{
        background: '#fff', border: '1px solid #e0e0e0', borderRadius: 10,
        padding: '12px 16px', fontSize: 13, boxShadow: '0 4px 16px rgba(0,0,0,0.1)',
      }}>
        <div style={{ fontWeight: 700, marginBottom: 6, color: '#111' }}>{label}년</div>
        {val !== null && (
          <>
            <div style={{ color: genreColor, marginBottom: 4 }}>
              중위값 지수: <strong>{val.toFixed(2)}x</strong>
            </div>
            <div style={{ fontSize: 12, color: '#777', marginTop: 6, lineHeight: 1.5 }}>
              {val > 1.0
                ? `전체 영화 중위값보다 ${((val - 1) * 100).toFixed(0)}% 많은 관객`
                : `전체 영화 중위값보다 ${((1 - val) * 100).toFixed(0)}% 적은 관객`}
            </div>
          </>
        )}
      </div>
    );
  };

  const CustomTooltip = ({ active, payload, label }: any) => {
    if (!active || !payload?.length) return null;
    const d = chartData.find(c => c.year === label);
    return (
      <div style={{
        background: '#fff', border: '1px solid #e0e0e0', borderRadius: 10,
        padding: '12px 16px', fontSize: 13, boxShadow: '0 4px 16px rgba(0,0,0,0.1)',
      }}>
        <div style={{ fontWeight: 700, marginBottom: 6, color: '#111' }}>{label}년</div>
        {payload.filter((p: any) => p.name !== '추세선').map((p: any) => (
          <div key={p.name} style={{ color: genreColor, marginBottom: 2 }}>
            시장 점유율: <strong>{Number(p.value).toFixed(1)}%</strong>
          </div>
        ))}
        {d?.movieNm && (
          <div style={{ marginTop: 8, borderTop: '1px solid #f0f0f0', paddingTop: 8 }}>
            <div style={{ fontSize: 12, color: '#555' }}>🎬 대표 흥행작</div>
            <div style={{ fontWeight: 700, color: '#111', marginTop: 2 }}>{d.movieNm}</div>
            <div style={{ fontSize: 12, color: '#777' }}>{toMan(d.movieAudi)} 관객</div>
          </div>
        )}
      </div>
    );
  };

  return (
    <section className="analysis-section">
      <div className="section-header">
        <h2 className="section-title">장르 선호도 10년 추이</h2>
        <p className="section-desc">
          특정 장르 연간 총관객 ÷ 전체 연간 총관객 × 100&nbsp;&nbsp;·&nbsp;&nbsp;2015 – 2025
        </p>
      </div>

      {/* 장르 선택 버튼 */}
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginBottom: 28, justifyContent: 'center' }}>
        {GENRES.map(g => (
          <button
            key={g.name}
            onClick={() => onGenreSelect(g.name)}
            style={{
              padding: '7px 16px',
              borderRadius: 20,
              border: genre === g.name
                ? `2px solid ${GENRE_COLORS[g.name]}`
                : '1.5px solid rgba(0,0,0,0.12)',
              background: genre === g.name ? `${GENRE_COLORS[g.name]}18` : '#fff',
              color:  genre === g.name ? GENRE_COLORS[g.name] : '#333',
              fontWeight: genre === g.name ? 700 : 500,
              fontSize: 13,
              cursor: 'pointer',
              transition: 'all 0.15s',
            }}
          >
            {g.icon} {g.name}
          </button>
        ))}
      </div>

      {loading && (
        <div style={{ textAlign: 'center', padding: '60px 0' }}>
          <div className="loading-spinner" />
          <p style={{ marginTop: 12, color: '#555' }}>{genre} 장르 데이터 분석 중...</p>
        </div>
      )}

      {!loading && (!data || !genre) && (
        <div style={{ textAlign: 'center', padding: '60px 0', color: '#555' }}>
          <div style={{ fontSize: 48, marginBottom: 12 }}>📊</div>
          <div style={{ fontSize: 16, fontWeight: 600, color: '#222' }}>분석할 장르를 선택하세요</div>
          <div style={{ fontSize: 13, marginTop: 4 }}>10년간 시장 점유율 추이와 대박 영화 효과를 분석합니다</div>
        </div>
      )}

      {!loading && data && genre && (
        <>
          {/* KPI 3개 */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3,1fr)', gap: 14, marginBottom: 24 }}>
            {/* 장기 추세 */}
            <div style={{
              background: '#f0f5ff', border: '1px solid rgba(0,96,247,0.2)',
              borderRadius: 12, padding: '20px 22px',
            }}>
              <div style={{ fontSize: 12, fontWeight: 600, color: '#0060F7', marginBottom: 8 }}>📈 장기 추세</div>
              <div style={{ fontSize: 24, fontWeight: 800, color: '#001a5e', lineHeight: 1.1 }}>{data.trend_label}</div>
              <div style={{ fontSize: 12, color: '#555', marginTop: 8, lineHeight: 1.6 }}>
                기울기 <strong style={{ color: '#001a5e' }}>{data.trend_coef >= 0 ? '+' : ''}{data.trend_coef.toFixed(3)} pp/년</strong>
                <br />
                매년 점유율이 약 {Math.abs(data.trend_coef).toFixed(2)}%p씩&nbsp;
                {data.trend_coef >= 0 ? '상승하는' : '하락하는'} 추세
              </div>
            </div>
            {/* 데이터 패턴 */}
            <div style={{
              background: '#f9f9f9', border: '1px solid rgba(0,0,0,0.1)',
              borderRadius: 12, padding: '20px 22px',
            }}>
              <div style={{ fontSize: 12, fontWeight: 600, color: '#333', marginBottom: 8 }}>📉 데이터 패턴</div>
              <div style={{ fontSize: 20, fontWeight: 800, color: '#111', lineHeight: 1.2 }}>{data.data_pattern}</div>
              <div style={{ fontSize: 12, color: '#555', marginTop: 8, lineHeight: 1.6 }}>
                R² = <strong style={{ color: '#111' }}>{data.r_squared.toFixed(2)}</strong>
                <br />
                R²는 추세선이 데이터를 설명하는 정도 (0 = 완전 불규칙, 1 = 완벽한 추세)
              </div>
            </div>
            {/* 대작 의존도 */}
            <div style={{
              background: data.r_squared < 0.3 ? '#fff5f0' : '#f0faf3',
              border: `1px solid ${data.r_squared < 0.3 ? 'rgba(220,50,50,0.2)' : 'rgba(22,163,74,0.2)'}`,
              borderRadius: 12, padding: '20px 22px',
            }}>
              <div style={{ fontSize: 12, fontWeight: 600, color: '#333', marginBottom: 8 }}>🎬 대작 의존도</div>
              <div style={{
                fontSize: 24, fontWeight: 800, lineHeight: 1.1,
                color: data.r_squared < 0.3 ? '#b91c1c' : '#15803d',
              }}>
                {data.r_squared < 0.3 ? '높음' : data.r_squared < 0.6 ? '보통' : '낮음'}
              </div>
              <div style={{ fontSize: 12, color: '#333', marginTop: 6 }}>
                {data.r_squared < 0.3 ? '개별 대작이 연도별 점유율을 좌우' : '장르 자체의 성장 추세 존재'}
              </div>
            </div>
          </div>

          {/* 라인 차트 */}
          <div style={{
            background: '#fff', border: '1px solid rgba(0,0,0,0.09)',
            borderRadius: 14, padding: '24px',
          }}>
            <div style={{ fontSize: 15, fontWeight: 700, color: '#111', marginBottom: 4 }}>
              연도별 시장 점유율 (%) — {genre}
            </div>
            <div style={{ fontSize: 12, color: '#555', marginBottom: 20 }}>
              점에 마우스를 올리면 해당 연도 대표 흥행작을 확인할 수 있습니다
            </div>
            <ResponsiveContainer width="100%" height={320}>
              <LineChart data={chartData} margin={{ top: 10, right: 30, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" vertical={false} />
                <XAxis
                  dataKey="year"
                  tick={{ fill: '#222', fontSize: 12, fontWeight: 600 }}
                  axisLine={false} tickLine={false}
                />
                <YAxis
                  tick={{ fill: '#222', fontSize: 11 }}
                  axisLine={false} tickLine={false}
                  tickFormatter={v => `${v}%`}
                  domain={['auto', 'auto']}
                />
                <Tooltip content={<CustomTooltip />} />
                <Line isAnimationActive={false}
                  type="monotone"
                  dataKey="share"
                  name="시장 점유율"
                  stroke={genreColor}
                  strokeWidth={2.5}
                  dot={{ r: 6, fill: '#fff', stroke: genreColor, strokeWidth: 2.5 }}
                  activeDot={{ r: 9, fill: genreColor }}
                />
                <Line isAnimationActive={false}
                  type="monotone"
                  dataKey="regression"
                  name="추세선"
                  stroke={genreColor}
                  strokeWidth={1.5}
                  strokeDasharray="7 4"
                  dot={false}
                  activeDot={false}
                />
              </LineChart>
            </ResponsiveContainer>

          </div>

          {/* 중위값 상대 효율 지수 차트 */}
          {medianData.length > 0 && data.median_index && (
            <div style={{
              background: '#fff', border: '1px solid rgba(0,0,0,0.09)',
              borderRadius: 14, padding: '24px', marginTop: 20,
            }}>
              <div style={{ fontSize: 15, fontWeight: 700, color: '#111', marginBottom: 4 }}>
                중위값 기반 상대 경쟁력 지수 — {genre}
              </div>
              <div style={{ fontSize: 12, color: '#555', marginBottom: 6 }}>
                장르 영화 중위 관객 ÷ 전체 영화 중위 관객&nbsp;·&nbsp;1.0 = 시장 평균, 높을수록 해당 장르 전형 영화가 평균보다 잘 팜
              </div>

              {/* 중위값 KPI */}
              <div style={{ display: 'flex', gap: 12, marginBottom: 20 }}>
                {data.median_trend_coef !== undefined && (
                  <div style={{
                    flex: 1, background: '#f9f5ff', border: '1px solid rgba(124,58,237,0.18)',
                    borderRadius: 10, padding: '14px 18px',
                  }}>
                    <div style={{ fontSize: 11, fontWeight: 600, color: '#7c3aed', marginBottom: 4 }}>📐 기울기</div>
                    <div style={{ fontSize: 22, fontWeight: 800, color: '#5b21b6' }}>
                      {data.median_trend_coef >= 0 ? '+' : ''}{data.median_trend_coef.toFixed(3)}
                      <span style={{ fontSize: 12, fontWeight: 400, color: '#777', marginLeft: 4 }}>x/년</span>
                    </div>
                    <div style={{ fontSize: 11, color: '#555', marginTop: 4 }}>
                      매년 시장 대비 경쟁력이 {data.median_trend_coef >= 0 ? '상승' : '하락'} 중
                    </div>
                  </div>
                )}
                {data.median_r_squared !== undefined && (
                  <div style={{
                    flex: 1, background: '#f9f9f9', border: '1px solid rgba(0,0,0,0.1)',
                    borderRadius: 10, padding: '14px 18px',
                  }}>
                    <div style={{ fontSize: 11, fontWeight: 600, color: '#333', marginBottom: 4 }}>📊 추세 신뢰도 (R²)</div>
                    <div style={{ fontSize: 22, fontWeight: 800, color: '#111' }}>
                      {data.median_r_squared.toFixed(2)}
                    </div>
                    <div style={{ fontSize: 11, color: '#555', marginTop: 4 }}>
                      {data.median_r_squared < 0.3
                        ? '경쟁력 변화가 불규칙 (연도별 편차 큼)'
                        : data.median_r_squared < 0.6
                        ? '보통 수준의 추세 일관성'
                        : '일관된 경쟁력 추세'}
                    </div>
                  </div>
                )}
              </div>

              <ResponsiveContainer width="100%" height={300}>
                <LineChart data={medianData} margin={{ top: 10, right: 30, left: 0, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" vertical={false} />
                  <XAxis
                    dataKey="year"
                    tick={{ fill: '#222', fontSize: 12, fontWeight: 600 }}
                    axisLine={false} tickLine={false}
                  />
                  <YAxis
                    tick={{ fill: '#222', fontSize: 11 }}
                    axisLine={false} tickLine={false}
                    tickFormatter={v => `${v.toFixed(1)}x`}
                    domain={['auto', 'auto']}
                  />
                  <Tooltip content={<MedianTooltip />} />
                  <ReferenceLine
                    y={1.0}
                    stroke="#94a3b8"
                    strokeWidth={1.5}
                    strokeDasharray="4 3"
                    label={{ value: '시장 평균 (1.0x)', position: 'insideTopRight', fill: '#94a3b8', fontSize: 11 }}
                  />
                  <Line isAnimationActive={false}
                    type="monotone"
                    dataKey="index"
                    name="중위값 지수"
                    stroke={genreColor}
                    strokeWidth={2.5}
                    dot={{ r: 6, fill: '#fff', stroke: genreColor, strokeWidth: 2.5 }}
                    activeDot={{ r: 9, fill: genreColor }}
                    connectNulls={false}
                  />
                  <Line isAnimationActive={false}
                    type="monotone"
                    dataKey="regression"
                    name="추세선"
                    stroke={genreColor}
                    strokeWidth={1.5}
                    strokeDasharray="7 4"
                    dot={false}
                    activeDot={false}
                    connectNulls={false}
                  />
                </LineChart>
              </ResponsiveContainer>

              <div style={{
                marginTop: 16, padding: '14px 18px',
                background: '#f9f5ff', border: '1px solid rgba(124,58,237,0.2)',
                borderRadius: 10, fontSize: 13, color: '#222', lineHeight: 1.7,
              }}>
                💡 <strong>읽는 법:</strong>&nbsp;
                이 차트는 시장 점유율(대형 히트작 영향 포함)과 달리,&nbsp;
                <strong>장르 &apos;전형&apos; 영화 한 편이 평균적인 영화 대비 얼마나 경쟁력 있는지</strong>를 보여줍니다.
                {(() => {
                  const validIdx = data.median_index!.filter((v): v is number => v !== null);
                  const avg = validIdx.length ? validIdx.reduce((a, b) => a + b, 0) / validIdx.length : 1;
                  const trendDir = (data.median_trend_coef ?? 0) >= 0 ? '상승' : '하락';
                  return ` ${genre} 장르는 평균 ${avg.toFixed(2)}x로 ${avg > 1.0 ? '시장 평균을 상회하며' : '시장 평균을 하회하며'}, 추세는 ${trendDir} 방향입니다.`;
                })()}
              </div>
            </div>
          )}
        </>
      )}
    </section>
  );
};

export default GenrePreferenceSection;
