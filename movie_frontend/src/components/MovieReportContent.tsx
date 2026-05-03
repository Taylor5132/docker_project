import React from 'react';
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
  Legend, ResponsiveContainer,
} from 'recharts';
import '../styles/MovieReportContent.css';
import type { BoxofficeResponse, ComparablesResponse, ProjectionRange } from '../api/movieApi';

import icon1 from '../assets/icon1.png';
import icon2 from '../assets/icon2.png';
import icon3 from '../assets/icon3.png';
import icon4 from '../assets/icon4.png';
import searchIcon from '../assets/search.png'; 

interface MovieReportContentProps {
  boxoffice:   BoxofficeResponse | null;
  comparables: ComparablesResponse | null;
  isCompareMode?: boolean; 
  searchQuery?: string;
  onSearchQueryChange?: (val: string) => void;
  onSearch?: () => void;
  searchResults?: any[];
  onSelectCompare?: (id: number) => void;
  compareTitle?: string;
  onCloseCompare?: () => void;
}

const toMan = (n: number | null | undefined): string => {
  if (n == null) return '-';
  const man = n / 10000;
  return man >= 100 ? `${Math.round(man).toLocaleString()}만` : `${man.toFixed(1)}만`;
};
const toRate = (r: number | null | undefined): string => (r == null ? '-' : `${(r * 100).toFixed(1)}%`);
const toMultiplier = (m: number | null | undefined): string => (m == null ? '-' : `${m.toFixed(2)}x`);

const COMP_COLORS = ['#0060F7', '#FD3E29', '#40AC41', '#F5A623', '#00B4D8', '#E83E8C', '#8B5CF6', '#10B981'];

const ProjectionCard: React.FC<{
  label: string; range: ProjectionRange | null | undefined; format: (v: number) => string;
}> = ({ label, range, format }) => {
  if (!range) return null;
  return (
    <div className="strategy-card projection-card">
      <div className="p-card-top"><span>{label}</span></div>
      <div className="projection-value-group">
        <div className="projection-item"><div className="p-label">최저</div><div className="p-val floor">{format(range.floor)}</div></div>
        <div className="projection-item"><div className="p-label">중간</div><div className="p-val median">{format(range.median)}</div></div>
        <div className="projection-item"><div className="p-label">최고</div><div className="p-val ceiling">{format(range.ceiling)}</div></div>
      </div>
    </div>
  );
};

