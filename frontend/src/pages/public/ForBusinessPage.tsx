import { Link } from 'react-router-dom';
import { Building2, Boxes, FileBadge2, ShieldCheck } from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';

export function ForBusinessPage() {
  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-14 space-y-10">
      <div className="max-w-2xl space-y-3">
        <span className="text-xs font-bold uppercase tracking-wider text-eco-primary">
          For Offices, Campuses & Facilities
        </span>
        <h1 className="text-4xl font-extrabold text-eco-dark">Bulk e-waste compliance with verifiable proof</h1>
        <p className="text-base text-eco-muted">
          Group nearby compatible pickups into optimized collection routes, verify every batch with
          GPS + OTP handover, and receive Admin-verified recycling certificates.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {[
          { icon: <Boxes className="w-6 h-6" />, title: 'Bulk Route Grouping', desc: 'Nearby requests within a configurable distance threshold (default 2 km) are clustered by category and time slot.' },
          { icon: <Building2 className="w-6 h-6" />, title: 'Authorized Recyclers Only', desc: 'Every recycler facility requires manual Admin approval and license validation before receiving batches.' },
          { icon: <FileBadge2 className="w-6 h-6" />, title: 'Audit-Ready Certificates', desc: 'Processing certificates progress from Pending Verification to Admin Verified with immutable audit logs.' },
        ].map((item) => (
          <Card key={item.title} className="space-y-3">
            <div className="w-11 h-11 rounded-[12px] bg-eco-lime/35 text-eco-dark flex items-center justify-center">
              {item.icon}
            </div>
            <h2 className="text-lg font-bold text-eco-dark">{item.title}</h2>
            <p className="text-sm text-eco-muted leading-relaxed">{item.desc}</p>
          </Card>
        ))}
      </div>

      <Card className="bg-eco-dark text-white border-eco-dark flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div className="flex items-start gap-3">
          <ShieldCheck className="w-6 h-6 text-eco-lime shrink-0 mt-1" />
          <div>
            <h3 className="font-bold text-lg">Strict Privacy Between Customers</h3>
            <p className="text-sm text-white/75">
              Bulk pickup route grouping never exposes one customer&apos;s address or contact info to another customer.
            </p>
          </div>
        </div>
        <Link to="/register">
          <Button variant="lime">Register organization</Button>
        </Link>
      </Card>
    </div>
  );
}
