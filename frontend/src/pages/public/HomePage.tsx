import { Link } from 'react-router-dom';
import {
  ArrowRight,
  CheckCircle2,
  Cpu,
  FileBadge2,
  Leaf,
  MapPin,
  QrCode,
  ShieldCheck,
  Truck,
} from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { HeroIllustration } from '../../components/ui/HeroIllustration';

export function HomePage() {
  return (
    <div className="bg-eco-bg">
      {/* Dark Green Hero Section */}
      <section className="bg-eco-dark text-white overflow-hidden">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 lg:py-24 grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">
          <div className="lg:col-span-7 space-y-6">
            <span className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-white/10 border border-white/15 text-xs font-semibold text-eco-lime">
              <ShieldCheck className="w-4 h-4" />
              Verified E-Waste Chain of Custody
            </span>

            <h1 className="text-4xl sm:text-5xl lg:text-6xl font-extrabold leading-[1.08] tracking-tight">
              Old devices out.
              <span className="block text-eco-lime mt-1">Full proof back.</span>
            </h1>

            <p className="text-base sm:text-lg text-white/80 max-w-xl leading-relaxed">
              Book responsible e-waste pickups in minutes. Every item is automatically validated,
              verified with in-app collection proof and automatic GPS geofencing, tracked by QR passport, and confirmed with an
              authorized recycler certificate.
            </p>

            <div className="flex flex-wrap items-center gap-4 pt-2">
              <Link to="/customer/book">
                <Button variant="lime" size="lg">
                  Book a pickup
                  <ArrowRight className="w-4 h-4" />
                </Button>
              </Link>
              <Link to="/track">
                <Button
                  variant="ghost"
                  size="lg"
                  className="text-white border border-white/25 hover:bg-white/10"
                >
                  <QrCode className="w-4 h-4" />
                  Track my item
                </Button>
              </Link>
            </div>

            <div className="pt-4 flex flex-wrap gap-6 text-xs font-semibold text-white/70">
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-eco-lime" />
                No weight guessing required
              </span>
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-eco-lime" />
                Photo proof + auto-GPS geofencing
              </span>
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-eco-lime" />
                Admin-verified recycler proofs
              </span>
            </div>
          </div>

          <div className="lg:col-span-5 flex justify-center">
            <HeroIllustration />
          </div>
        </div>
      </section>

      {/* Three Numbered Cards (01 / 02 / 03) */}
      <section id="how-it-works" className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 -mt-10 relative z-10 pb-16">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {[
            {
              num: '01',
              title: 'Book a pickup',
              desc: 'Select your device category, upload a quick photo, and pin your pickup address on OpenStreetMap. No estimated weight needed.',
              icon: <Cpu className="w-5 h-5 text-eco-primary" />,
            },
            {
              num: '02',
              title: 'Verified handover',
              desc: 'Our rule-based engine auto-assigns a nearby collector. Handover completes only with in-app collection-proof photo and automatic GPS verification.',
              icon: <MapPin className="w-5 h-5 text-eco-primary" />,
            },
            {
              num: '03',
              title: 'Track to recycler',
              desc: 'Follow your unique QR Digital Passport until the authorized facility acknowledges receipt and Admin verifies the recycling certificate.',
              icon: <FileBadge2 className="w-5 h-5 text-eco-primary" />,
            },
          ].map((step) => (
            <Card key={step.num} className="space-y-4 hover:shadow-soft transition-shadow">
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center justify-center px-3 py-1 rounded-full bg-eco-lime/40 text-eco-dark text-sm font-extrabold">
                  {step.num}
                </span>
                <div className="w-10 h-10 rounded-[12px] bg-eco-bg flex items-center justify-center">
                  {step.icon}
                </div>
              </div>
              <h2 className="text-xl font-bold text-eco-dark">{step.title}</h2>
              <p className="text-sm text-eco-muted leading-relaxed">{step.desc}</p>
            </Card>
          ))}
        </div>
      </section>

      {/* Why Responsible E-Waste Disposal Matters */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-10 items-center">
          <div className="space-y-4">
            <span className="text-xs font-bold uppercase tracking-wider text-eco-primary">
              Why EcoTrace Matters
            </span>
            <h2 className="text-3xl sm:text-4xl font-extrabold text-eco-dark tracking-tight">
              End-to-end accountability instead of informal dumping
            </h2>
            <p className="text-sm sm:text-base text-eco-muted leading-relaxed">
              Discarded laptops, phones, and batteries contain recoverable metals alongside hazardous
              components. EcoTrace closes the gap between doorstep collection and authorized
              recovery facilities—eliminating ghost pickups, duplicate claims, and unverified handovers.
            </p>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {[
              { icon: <ShieldCheck className="w-5 h-5" />, title: 'Fraud Prevention', text: 'Automated duplicate checks, perceptual photo hashing, and mismatch flags routed safely for review.' },
              { icon: <Truck className="w-5 h-5" />, title: 'Smart Dispatch', text: 'Rule-based Haversine ranking balances distance, collector capacity, workload, and city coverage.' },
              { icon: <QrCode className="w-5 h-5" />, title: 'Privacy-Safe Passports', text: 'Public QR views never expose customer address, phone numbers, email, or exact coordinates.' },
              { icon: <Leaf className="w-5 h-5" />, title: 'Honest Impact Metrics', text: 'Measured weight is labeled verified vs. unverified. Estimates always cite documented conversion factors.' },
            ].map((feat) => (
              <Card key={feat.title} padding="compact" className="space-y-2">
                <div className="w-9 h-9 rounded-[10px] bg-eco-bg text-eco-primary flex items-center justify-center">
                  {feat.icon}
                </div>
                <h3 className="text-sm font-bold text-eco-dark">{feat.title}</h3>
                <p className="text-xs text-eco-muted leading-relaxed">{feat.text}</p>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* CTA Banner */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-14">
        <div className="rounded-[24px] bg-eco-dark text-white p-8 sm:p-12 flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
          <div className="space-y-2 max-w-xl">
            <h2 className="text-2xl sm:text-3xl font-extrabold">
              Ready to clear out old electronics with <span className="text-eco-lime">full proof?</span>
            </h2>
            <p className="text-sm text-white/75">
              Sign in to book a pickup, explore a role dashboard, or scan any EcoTrace QR passport.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Link to="/login">
              <Button variant="lime">Get started</Button>
            </Link>
            <Link to="/for-business">
              <Button variant="ghost" className="text-white border border-white/25 hover:bg-white/10">
                For business
              </Button>
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
