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
import { AdminRequestsPage } from '../pages/admin/AdminOperationsPages';
import { ActiveTripPage } from '../pages/collector/ActiveTripPage';
import { MyItemsPage } from '../pages/customer/MyItemsPage';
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

  it('renders LoginPage without non-functional Google OAuth button while preserving email/password login and sanitized callback errors', () => {
    render(
      <MemoryRouter initialEntries={['/login?error=access_denied&error_description=Unsupported+provider']}>
        <AuthProvider>
          <LoginPage />
        </AuthProvider>
      </MemoryRouter>
    );
    expect(screen.getByRole('alert')).toHaveTextContent(/Unsupported provider/i);
    expect(screen.queryByRole('button', { name: /Continue with Google/i })).not.toBeInTheDocument();
    expect(screen.getByLabelText(/Email address/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Password/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /^Sign in$/i })).toBeInTheDocument();
  });

  it('sends clean conversation history in AiChatbot and provides Retry on upstream failure', async () => {
    const user = userEvent.setup();
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith('/ai/health')) {
        return new Response(JSON.stringify({ status: 'configured', key_present: true }), { status: 200 });
      }
      if (url.endsWith('/ai/chat')) {
        return new Response(
          JSON.stringify({
            reply: 'EcoTrace AI Assistant is temporarily unavailable right now.',
            provider: 'gemini',
            error_type: 'upstream_error',
            disclaimer: 'Upstream AI returned HTTP 500.',
          }),
          { status: 200 }
        );
      }
      return new Response(JSON.stringify({ detail: 'Not found' }), { status: 404 });
    });

    render(
      <MemoryRouter>
        <AuthProvider>
          <AiChatbot />
        </AuthProvider>
      </MemoryRouter>
    );
    await user.click(screen.getByRole('button', { name: /Open EcoTrace AI Assistant/i }));
    await user.type(screen.getByLabelText(/Message EcoTrace AI Assistant/i), 'How does EcoTrace work?');
    await user.click(screen.getByRole('button', { name: /Send message/i }));

    expect(await screen.findByRole('button', { name: /Retry/i })).toBeInTheDocument();

    const chatCalls = fetchSpy.mock.calls.filter(([u]) => String(u).endsWith('/ai/chat'));
    expect(chatCalls).toHaveLength(1);
    const bodySent = JSON.parse(String(chatCalls[0][1]?.body));
    expect(bodySent.message).toBe('How does EcoTrace work?');
    expect(bodySent.history).toEqual([]);

    fetchSpy.mockRestore();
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

  it('renders AdminRequestsPage filters and handles Approve / Reject reason modal with persistence reload', async () => {
    const user = userEvent.setup();
    localStorage.setItem('ecotrace_access_token', 'admin-jwt-tok');
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith('/me')) {
        return new Response(
          JSON.stringify({
            id: 'admin-1',
            email: 'admin@ecotrace.local',
            full_name: 'Admin User',
            role: 'admin',
            is_active: true,
            is_approved: true,
            preferred_language: 'en',
          }),
          { status: 200 }
        );
      }
      if (url.includes('/admin/collectors')) {
        return new Response(
          JSON.stringify([{ user_id: 'col-1', full_name: 'Ravi Collector', service_city: 'Chennai', is_approved: true, active_workload: 0, max_capacity: 8 }]),
          { status: 200 }
        );
      }
      if (url.includes('/admin/requests')) {
        return new Response(
          JSON.stringify({
            items: [
              {
                id: 'pk-1',
                request_code: 'ECO-TEST01',
                customer_id: 'c-1',
                customer_name: 'Meera',
                customer_email: 'meera@example.com',
                category: 'Laptop',
                item_name: 'Old ThinkPad',
                city: 'Chennai',
                status: 'pending',
              },
            ],
            page: 1,
            page_size: 15,
            total_records: 1,
            total_pages: 1,
          }),
          { status: 200 }
        );
      }
      if (url.endsWith('/admin/pickups/pk-1/reject') && init?.method === 'POST') {
        return new Response(JSON.stringify({ id: 'pk-1', status: 'rejected' }), { status: 200 });
      }
      return new Response(JSON.stringify({}), { status: 200 });
    });

    render(
      <MemoryRouter>
        <AuthProvider>
          <AdminRequestsPage />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText('ECO-TEST01')).toBeInTheDocument();
    expect(screen.getByLabelText(/From date/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/To date/i)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /^Reject$/i }));
    expect(await screen.findByText(/Reject Pickup Request: ECO-TEST01/i)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Confirm Rejection/i }));

    expect(await screen.findByText(/Request ECO-TEST01 rejected/i)).toBeInTheDocument();

    fetchSpy.mockRestore();
    localStorage.clear();
  });

  it('supports Voice Assistant speech-to-text -> /ai/voice-query -> spoken reply and mic permission error handling', async () => {
    const user = userEvent.setup();
    const speakMock = vi.fn();
    const cancelMock = vi.fn();
    (window as any).speechSynthesis = { speak: speakMock, cancel: cancelMock };
    (globalThis as any).SpeechSynthesisUtterance = class {
      text: string;
      lang = 'en-IN';
      rate = 1;
      onstart: (() => void) | null = null;
      onend: (() => void) | null = null;
      onerror: (() => void) | null = null;
      constructor(t: string) {
        this.text = t;
      }
    };

    let activeRecognition: any = null;
    class MockSpeechRecognition {
      lang = 'en-IN';
      continuous = false;
      interimResults = false;
      onresult: ((e: any) => void) | null = null;
      onerror: ((e: any) => void) | null = null;
      onend: (() => void) | null = null;
      constructor() {
        activeRecognition = this;
      }
      start() {}
      stop() {
        this.onend?.();
      }
    }
    (window as any).SpeechRecognition = MockSpeechRecognition;

    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith('/ai/health')) {
        return new Response(JSON.stringify({ status: 'configured', key_present: true }), { status: 200 });
      }
      if (url.endsWith('/ai/voice-query')) {
        return new Response(
          JSON.stringify({
            reply: 'You can book an e-waste pickup from Customer Book Pickup.',
            provider: 'gemini',
            model: 'gemini-live-active-flash',
            language: 'en',
            role_context: 'public',
            suggested_actions: [],
            live_data_used: false,
            error_type: null,
          }),
          { status: 200 }
        );
      }
      return new Response(JSON.stringify({}), { status: 200 });
    });

    render(
      <MemoryRouter>
        <AuthProvider>
          <AiChatbot />
        </AuthProvider>
      </MemoryRouter>
    );

    await user.click(screen.getByRole('button', { name: /Open EcoTrace AI Assistant/i }));
    await user.click(screen.getByRole('button', { name: /Start voice input/i }));
    expect(screen.getByText(/Listening \(English\)/i)).toBeInTheDocument();

    // Simulate two speech result events -> duplicate submission guard sends only once!
    activeRecognition.onresult?.({ results: [[{ transcript: 'How do I book an e-waste pickup?' }]] });
    activeRecognition.onresult?.({ results: [[{ transcript: 'How do I book an e-waste pickup?' }]] });
    activeRecognition.onend?.();

    expect(await screen.findByText(/You can book an e-waste pickup from Customer Book Pickup\./i)).toBeInTheDocument();
    expect(speakMock).toHaveBeenCalledTimes(1);
    const voiceCalls = fetchSpy.mock.calls.filter(([u]) => String(u).endsWith('/ai/voice-query'));
    expect(voiceCalls).toHaveLength(1);

    // Simulate microphone permission denial -> clear error banner shown
    await user.click(screen.getByRole('button', { name: /Start voice input/i }));
    activeRecognition.onerror?.({ error: 'not-allowed' });
    expect(await screen.findByText(/Microphone permission was denied/i)).toBeInTheDocument();

    fetchSpy.mockRestore();
    delete (window as any).SpeechRecognition;
  });

  it('captures collection-proof photo + auto-GPS, verifies no OTP or separate Verify Arrival buttons remain, and shows success banner', async () => {
    const user = userEvent.setup();
    localStorage.setItem('ecotrace_access_token', 'col-jwt');

    const getCurrentPositionMock = vi.fn((success: PositionCallback) => {
      success({
        coords: {
          latitude: 13.0419,
          longitude: 80.2519,
          accuracy: 323,
          altitude: null,
          altitudeAccuracy: null,
          heading: null,
          speed: null,
        },
        timestamp: Date.now(),
      } as GeolocationPosition);
    });
    Object.defineProperty(navigator, 'geolocation', {
      value: { getCurrentPosition: getCurrentPositionMock },
      configurable: true,
    });

    let completed = false;
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith('/me')) {
        return new Response(
          JSON.stringify({
            id: 'col-1',
            email: 'col@ecotrace.local',
            full_name: 'Ravi Collector',
            role: 'collector',
            is_active: true,
            is_approved: true,
            preferred_language: 'en',
          }),
          { status: 200 }
        );
      }
      if (url.endsWith('/collector/assignments')) {
        return new Response(
          JSON.stringify(
            completed
              ? []
              : [
                  {
                    id: 'asg-1',
                    pickup_request_id: 'pk-9',
                    collector_id: 'col-1',
                    status: 'on_the_way',
                    is_active: true,
                    offered_at: '2026-12-30T00:00:00Z',
                    handover: {
                      id: null,
                      gps_verified: false,
                      customer_confirmed: false,
                      collector_confirmed: false,
                    },
                    pickup: {
                      id: 'pk-9',
                      request_code: 'ECO-PROOF99',
                      category: 'Laptop',
                      item_name: 'ThinkPad X1',
                      quantity: 1,
                      address_line: '12 Anna Salai',
                      city: 'Chennai',
                      latitude: 13.0418,
                      longitude: 80.2518,
                      preferred_date: '2026-12-31',
                      preferred_time_slot: '10:00 - 12:00',
                      status: 'on_the_way',
                    },
                  },
                ]
          ),
          { status: 200 }
        );
      }
      if (url.endsWith('/assignments/asg-1/collect-proof') && init?.method === 'POST') {
        completed = true;
        return new Response(
          JSON.stringify({
            pickup_id: 'pk-9',
            assignment_id: 'asg-1',
            status: 'collected',
            message: 'E-waste collection completed successfully',
            gps_verified: true,
            distance_meters: 15.5,
          }),
          { status: 200 }
        );
      }
      return new Response(JSON.stringify({ items: [], page: 1, page_size: 6, total_records: 0, total_pages: 1 }), { status: 200 });
    });

    const { unmount } = render(
      <MemoryRouter>
        <AuthProvider>
          <ActiveTripPage />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(await screen.findByText(/ECO-PROOF99/i)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Send OTP|Verify OTP|Share GPS|verify arrival/i })).not.toBeInTheDocument();

    const file = new File(['pngbytes'], 'proof.png', { type: 'image/png' });
    const fileInput = screen.getByLabelText(/Capture collection-proof photo/i) as HTMLInputElement;
    await user.upload(fileInput, file);

    expect(getCurrentPositionMock).toHaveBeenCalledTimes(1);
    expect(await screen.findByText(/Accuracy ±323m/i)).toBeInTheDocument();
    expect(await screen.findByText(/Within 150m geofence/i)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Complete Collection with Photo & GPS/i }));
    expect(await screen.findByText(/E-waste collection completed successfully/i)).toBeInTheDocument();
    unmount();

    // Customer MyItemsPage has neither OTP controls nor OTP instructions
    render(
      <MemoryRouter>
        <AuthProvider>
          <MyItemsPage />
        </AuthProvider>
      </MemoryRouter>
    );
    expect(screen.queryByRole('button', { name: /Handover OTP|Send OTP/i })).not.toBeInTheDocument();
    expect(screen.queryByText(/6-digit code/i)).not.toBeInTheDocument();

    fetchSpy.mockRestore();
    localStorage.clear();
  });
});
