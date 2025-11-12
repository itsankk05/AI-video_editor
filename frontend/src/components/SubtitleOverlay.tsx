import type { SubtitleSegment } from '../types';

interface Props {
  currentTime: number;
  segments: SubtitleSegment[];
}

const SubtitleOverlay = ({ currentTime, segments }: Props) => {
  const active = segments.filter(
    (segment) => currentTime >= segment.start && currentTime <= segment.end
  );

  if (!active.length) {
    return null;
  }

  return (
    <div className="subtitle-overlay">
      {active.map((segment) => (
        <div
          key={segment.id}
          className={`subtitle-overlay__line subtitle-overlay__line--${segment.style.position}`}
          style={{
            color: segment.style.color,
            fontFamily: segment.style.font,
            fontSize: `${segment.style.size * 0.8}px`,
            textShadow: `0 0 4px ${segment.style.outline_color}, 0 0 12px ${segment.style.outline_color}`,
          }}
        >
          {segment.text}
        </div>
      ))}
    </div>
  );
};

export default SubtitleOverlay;
