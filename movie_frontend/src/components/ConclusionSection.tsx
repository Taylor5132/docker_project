import React from 'react';

const ConclusionSection: React.FC = () => {
  const evidences = [
    {
      icon: '📊',
      label: '장르는 변수가 아니다',
      lines: [
        '10년간 꾸준히 성장하거나 안정적으로 높은 성과를 보인 장르가 없다.',
        '성과는 장르가 아닌 개별 작품에 의존한다.',
      ],
      color: '#7c3aed',
      bg: '#f9f5ff',
      border: 'rgba(124,58,237,0.2)',
    },
    {
      icon: '📅',
      label: '구조가 첫 주말을 만든다',
      lines: [
        '전체 관객 80%가 1~2주차에 집중되고, 영화의 90%는 수·목요일에 개봉한다.',
        '1주차의 핵심은 구조적으로 첫 주말 48시간으로 압축된다.',
      ],
      color: '#0060F7',
      bg: '#f0f5ff',
      border: 'rgba(0,96,247,0.2)',
    },
    {
      icon: '🖥',
      label: '스크린도 보장이 아니다',
      lines: [
        '코로나 이후 스크린수와 상영 효율의 상관관계가 눈에 띄게 약화됐다.',
        '스크린을 많이 잡는다고 첫 주말이 보장되지 않는다.',
      ],
      color: '#dc2626',
      bg: '#fff0f0',
      border: 'rgba(220,38,38,0.2)',
    },
  ];

  return (
    <section className="analysis-section" style={{ marginBottom: 0 }}>
      {/* 메인 헤드라인 */}
      <div style={{
        background: 'linear-gradient(135deg, #0a0f1e 0%, #0d1f4e 60%, #0a2a6e 100%)',
        borderRadius: 18, padding: '52px 48px', marginBottom: 20, textAlign: 'center',
      }}>
        <div style={{
          fontSize: 13, fontWeight: 700, letterSpacing: 3,
          color: 'rgba(255,255,255,0.55)', marginBottom: 24,
        }}>
          최종 인사이트
        </div>
        <div style={{
          fontSize: 36, fontWeight: 900, color: '#fff',
          lineHeight: 1.25, letterSpacing: -0.5,
        }}>
          장르를 고르지 마라.
        </div>
        <div style={{
          fontSize: 36, fontWeight: 900, lineHeight: 1.25, letterSpacing: -0.5,
          background: 'linear-gradient(90deg, #60a5fa, #a78bfa)',
          WebkitBackgroundClip: 'text',
          WebkitTextFillColor: 'transparent',
        }}>
          첫 주말을 설계하라.
        </div>
      </div>

      {/* 근거 카드 3개 */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 14 }}>
        {evidences.map(ev => (
          <div key={ev.label} style={{
            background: ev.bg,
            border: `1px solid ${ev.border}`,
            borderRadius: 14, padding: '22px 24px',
          }}>
            <div style={{ fontSize: 22, marginBottom: 10 }}>{ev.icon}</div>
            <div style={{ fontSize: 14, fontWeight: 700, color: ev.color, marginBottom: 10 }}>
              {ev.label}
            </div>
            <div style={{ fontSize: 12, color: '#444', lineHeight: 1.8 }}>
              {ev.lines.map((line, i) => (
                <React.Fragment key={i}>
                  {line}
                  {i < ev.lines.length - 1 && <><br /><br /></>}
                </React.Fragment>
              ))}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
};

export default ConclusionSection;
