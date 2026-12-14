import { Mic, Archive, Sparkles } from 'lucide-react';
import InkReveal from './ui/ink-reveal';

interface LandingPageProps {
  computedMaskColor: [number, number, number];
  onSelect: (view: 'login' | 'register') => void;
}

const FEATURES = [
  { icon: Mic, title: 'Talk it out', text: 'A voice interviewer asks about your career, family, health and life lessons.' },
  { icon: Archive, title: 'Keep every answer', text: 'Each question and answer is saved privately to your own account.' },
  { icon: Sparkles, title: 'Pass it on', text: 'Build the record that a personal AI can one day learn your voice from.' }
];

export default function LandingPage({ computedMaskColor, onSelect }: LandingPageProps) {
  return (
    <div className="auth-container">
      <InkReveal maskColor={computedMaskColor} />
      <div className="auth-card landing-card">
        <div className="auth-header">
          <img src="/logo.svg" style={{ height: '56px', width: 'auto' }} alt="Logo" />
          <h1>AIU</h1>
          <p>Preserve your Legacy &amp; Knowledge</p>
        </div>

        <ul className="landing-features">
          {FEATURES.map(({ icon: Icon, title, text }) => (
            <li key={title}>
              <Icon size={20} />
              <div>
                <strong>{title}</strong>
                <span>{text}</span>
              </div>
            </li>
          ))}
        </ul>

        <button className="auth-btn" onClick={() => onSelect('login')}>Log In</button>
        <button className="auth-btn landing-secondary-btn" onClick={() => onSelect('register')}>
          Request Access
        </button>
        <div className="auth-footer">New accounts are reviewed before they can sign in.</div>
      </div>
    </div>
  );
}
