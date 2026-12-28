import { PhoneCall, ShieldAlert } from 'lucide-react';
import { Card } from '../../components/ui/Card';

const FAQS = [
  {
    q: 'Why does EcoTrace NOT ask for estimated weight when I book a pickup?',
    a: 'Most households and offices do not own a weighing scale for old laptops or appliances. Actual measured weight is recorded later by the collector or authorized recycler and clearly marked unverified or verified.',
  },
  {
    q: 'What if the image verification flags my photo as a mismatch?',
    a: 'EcoTrace never auto-rejects genuine customers based only on uncertain image classification. Your request is marked Needs Review so you can upload a clearer photo or wait for a quick admin check.',
  },
  {
    q: 'How does handover verification protect me?',
    a: 'A pickup can only be marked Collected when three checks pass together: collector GPS arrival within the geofence radius, a time-limited 6-digit OTP shared by the customer, and mutual confirmation.',
  },
  {
    q: 'Does EcoTrace offer device repair services?',
    a: 'No. EcoTrace strictly focuses on responsible e-waste collection, handover verification, and authorized recycling traceability.',
  },
  {
    q: 'Does the floating AI Assistant work without Gemini API configured?',
    a: 'Yes, core EcoTrace workflows never depend on AI. When GEMINI_API_KEY is missing or quota is exhausted, the assistant displays a clear message and every dashboard keeps working normally.',
  },
];

export function HelpPage() {
  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 py-14 space-y-8">
      <div className="space-y-2">
        <h1 className="text-3xl sm:text-4xl font-extrabold text-eco-dark">Help & Safety</h1>
        <p className="text-sm text-eco-muted">Answers to common questions about pickups, verification, passports, and safety.</p>
      </div>

      <div className="space-y-4">
        {FAQS.map((f) => (
          <Card key={f.q} className="space-y-2">
            <h2 className="text-base font-bold text-eco-dark">{f.q}</h2>
            <p className="text-sm text-eco-muted leading-relaxed">{f.a}</p>
          </Card>
        ))}
      </div>

      <Card className="bg-[#FDECEC] border-[#F2B8B5] space-y-3">
        <div className="flex items-center gap-2 text-eco-danger font-bold">
          <ShieldAlert className="w-5 h-5" />
          Important Emergency Notice
        </div>
        <p className="text-sm text-eco-dark leading-relaxed">
          Collector SOS alerts notify the EcoTrace admin dashboard in-app, but an SOS alert does NOT
          guarantee emergency service response. In any immediate danger in India, dial 112 directly.
        </p>
        <a
          href="tel:112"
          className="inline-flex items-center gap-2 px-5 h-11 rounded-full bg-eco-danger text-white text-sm font-bold hover:bg-[#961f18]"
        >
          <PhoneCall className="w-4 h-4" />
          Call 112 (India Emergency)
        </a>
      </Card>
    </div>
  );
}