const MovieReportContent: React.FC<MovieReportContentProps> = ({
  boxoffice,
  comparables,
  isCompareMode = false,
  searchQuery,
  onSearchQueryChange,
  onSearch,
  searchResults,
  onSelectCompare,
  compareTitle
}) => {
  const hasOwnCurve = (boxoffice?.curve?.length ?? 0) > 0;
  const hasComps = (comparables?.comparables?.length ?? 0) > 0;
  const hasProjection = !!comparables?.projection;
  const metrics = boxoffice?.metrics;

  const perfChartData = (boxoffice?.curve ?? []).map(w => ({
    week: `${w.week_number}주`, 관객수: w.audi_cnt, 상영횟수: w.show_cnt,
  }));

  const maxWeeks = Math.max(
    boxoffice?.curve.length ?? 0,
    ...(comparables?.comparables.map(c => c.weekly_curve.length) ?? [])
  );

  const compChartData = Array.from({ length: maxWeeks }, (_, i) => {
    const week = i + 1;
    const point: Record<string, number | string> = { week: `${week}주` };
    if (hasOwnCurve) {
      const w = boxoffice!.curve.find(r => r.week_number === week);
      if (w?.audi_cnt != null) point['__본작품'] = w.audi_cnt;
    }
    comparables?.comparables.forEach((comp, idx) => {
      const w = comp.weekly_curve.find(r => r.week_number === week);
      if (w?.audi_cnt != null) point[`comp_${idx}`] = w.audi_cnt;
    });
    return point;
  });

  const audiAxisFormatter = (value: number) => toMan(value);

  const customLegendPayload: any[] = [];
  if (hasOwnCurve) customLegendPayload.push({ id: '__본작품', value: '본작품', type: 'line', color: '#6C1DDD' });
  if (hasComps) {
    comparables?.comparables.forEach((comp, idx) => {
      customLegendPayload.push({ id: `comp_${idx}`, value: comp.title, type: 'line', color: COMP_COLORS[idx % COMP_COLORS.length] });
    });
  }

  return (
    <section className={`strategy-container ${isCompareMode ? 'compare-active' : ''}`}>

      {hasOwnCurve && (
        <>
          <div className="strategy-header-row">
            <div className="strategy-header">
              <h2>박스오피스 성과</h2>
              <p>주차별 관객수 및 상영 횟수 추이</p>
            </div>

            {/* 🌟 원본 영화: 검색창 띄우기 */}
            {onSearch && (
              <div className="inline-search-box">
                <input 
                  type="text" 
                  placeholder="비교할 영화 검색" 
                  value={searchQuery || ''}
                  onChange={(e) => onSearchQueryChange?.(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && onSearch()}
                />
                <button onClick={onSearch}>
                  <img src={searchIcon} alt="검색" />
                </button>

                {searchResults && searchResults.length > 0 && (
                  <ul className="inline-search-dropdown">
                    {searchResults.map((m) => (
                      <li key={m.movie_id} onClick={() => onSelectCompare?.(m.movie_id)}>
                        {m.title}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}

            {/* 🌟 비교 대상 영화: 연파랑 뱃지로 영화 제목만 띄우기! */}
            {!onSearch && compareTitle && (
              <div className="compare-movie-badge">
                {compareTitle}
              </div>
            )}
          </div>

          <div className="strategy-cards-grid">
            <div className="strategy-card kpi-card">
              <div className="kpi-icon-wrapper" style={{ backgroundColor: '#F6F0FE' }}><img src={icon1} alt="icon1" /></div>
              <div className="kpi-content"><div className="card-top"><span>개봉 첫 주 관객</span></div><div className="card-value">{toMan(metrics?.opening_week_audience)}</div><div className="card-desc">명</div></div>
            </div>
            <div className="strategy-card kpi-card">
              <div className="kpi-icon-wrapper" style={{ backgroundColor: '#EAF4FE' }}><img src={icon2} alt="icon2" /></div>
              <div className="kpi-content"><div className="card-top"><span>누적 관객</span></div><div className="card-value">{toMan(metrics?.total_audience)}</div><div className="card-desc">명</div></div>
            </div>
            <div className="strategy-card kpi-card">
              <div className="kpi-icon-wrapper" style={{ backgroundColor: '#EDF9F0' }}><img src={icon3} alt="icon3" /></div>
              <div className="kpi-content"><div className="card-top"><span>멀티플라이어</span></div><div className="card-value">{toMultiplier(metrics?.multiplier)}</div><div className="card-desc">총관객 ÷ 개봉주</div></div>
            </div>
            <div className="strategy-card kpi-card">
              <div className="kpi-icon-wrapper" style={{ backgroundColor: '#FEF4EA' }}><img src={icon4} alt="icon4" /></div>
              <div className="kpi-content"><div className="card-top"><span>2주차 드롭률</span></div><div className="card-value">{toRate(metrics?.week2_drop_rate)}</div><div className="card-desc">
                {metrics?.week2_drop_rate != null ? metrics.week2_drop_rate <= 0.4 ? '강한 입소문 ✅' : '전형적 하락 📉' : '데이터 없음'}
              </div></div>
            </div>
          </div>

          <div className="mixed-chart-box">
            <h3 className="chart-title">주차별 관객수 / 상영 횟수</h3>
            <ResponsiveContainer width="100%" height={240}>
              <LineChart data={perfChartData} margin={{ top: 10, right: 20, left: 10, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#eee" vertical={false} />
                <XAxis dataKey="week" stroke="#888" tick={{ fill: '#aaa', fontSize: 12 }} axisLine={false} tickLine={false} />
                <YAxis yAxisId="left" stroke="#888" tick={{ fill: '#aaa', fontSize: 11 }} tickFormatter={audiAxisFormatter} axisLine={false} tickLine={false} />
                <YAxis yAxisId="right" orientation="right" stroke="#888" tick={{ fill: '#aaa', fontSize: 11 }} axisLine={false} tickLine={false} />
                <Tooltip wrapperStyle={{ zIndex: 1000 }} contentStyle={{ backgroundColor: '#ffffff', border: '1px solid #ddd', borderRadius: 6 }} labelStyle={{ color: '#333' }}
                  formatter={(value, name) => name === '관객수' ? [toMan(value as number), String(name)] : [`${(value as number)?.toLocaleString()}회`, String(name)]} />
                <Legend />
                <Line isAnimationActive={false} yAxisId="left" type="monotone" dataKey="관객수" stroke="#6C1DDD" strokeWidth={2.5} dot={{ r: 4, fill: '#fff', stroke: '#6C1DDD', strokeWidth: 2 }} activeDot={{ r: 6 }} />
                <Line isAnimationActive={false} yAxisId="right" type="monotone" dataKey="상영횟수" stroke="#0060F7" strokeWidth={1.5} strokeDasharray="4 3" dot={{ r: 3, fill: '#0060F7' }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </>
      )}

      {hasComps && (
        <>
          <div className="strategy-header section-margin"><h2>유사 작품 비교</h2><p>비교 기준: <span className="highlight-text">{comparables?.match_basis ?? '-'}</span> · {comparables?.comparables.length}편</p></div>
          <div className="mixed-chart-box">
            <h3 className="chart-title">주차별 관객수 (본작품 vs 유사 작품)</h3>
            <ResponsiveContainer width="100%" height={280}>
              <LineChart data={compChartData} margin={{ top: 10, right: 20, left: 10, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#eee" vertical={false} />
                <XAxis dataKey="week" stroke="#888" tick={{ fill: '#888', fontSize: 12 }} axisLine={false} tickLine={false} />
                <YAxis stroke="#888" tick={{ fill: '#888', fontSize: 11 }} tickFormatter={audiAxisFormatter} axisLine={false} tickLine={false} />
                <Tooltip wrapperStyle={{ zIndex: 1000 }} contentStyle={{ backgroundColor: '#ffffff', border: '1px solid #ddd', borderRadius: 6 }} labelStyle={{ color: '#333' }}
                  formatter={(value, name) => [toMan(value as number), String(name)]} />
                <Legend content={() => (
                  <ul style={{ display: 'flex', flexWrap: 'wrap', gap: '8px 16px', listStyle: 'none', padding: 0, margin: '8px 0 0' }}>
                    {customLegendPayload.map((item: any) => (
                      <li key={item.id} style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
                        <span style={{ width: 14, height: 3, background: item.color, display: 'inline-block', borderRadius: 2 }} />
                        <span style={{ fontSize: 12, color: '#555' }}>{item.value}</span>
                      </li>
                    ))}
                  </ul>
                )} />
                {hasOwnCurve && <Line isAnimationActive={false} type="monotone" dataKey="__본작품" name="본작품" stroke="#6C1DDD" strokeWidth={3} dot={{ r: 4, fill: '#fff', stroke: '#6C1DDD', strokeWidth: 2 }} activeDot={{ r: 6 }} connectNulls />}
                {comparables?.comparables.map((comp, idx) => (
                  <Line isAnimationActive={false} key={comp.kobis_movie_cd} type="monotone" dataKey={`comp_${idx}`} name={comp.title} stroke={COMP_COLORS[idx % COMP_COLORS.length]} strokeWidth={1.5} dot={false} connectNulls />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </>
      )}

      {hasProjection && (
        <>
          <div className="strategy-header section-margin"><h2>예상 성과 범위</h2><p>유사 작품 성과 기준 최저 / 중간 / 최고</p></div>
          <div className="projection-container">
            <ProjectionCard label="개봉 첫 주 관객" range={comparables!.projection!.opening_week_audience} format={v => toMan(v)} />
            <ProjectionCard label="누적 관객" range={comparables!.projection!.total_audience} format={v => toMan(v)} />
            <ProjectionCard label="멀티플라이어" range={comparables!.projection!.multiplier} format={v => `${v.toFixed(2)}x`} />
            <ProjectionCard label="2주차 드롭률" range={comparables!.projection!.week2_drop_rate} format={v => `${(v * 100).toFixed(1)}%`} />
          </div>
        </>
      )}

      {hasComps && (
        <>
          <div className="strategy-header section-margin"><h2>비교 작품 목록</h2><p>{comparables?.collection_name && <><span className="series-highlight">★ {comparables.collection_name}</span> 시리즈 포함 · </>}매치 점수 순 정렬</p></div>
          <div className="table-wrapper">
            <table className="comparison-table">
              <thead><tr><th>작품명</th><th className="text-right">개봉연도</th><th className="text-right">누적 관객</th><th className="text-right">개봉 첫 주</th><th className="text-right">멀티플라이어</th><th className="text-right">드롭률</th></tr></thead>
              <tbody>
                {comparables!.comparables.map((comp, idx) => (
                  <tr key={comp.kobis_movie_cd} className={comp.is_collection ? 'row-collection' : ''}>
                    <td>
                      {comp.is_collection && <span style={{ color: '#f59e0b', marginRight: '4px' }}>★</span>}
                      <span style={{ display: 'inline-block', width: '8px', height: '8px', borderRadius: '50%', backgroundColor: COMP_COLORS[idx % COMP_COLORS.length], marginRight: '8px' }} />
                      {comp.title}
                    </td>
                    <td className="text-right">{comp.release_date?.slice(0, 4) ?? '-'}</td><td className="text-right">{toMan(comp.metrics.total_audience)}</td><td className="text-right">{toMan(comp.metrics.opening_week_audience)}</td><td className="text-right">{toMultiplier(comp.metrics.multiplier)}</td><td className="text-right">{toRate(comp.metrics.week2_drop_rate)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {!hasOwnCurve && !hasComps && <div className="empty-state">분석 데이터가 없습니다.</div>}
    </section>
  );
};

export default MovieReportContent;
