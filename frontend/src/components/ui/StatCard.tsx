import React from 'react';
import { Card } from './Card';

interface StatCardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  icon?: React.ReactNode;
  accent?: 'default' | 'green' | 'warning' | 'danger';
}

export function StatCard({ title, value, subtitle, icon, accent = 'default' }: StatCardProps) {
  const iconBg =
    accent === 'green'
      ? 'bg-eco-lime/30 text-eco-dark'
      : accent === 'warning'
      ? 'bg-[#FFF7E6] text-eco-warning'
      : accent === 'danger'
      ? 'bg-[#FDECEC] text-eco-danger'
      : 'bg-eco-bg text-eco-primary';

  return (
    <Card className="flex items-start justify-between gap-4">
      <div className="space-y-1 min-w-0">
        <p className="text-sm font-medium text-eco-muted truncate">{title}</p>
        <p className="text-3xl font-extrabold text-eco-dark tracking-tight">{value}</p>
        {subtitle && <p className="text-xs text-eco-muted">{subtitle}</p>}
      </div>
      {icon && (
        <div className={`w-11 h-11 rounded-[12px] flex items-center justify-center shrink-0 ${iconBg}`}>
          {icon}
        </div>
      )}
    </Card>
  );
}
