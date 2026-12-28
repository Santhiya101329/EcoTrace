import { CheckCircle2, Circle, Clock } from 'lucide-react';
import { JOURNEY_STEPS, STATUS_LABELS } from '../../utils/constants';
import { formatDateTime } from '../../utils/geo';

interface JourneyTimelineProps {
  currentStatus: string;
}

export function JourneyTimeline({ currentStatus }: JourneyTimelineProps) {
  const currentIdx = JOURNEY_STEPS.findIndex((s) => s.key === currentStatus);
  const isSpecial = ['needs_review', 'assignment_failed', 'rejected', 'cancelled'].includes(currentStatus);

  return (
    <div className="space-y-3" aria-label="Pickup journey timeline">
      {isSpecial && (
        <div className="px-4 py-2.5 rounded-[12px] bg-[#FFF7E6] border border-[#F0D599] text-sm text-eco-warning font-semibold">
          Current Status: {STATUS_LABELS[currentStatus] || currentStatus}
        </div>
      )}
      <ol className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3">
        {JOURNEY_STEPS.map((step, idx) => {
          const completed = currentIdx >= 0 && idx < currentIdx;
          const active = idx === currentIdx;
          return (
            <li
              key={step.key}
              className={`rounded-[12px] border p-3 text-center transition-colors ${
                completed
                  ? 'bg-[#E5F7ED] border-[#B7E4CC] text-eco-primary'
                  : active
                  ? 'bg-eco-dark border-eco-dark text-white'
                  : 'bg-eco-bg border-eco-border text-eco-muted'
              }`}
            >
              <div className="flex justify-center mb-1.5">
                {completed ? (
                  <CheckCircle2 className="w-5 h-5" aria-hidden="true" />
                ) : active ? (
                  <Clock className="w-5 h-5 text-eco-lime" aria-hidden="true" />
                ) : (
                  <Circle className="w-5 h-5 opacity-50" aria-hidden="true" />
                )}
              </div>
              <p className="text-xs font-semibold leading-tight">{step.label}</p>
            </li>
          );
        })}
      </ol>
    </div>
  );
}

interface HistoryTimelineProps {
  events: { status: string; timestamp: string; note?: string | null }[];
}

export function Timeline({ events }: HistoryTimelineProps) {
  if (!events.length) return null;
  return (
    <ol className="relative border-l-2 border-eco-border ml-3 space-y-5 pl-6">
      {events.map((ev, i) => (
        <li key={`${ev.status}-${i}`} className="relative">
          <span className="absolute -left-[33px] top-1 w-4 h-4 rounded-full bg-eco-primary border-2 border-white ring-2 ring-eco-lime/60" />
          <div className="space-y-0.5">
            <div className="flex flex-wrap items-center gap-2">
              <p className="text-sm font-bold text-eco-dark">
                {STATUS_LABELS[ev.status] || ev.status}
              </p>
              <span className="text-xs text-eco-muted">{formatDateTime(ev.timestamp)}</span>
            </div>
            {ev.note && <p className="text-xs text-eco-muted">{ev.note}</p>}
          </div>
        </li>
      ))}
    </ol>
  );
}
