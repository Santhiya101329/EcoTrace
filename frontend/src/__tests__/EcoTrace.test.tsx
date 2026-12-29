import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import userEvent from '@testing-library/user-event';

// Mock Leaflet OSM map for jsdom unit tests (real Leaflet renders in browsers)
vi.mock('../components/maps/LocationPickerMap', () => ({
  LocationPickerMap: ({ latitude, longitude }: { latitude: number; longitude: number }) => (
    <div data-testid="mock-osm-map">
      Map Pin: {latitude}, {longitude}
    </div>
  ),
}));

import { AuthProvider } from '../hooks/useAuth';
import { HomePage } from '../pages/public/HomePage';
import { StatusBadge } from '../components/ui/StatusBadge';
import { BookPickupPage } from '../pages/customer/BookPickupPage';
import { AiChatbot } from '../components/chatbot/AiChatbot';
import { TrackPassportPage } from '../pages/public/TrackPassportPage';
import { RegisterPage } from '../pages/public/RegisterPage';
import { LoginPage } from '../pages/public/LoginPage';
import { AdminDashboard } from '../pages/admin/AdminDashboard';
import { Pagination } from '../components/ui/Pagination';

describe('EcoTrace Design System & Core UI', () => {
  it('renders the hero headline and 3 numbered workflow cards on HomePage', () => {
    render(
      <MemoryRouter>
        <AuthProvider>
          <HomePage />
        </AuthProvider>
      </MemoryRouter>
    );
    expect(screen.getByText(/Old devices out\./i)).toBeInTheDocument();
    expect(screen.getByText(/Full proof back\./i)).toBeInTheDocument();
    expect(screen.getByText('01')).toBeInTheDocument();
    expect(screen.getByText('02')).toBeInTheDocument();
    expect(screen.getByText('03')).toBeInTheDocument();
  });

  it('renders text labels alongside status colors in StatusBadge', () => {
    render(<StatusBadge status="processed" />);
    expect(screen.getByText(/Processed & Verified/i)).toBeInTheDocument();

    render(<StatusBadge status="needs_review" />);
    expect(screen.getByText(/Needs Review/i)).toBeInTheDocument();
  });

  it('does NOT ask customers for estimated weight on BookPickupPage', () => {
    render(
      <MemoryRouter>
        <AuthProvider>
          <BookPickupPage />
        </AuthProvider>
      </MemoryRouter>
    );
    expect(screen.getByLabelText(/E-waste category/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Item name/i)).toBeInTheDocument();
    expect(screen.getByTestId('mock-osm-map')).toBeInTheDocument();
    expect(screen.queryByLabelText(/estimated weight/i)).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/approximate weight/i)).not.toBeInTheDocument();
  });

  it('displays redacted sample QR passport clearly labeled as preview data', async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <AuthProvider>
          <TrackPassportPage />
        </AuthProvider>
      </MemoryRouter>
    );
    await user.click(screen.getByRole('button', { name: /View sample passport/i }));
    expect(screen.getByText(/Showing Sample Preview Passport/i)).toBeInTheDocument();
    expect(screen.getAllByText(/ETP-DEMO331C8D/i).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/CERT-DEMO8821/i)).toBeInTheDocument();
  });

  it('opens the EcoTrace AI Assistant chatbot and supports Tamil/English switch', async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <AuthProvider>
          <AiChatbot />
        </AuthProvider>
      </MemoryRouter>
    );
    await user.click(screen.getByRole('button', { name: /Open EcoTrace AI Assistant/i }));
    expect(screen.getAllByText(/EcoTrace AI Assistant/i).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/Hello! I'm EcoTrace AI Assistant/i)).toBeInTheDocument();

    const langSelect = screen.getByLabelText(/Lang:/i);
    await user.selectOptions(langSelect, 'ta');
    expect((langSelect as HTMLSelectElement).value).toBe('ta');
  });

  it('allows free-text manual city entry (no fixed dropdown) on RegisterPage and BookPickupPage', async () => {
    const user = userEvent.setup();
    const { unmount } = render(
      <MemoryRouter>
        <AuthProvider>
          <RegisterPage />
        </AuthProvider>
      </MemoryRouter>
    );
    const regCityInput = screen.getByLabelText(/^City/i) as HTMLInputElement;
    expect(regCityInput.tagName).toBe('INPUT');
    expect(regCityInput.placeholder).toMatch(/Enter your city/i);
    await user.type(regCityInput, 'Tiruchirappalli');
    expect(regCityInput.value).toBe('Tiruchirappalli');
    unmount();

    render(
      <MemoryRouter>
        <AuthProvider>
          <BookPickupPage />
        </AuthProvider>
      </MemoryRouter>
    );
    const bookCityInput = screen.getByLabelText(/^City/i) as HTMLInputElement;
    expect(bookCityInput.tagName).toBe('INPUT');
    await user.type(bookCityInput, 'Coimbatore');
    expect(bookCityInput.value).toBe('Coimbatore');
  });

  it('prevents public users from choosing Admin or Authorized Recycler on RegisterPage', () => {
    render(
      <MemoryRouter>
        <AuthProvider>
          <RegisterPage />
        </AuthProvider>
      </MemoryRouter>
    );
    const roleSelect = screen.getByLabelText(/Account type/i) as HTMLSelectElement;
    const optionValues = Array.from(roleSelect.options).map((o) => o.value);
    expect(optionValues).toEqual(['customer', 'collector']);
    expect(optionValues).not.toContain('admin');
    expect(optionValues).not.toContain('recycler');
  });

  it('renders Pagination bounds and invokes onPageChange cleanly', async () => {
    const user = userEvent.setup();
    const onPageChange = vi.fn();
    render(<Pagination page={1} totalPages={3} totalRecords={25} onPageChange={onPageChange} />);
    expect(screen.getByRole('button', { name: /Previous/i })).toBeDisabled();
    const nextBtn = screen.getByRole('button', { name: /Next/i });
    expect(nextBtn).toBeEnabled();
    await user.click(nextBtn);
    expect(onPageChange).toHaveBeenCalledWith(2);
  });

  it('surfaces OAuth callback error descriptions cleanly on LoginPage', () => {
    render(
      <MemoryRouter initialEntries={['/login?error=access_denied&error_description=Unsupported+provider']}>
        <AuthProvider>
          <LoginPage />
        </AuthProvider>
      </MemoryRouter>
    );
    expect(screen.getByRole('alert')).toHaveTextContent(/Unsupported provider/i);
  });

  it('renders AdminDashboard overview metric cards without crashing', () => {
    render(
      <MemoryRouter>
        <AuthProvider>
          <AdminDashboard />
        </AuthProvider>
      </MemoryRouter>
    );
    expect(screen.getByText(/Admin Dashboard/i)).toBeInTheDocument();
    expect(screen.getByText(/Total Customers/i)).toBeInTheDocument();
    expect(screen.getByText(/Total Collectors/i)).toBeInTheDocument();
    expect(screen.getByText(/Total Recyclers/i)).toBeInTheDocument();
  });
});
