import React from 'react';

interface CardProps {
  children: React.ReactNode;
  className?: string;
  padding?: 'default' | 'compact' | 'none';
}

export function Card({ children, className = '', padding = 'default' }: CardProps) {
  const pad = padding === 'none' ? '' : padding === 'compact' ? 'p-4' : 'p-6'; // 24px default padding
  return (
    <div
      className={`bg-white border border-eco-border rounded-[18px] shadow-card ${pad} ${className}`}
    >
      {children}
    </div>
  );
}
