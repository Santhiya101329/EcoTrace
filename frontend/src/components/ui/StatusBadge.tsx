import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  ShieldCheck,
  Truck,
  XCircle,
  PackageCheck,
} from 'lucide-react';
import { STATUS_LABELS } from '../../utils/constants';

interface StatusBadgeProps {
  status: string;
  className?: string;
}

export function StatusBadge({ status, className = '' }: StatusBadgeProps) {
  const s = (status || '').toLowerCase();
  const label = STATUS_LABELS[s] || status.replace(/_/g, ' ');

  let styles = 'bg-eco-bg text-eco-muted border-eco-border';
  let Icon = Clock;

  if (['processed', 'verified', 'completed', 'resolved'].includes(s)) {
    styles = 'bg-[#E5F7ED] text-eco-primary border-[#B7E4CC]';
    Icon = ShieldCheck;
  } else if (['approved', 'received', 'accepted', 'valid'].includes(s)) {
    styles = 'bg-[#EFFBD8] text-eco-dark border-[#CBE88B]';
    Icon = CheckCircle2;
  } else if (['assigned', 'offered', 'on_the_way', 'arrived', 'collected'].includes(s)) {
    styles = 'bg-[#E8F3F8] text-[#11516B] border-[#C1DDE9]';
    Icon = s === 'collected' ? PackageCheck : Truck;
  } else if (['needs_review', 'pending_verification', 'under_review', 'uploaded', 'assignment_failed'].includes(s)) {
    styles = 'bg-[#FFF7E6] text-eco-warning border-[#F0D599]';
    Icon = AlertTriangle;
  } else if (['rejected', 'cancelled', 'open', 'critical', 'sos'].includes(s)) {
    styles = 'bg-[#FDECEC] text-eco-danger border-[#F2B8B5]';
    Icon = XCircle;
  }

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold border whitespace-nowrap ${styles} ${className}`}
    >
      <Icon className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
      <span>{label}</span>
    </span>
  );
}
