import { Link } from 'react-router-dom';
import { EcoTraceLogo } from '../ui/EcoTraceLogo';

export function Footer() {
  return (
    <footer className="bg-eco-dark text-white border-t border-white/10">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-14">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-10">
          <div className="md:col-span-2 space-y-4">
            <EcoTraceLogo inverted />
            <p className="text-sm text-white/75 max-w-md leading-relaxed">
              Old devices out. Full proof back. EcoTrace tracks every electronic waste pickup from
              doorstep verification to authorized recycler processing certificates.
            </p>
            <p className="text-xs text-white/50">
              No repair services. Pure transparent e-waste collection and recycling traceability.
            </p>
          </div>
          <div className="space-y-3 text-sm">
            <h3 className="font-bold text-eco-lime">Platform</h3>
            <ul className="space-y-2 text-white/80">
              <li><a href="/#how-it-works" className="hover:text-white">How it works</a></li>
              <li><Link to="/track" className="hover:text-white">Track QR Passport</Link></li>
              <li><Link to="/for-business" className="hover:text-white">For business</Link></li>
              <li><Link to="/help" className="hover:text-white">Help & Safety</Link></li>
            </ul>
          </div>
          <div className="space-y-3 text-sm">
            <h3 className="font-bold text-eco-lime">Role Portals</h3>
            <ul className="space-y-2 text-white/80">
              <li><Link to="/login" className="hover:text-white">Customer Dashboard</Link></li>
              <li><Link to="/login" className="hover:text-white">Collector App</Link></li>
              <li><Link to="/login" className="hover:text-white">Authorized Recycler</Link></li>
              <li><Link to="/login" className="hover:text-white">Admin Operations</Link></li>
            </ul>
          </div>
        </div>
        <div className="mt-12 pt-6 border-t border-white/10 flex flex-col sm:flex-row justify-between gap-3 text-xs text-white/55">
          <p>© {new Date().getFullYear()} EcoTrace Portfolio Platform. Free-tier open-source stack.</p>
          <p>Emergency support in India: dial 112 directly. In-app SOS does not guarantee emergency response.</p>
        </div>
      </div>
    </footer>
  );
}
