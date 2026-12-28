import { QRCodeSVG } from 'qrcode.react';
import { Card } from '../ui/Card';

export function QrCodeCard({
  qrId,
  itemName,
  subtitle,
}: {
  qrId: string;
  itemName: string;
  subtitle?: string;
}) {
  const passportUrl = `${window.location.origin}/track?qr=${encodeURIComponent(qrId)}`;

  return (
    <Card className="flex flex-col items-center text-center gap-3">
      <div className="p-3 bg-white border border-eco-border rounded-[12px]">
        <QRCodeSVG
          value={passportUrl}
          size={140}
          fgColor="#0B2E22"
          bgColor="#FFFFFF"
          level="M"
        />
      </div>
      <div>
        <p className="text-xs font-bold uppercase tracking-wider text-eco-primary">{qrId}</p>
        <p className="text-sm font-bold text-eco-dark mt-0.5">{itemName}</p>
        {subtitle && <p className="text-xs text-eco-muted mt-0.5">{subtitle}</p>}
      </div>
      <p className="text-[11px] text-eco-muted max-w-[220px]">
        Scanning identifies this passport only — unauthorized edits are blocked server-side.
      </p>
    </Card>
  );
}
