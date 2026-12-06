import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Dashboard } from './Dashboard'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const events = [
  {
    id: 'event-normal',
    node_id: 'sim-node-01',
    timestamp: '2026-12-06T13:49:13.241030Z',
    signal_type: 'normal',
    confidence: 9.2,
    coordinates: { lat: 18.1, lon: -161.4 },
    metadata: { gnss: { receiver_fix: 'consistent' }, simulation: { is_simulated: true } },
  },
  {
    id: 'event-spoofing',
    node_id: 'sim-node-02',
    timestamp: '2026-12-05T13:49:13.241030Z',
    signal_type: 'spoofing',
    confidence: 8.5,
    coordinates: { lat: 18.2, lon: -161.3 },
    metadata: { gnss: { anomaly: 'position_shift' } },
  },
  {
    id: 'event-jamming',
    node_id: 'sim-node-01',
    timestamp: '2026-11-06T13:49:13.241030Z',
    signal_type: 'jamming',
    confidence: 6.4,
    coordinates: { lat: 18.3, lon: -161.2 },
    metadata: { gnss: { anomaly: 'signal_degradation' } },
  },
]

function mockEvents(items = events) {
  const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({
    items,
    limit: 50,
    offset: 0,
  })))
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

describe('Dashboard', () => {
  it('shows all signal classes without exposing simulation labels', async () => {
    mockEvents()
    render(<Dashboard />)

    expect(await screen.findByText('Signal activity at a glance')).toBeInTheDocument()
    expect(screen.getByText('Normal signals')).toBeInTheDocument()
    expect(screen.getByText('Spoofing events')).toBeInTheDocument()
    expect(screen.getByText('Jamming events')).toBeInTheDocument()
    expect(screen.queryByText(/simulation/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/sim-node-/i)).not.toBeInTheDocument()
    expect(screen.getAllByText('Node 01').length).toBeGreaterThan(0)
    expect(screen.getByText(/Confidence is a classification score/i)).toBeInTheDocument()
  })

  it('navigates between overview, event explorer, node activity, and analytics', async () => {
    mockEvents()
    render(<Dashboard />)
    await screen.findByText('Signal activity at a glance')
    const navigation = within(screen.getByRole('navigation', { name: 'Main navigation' }))

    fireEvent.click(navigation.getByRole('button', { name: /Event explorer/ }))
    expect(screen.getByRole('heading', { level: 1, name: 'Signal event explorer' })).toBeInTheDocument()

    fireEvent.click(navigation.getByRole('button', { name: /Node activity/ }))
    expect(screen.getByRole('heading', { level: 1, name: 'Node activity' })).toBeInTheDocument()
    expect(screen.getByText(/does not claim that a device is currently online/i)).toBeInTheDocument()

    fireEvent.click(navigation.getByRole('button', { name: /Analytics/ }))
    expect(screen.getByRole('heading', { level: 1, name: 'Event analytics' })).toBeInTheDocument()
    expect(screen.getByText('Detector confidence bands')).toBeInTheDocument()
  })

  it('sends signal type and date filters to the observations API', async () => {
    const fetchMock = mockEvents()
    render(<Dashboard />)
    await screen.findByText('Signal activity at a glance')

    fireEvent.change(screen.getByLabelText('Signal type'), { target: { value: 'normal' } })
    fireEvent.change(screen.getByLabelText('From'), { target: { value: '2026-11-01T10:00' } })

    await waitFor(() => {
      const lastRequest = new URL(String(fetchMock.mock.calls.at(-1)?.[0]))
      expect(lastRequest.searchParams.get('signal_type')).toBe('normal')
      expect(lastRequest.searchParams.get('start_time')).toBeTruthy()
    })
  })

  it('shows a loading state while observations are being requested', () => {
    vi.stubGlobal('fetch', vi.fn(() => new Promise(() => {})))
    render(<Dashboard />)
    expect(screen.getByText('Loading signal events')).toBeInTheDocument()
  })

  it('shows an empty state when the API has no observations', async () => {
    mockEvents([])
    render(<Dashboard />)
    expect(await screen.findByText('No events in this view')).toBeInTheDocument()
  })

  it('shows API errors without fabricating events', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: { message: 'Service offline' } }), { status: 503 })))
    render(<Dashboard />)
    expect(await screen.findByText('Data unavailable')).toBeInTheDocument()
    expect(screen.getByText('Service offline')).toBeInTheDocument()
  })
})
