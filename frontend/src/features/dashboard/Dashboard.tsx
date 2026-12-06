import { useMemo, useState, type ReactNode } from 'react'
import type { Observation, ObservationFilters, SignalType } from '../../types/observation'
import { useObservations } from './useObservations'

type ViewKey = 'overview' | 'events' | 'nodes' | 'analytics'

const viewTitles: Record<ViewKey, { eyebrow: string; title: string; description: string }> = {
  overview: { eyebrow: 'COMMAND CENTER', title: 'Operations overview', description: 'A real-time view of recent GNSS signal events.' },
  events: { eyebrow: 'EVENT INTELLIGENCE', title: 'Signal event explorer', description: 'Filter and inspect recorded normal, spoofing, and jamming events.' },
  nodes: { eyebrow: 'SENSOR NETWORK', title: 'Node activity', description: 'Review reporting activity from observations in the selected results.' },
  analytics: { eyebrow: 'SIGNAL ANALYTICS', title: 'Event analytics', description: 'Explore signal mix, confidence distribution, and recent event timing.' },
}

const signalLabels: Record<SignalType, string> = {
  normal: 'Normal',
  spoofing: 'Spoofing',
  jamming: 'Jamming',
}

const formatTime = (timestamp: string) => new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(timestamp))
const formatDate = (timestamp: string) => new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric' }).format(new Date(timestamp))
const confidenceLabel = (value: number) => `${value.toFixed(1)} / 10`
const emptyObservations: Observation[] = []
const signalTypes: SignalType[] = ['normal', 'spoofing', 'jamming']

function confidenceDescription(value: number): string {
  if (value < 3) return 'Very low detector confidence'
  if (value < 5) return 'Low detector confidence'
  if (value < 7) return 'Moderate detector confidence'
  if (value < 9) return 'High detector confidence'
  return 'Very high detector confidence'
}

export function Dashboard() {
  const [view, setView] = useState<ViewKey>('overview')
  const [mountedAt] = useState(() => new Date())
  const [filters, setFilters] = useState<ObservationFilters>({ limit: 50, offset: 0 })
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const { data, error, loading, reload } = useObservations(filters)
  const observations = data?.items ?? emptyObservations
  const nodes = useMemo(() => [...new Set(observations.map(({ node_id }) => node_id))].sort(), [observations])
  const counts = useMemo(() => Object.fromEntries(
    signalTypes.map(type => [type, observations.filter(event => event.signal_type === type).length]),
  ) as Record<SignalType, number>, [observations])
  const selected = observations.find(({ id }) => id === selectedId) ?? observations[0] ?? null
  const setFilter = (key: keyof ObservationFilters, value: string) => setFilters(current => ({ ...current, [key]: value || undefined, offset: 0 }))

  const page = viewTitles[view]

  return <div className="app-frame">
    <aside className="sidebar">
      <a className="brand-lockup" href="#overview" onClick={event => { event.preventDefault(); setView('overview') }}>
        <span className="brand-mark">H</span>
        <span><strong>HAZEGUARD</strong><small>GNSS SIGNAL INTELLIGENCE</small></span>
      </a>
      <p className="nav-caption">WORKSPACE</p>
      <nav className="primary-nav" aria-label="Main navigation">
        <NavButton code="OV" label="Overview" active={view === 'overview'} onClick={() => setView('overview')} />
        <NavButton code="EV" label="Event explorer" active={view === 'events'} count={data?.items.length} onClick={() => setView('events')} />
        <NavButton code="ND" label="Node activity" active={view === 'nodes'} count={nodes.length} onClick={() => setView('nodes')} />
        <NavButton code="AN" label="Analytics" active={view === 'analytics'} onClick={() => setView('analytics')} />
      </nav>
      <div className="sidebar-bottom">
        <div className={`service-state ${error ? 'offline' : loading ? 'connecting' : 'online'}`}>
          <span className="state-light" />
          <span><strong>{error ? 'API unavailable' : loading ? 'Connecting' : 'API connected'}</strong><small>Observation service</small></span>
        </div>
        <p className="architecture-note">MQTT <i /> API <i /> PostgreSQL</p>
      </div>
    </aside>

    <main className="main-panel">
      <header className="page-header">
        <div>
          <p className="eyebrow">{page.eyebrow}</p>
          <h1>{page.title}</h1>
          <p className="page-description">{page.description}</p>
        </div>
        <div className="header-controls">
          <span className="header-date">{new Intl.DateTimeFormat(undefined, { weekday: 'short', month: 'short', day: 'numeric' }).format(mountedAt)}</span>
          <button className="refresh" onClick={() => void reload()} disabled={loading}>
            <span aria-hidden="true">↻</span> {loading ? 'Updating' : 'Refresh'}
          </button>
        </div>
      </header>

      <section className="filter-toolbar" aria-label="Global event filters">
        <span className="filter-heading">FILTERS</span>
        <label>Node<select value={filters.node_id ?? ''} onChange={event => setFilter('node_id', event.target.value)}><option value="">All nodes</option>{nodes.map(node => <option key={node} value={node}>{formatNodeLabel(node)}</option>)}</select></label>
        <label>Signal type<select value={filters.signal_type ?? ''} onChange={event => setFilter('signal_type', event.target.value)}><option value="">All types</option>{signalTypes.map(type => <option key={type} value={type}>{signalLabels[type]}</option>)}</select></label>
        <label>From<input type="datetime-local" value={filters.start_time ? toLocalDateTime(filters.start_time) : ''} onChange={event => setFilter('start_time', event.target.value ? new Date(event.target.value).toISOString() : '')} /></label>
        <label>To<input type="datetime-local" value={filters.end_time ? toLocalDateTime(filters.end_time) : ''} onChange={event => setFilter('end_time', event.target.value ? new Date(event.target.value).toISOString() : '')} /></label>
        {(filters.node_id || filters.signal_type || filters.start_time || filters.end_time) && <button className="clear-filters" onClick={() => setFilters({ limit: 50, offset: 0 })}>Clear</button>}
      </section>

      {loading && <StatusPanel title="Loading signal events" message="Connecting to the HazeGuard observation service…" />}
      {error && <StatusPanel title="Data unavailable" message={error} action={<button className="refresh" onClick={() => void reload()}>Try again</button>} />}
      {!loading && !error && observations.length === 0 && <StatusPanel title="No events in this view" message="No normal, spoofing, or jamming events match the current filters." />}
      {!loading && !error && observations.length > 0 && <>
        {view === 'overview' && <OverviewView observations={observations} counts={counts} nodes={nodes} onOpenEvents={() => setView('events')} onSelect={id => { setSelectedId(id); setView('events') }} />}
        {view === 'events' && <EventsView
          observations={observations}
          selected={selected}
          selectedId={selected?.id ?? null}
          limit={data?.limit ?? 50}
          offset={data?.offset ?? 0}
          hasNext={observations.length === (data?.limit ?? 50)}
          onSelect={setSelectedId}
          onPage={offset => setFilters(current => ({ ...current, offset }))}
        />}
        {view === 'nodes' && <NodesView observations={observations} nodes={nodes} onSelect={id => { setSelectedId(id); setView('events') }} />}
        {view === 'analytics' && <AnalyticsView observations={observations} counts={counts} />}
      </>}
      <footer className="page-footer"><span>HAZEGUARD <i /> GNSS MONITORING CONSOLE</span><span>Confidence is a classification score, not threat severity.</span></footer>
    </main>
  </div>
}

function toLocalDateTime(timestamp: string): string {
  const date = new Date(timestamp)
  const offset = date.getTimezoneOffset() * 60_000
  return new Date(date.getTime() - offset).toISOString().slice(0, 16)
}

function formatNodeLabel(nodeId: string): string {
  const demoNodeMatch = /^sim-node-(\d+)$/i.exec(nodeId)
  return demoNodeMatch ? `Node ${demoNodeMatch[1]}` : nodeId
}

function NavButton({ code, label, active, count, onClick }: { code: string; label: string; active: boolean; count?: number; onClick: () => void }) {
  return <button className={`nav-button ${active ? 'active' : ''}`} onClick={onClick} aria-current={active ? 'page' : undefined}>
    <span className="nav-code">{code}</span><span>{label}</span>{count !== undefined && <small>{count}</small>}
  </button>
}

function OverviewView({ observations, counts, nodes, onOpenEvents, onSelect }: {
  observations: Observation[]
  counts: Record<SignalType, number>
  nodes: string[]
  onOpenEvents: () => void
  onSelect: (id: string) => void
}) {
  const timeline = [...observations].reverse().slice(-28)
  const latest = observations.slice(0, 6)

  return <div className="view-content">
    <section className="welcome-strip">
      <div><p className="eyebrow">NETWORK SNAPSHOT</p><h2>Signal activity at a glance</h2><p>Normal readings and detected interference events from the current result page.</p></div>
      <div className="welcome-orbit" aria-hidden="true"><span /><i /><b /></div>
      <div className="snapshot-tag"><span className="state-light online-light" /> FEED ACTIVE</div>
    </section>
    <section className="metric-grid" aria-label="Signal event overview">
      <Metric label="Total events" value={String(observations.length)} note="Current result page" tone="blue" />
      <Metric label="Normal signals" value={String(counts.normal)} note={`${percent(counts.normal, observations.length)}% of current events`} tone="cyan" />
      <Metric label="Spoofing events" value={String(counts.spoofing)} note="Position anomaly" tone="amber" />
      <Metric label="Jamming events" value={String(counts.jamming)} note="Signal degradation" tone="violet" />
    </section>
    <section className="overview-grid">
      <ActivityChart observations={timeline} title="Signal activity" subtitle="Latest events · bar height reflects confidence" />
      <section className="panel distribution-panel">
        <PanelHeading eyebrow="CLASSIFICATION MIX" title="Event distribution" />
        <DistributionChart counts={counts} total={observations.length} />
      </section>
    </section>
    <section className="panel latest-panel">
      <div className="panel-heading"><PanelHeading eyebrow="LATEST RECORDS" title="Recent signal events" /><button className="text-button" onClick={onOpenEvents}>Open event explorer <span aria-hidden="true">→</span></button></div>
      <EventTable observations={latest} onSelect={onSelect} compact />
    </section>
    <section className="node-ribbon">
      <div><p className="eyebrow">OBSERVED SOURCES</p><h2>Node activity</h2></div>
      {nodes.map(node => <span key={node} className="node-chip"><i />{formatNodeLabel(node)}</span>)}
      <span className="node-ribbon-note">Seen in current results only</span>
    </section>
  </div>
}

function EventsView({ observations, selected, selectedId, limit, offset, hasNext, onSelect, onPage }: {
  observations: Observation[]
  selected: Observation | null
  selectedId: string | null
  limit: number
  offset: number
  hasNext: boolean
  onSelect: (id: string) => void
  onPage: (offset: number) => void
}) {
  return <div className="view-content">
    <section className="panel event-browser">
      <div className="panel-heading">
        <PanelHeading eyebrow="RECORDS" title="Signal event explorer" />
        <span className="result-count">{observations.length} results · showing {offset + 1}–{offset + observations.length}</span>
      </div>
      <div className="table-wrap">
        <EventTable observations={observations} onSelect={onSelect} selectedId={selectedId} />
      </div>
      <div className="pagination">
        <span>Page size {limit}</span>
        <div><button disabled={offset === 0} onClick={() => onPage(Math.max(0, offset - limit))}>← Previous</button><button disabled={!hasNext} onClick={() => onPage(offset + limit)}>Next →</button></div>
      </div>
    </section>
    <EventDetails observation={selected} />
  </div>
}

function NodesView({ observations, nodes, onSelect }: { observations: Observation[]; nodes: string[]; onSelect: (id: string) => void }) {
  const summaries = nodes.map(nodeId => {
    const events = observations.filter(event => event.node_id === nodeId)
    return { nodeId, events, latest: events[0] }
  })

  return <div className="view-content">
    <section className="network-note"><span>i</span><p>Activity reflects events in the selected result page. It does not claim that a device is currently online.</p></section>
    <section className="node-grid">
      {summaries.map(({ nodeId, events, latest }) => (
        <article className="panel node-card" key={nodeId}>
          <div className="node-card-head"><span className="node-avatar">{nodeId.slice(-2).toUpperCase()}</span><span className="node-state">RECORDED ACTIVITY</span></div>
          <h2>{formatNodeLabel(nodeId)}</h2>
          <div className="node-card-stats"><div><strong>{events.length}</strong><span>Events in view</span></div><div><strong>{new Set(events.map(event => event.signal_type)).size}</strong><span>Signal types</span></div></div>
          {latest && <p className="node-last-event">Latest recorded event <strong>{formatTime(latest.timestamp)}</strong></p>}
          <div className="node-signal-tags">{signalTypes.filter(type => events.some(event => event.signal_type === type)).map(type => <span key={type} className={`signal-chip ${type}`}>{signalLabels[type]}</span>)}</div>
          <button className="node-link" onClick={() => latest && onSelect(latest.id)}>Inspect latest event <span aria-hidden="true">→</span></button>
        </article>
      ))}
    </section>
  </div>
}

function AnalyticsView({ observations, counts }: { observations: Observation[]; counts: Record<SignalType, number> }) {
  const confidenceBands = [
    { label: '1–2', min: 1, max: 3 },
    { label: '3–4', min: 3, max: 5 },
    { label: '5–6', min: 5, max: 7 },
    { label: '7–8', min: 7, max: 9 },
    { label: '9–10', min: 9, max: 11 },
  ].map(band => ({ ...band, count: observations.filter(event => event.confidence >= band.min && event.confidence < band.max).length }))
  const maxConfidenceCount = Math.max(1, ...confidenceBands.map(band => band.count))
  const dailyCounts = [...observations.reduce((days, event) => {
    const date = new Date(event.timestamp).toISOString().slice(0, 10)
    days.set(date, (days.get(date) ?? 0) + 1)
    return days
  }, new Map<string, number>()).entries()].sort(([first], [second]) => first.localeCompare(second))
  const maxDailyCount = Math.max(1, ...dailyCounts.map(([, count]) => count))

  return <div className="view-content">
    <section className="metric-grid analytics-metrics" aria-label="Analytics overview">
      {signalTypes.map(type => <Metric key={type} label={`${signalLabels[type]} events`} value={String(counts[type])} note={`${percent(counts[type], observations.length)}% of selected results`} tone={type} />)}
      <Metric label="Average confidence" value={`${averageConfidence(observations).toFixed(1)} / 10`} note="Across current result page" tone="blue" />
    </section>
    <section className="analytics-grid">
      <section className="panel analytics-card">
        <PanelHeading eyebrow="SCORE DISTRIBUTION" title="Detector confidence bands" />
        <p className="chart-caption">Confidence score distribution across current results. This is not threat severity.</p>
        <div className="confidence-histogram">
          {confidenceBands.map(band => <div className="histogram-column" key={band.label}><span>{band.count}</span><i style={{ height: `${Math.max(4, band.count / maxConfidenceCount * 100)}%` }} /><small>{band.label}</small></div>)}
        </div>
      </section>
      <section className="panel analytics-card">
        <PanelHeading eyebrow="EVENT FREQUENCY" title="Events by date" />
        {dailyCounts.length > 0 ? <div className="daily-chart">
          {dailyCounts.map(([date, count]) => <div className="daily-column" key={date} title={`${date}: ${count} events`}><i style={{ height: `${Math.max(4, count / maxDailyCount * 100)}%` }} /><small>{formatDate(date)}</small></div>)}
        </div> : <p className="chart-caption">No dated events for this selection.</p>}
      </section>
    </section>
    <section className="panel distribution-panel analytics-distribution"><PanelHeading eyebrow="SIGNAL MIX" title="Classification breakdown" /><DistributionChart counts={counts} total={observations.length} /></section>
  </div>
}

function ActivityChart({ observations, title, subtitle }: { observations: Observation[]; title: string; subtitle: string }) {
  return <section className="panel activity-panel">
    <PanelHeading eyebrow="RECENT SIGNALS" title={title} />
    <p className="chart-caption">{subtitle}</p>
    <div className="activity-bars" role="img" aria-label="Confidence levels for recent signal events, oldest to newest">
      {observations.map(event => <span key={event.id} className={`activity-bar ${event.signal_type}`} style={{ height: `${Math.max(12, event.confidence * 8)}px` }} title={`${signalLabels[event.signal_type]} · ${confidenceLabel(event.confidence)}`} />)}
    </div>
    <div className="activity-legend">{signalTypes.map(type => <span key={type}><i className={`legend-dot ${type}`} />{signalLabels[type]}</span>)}</div>
  </section>
}

function DistributionChart({ counts, total }: { counts: Record<SignalType, number>; total: number }) {
  const segments = signalTypes.map(type => ({ type, count: counts[type], percent: percent(counts[type], total) }))
  const gradient = segments.map((segment, index) => {
    const start = segments.slice(0, index).reduce((sum, previous) => sum + previous.percent, 0)
    const end = start + segment.percent
    return `var(--${segment.type}-color) ${start}% ${end}%`
  }).join(', ')

  return <div className="distribution-content">
    <div className="donut-chart" style={{ background: total ? `conic-gradient(${gradient})` : 'conic-gradient(#263650 0% 100%)' }} role="img" aria-label={`${total} classified signal events`}>
      <div><strong>{total}</strong><span>events</span></div>
    </div>
    <div className="distribution-legend">{segments.map(({ type, count, percent: share }) => <div key={type}><span><i className={`legend-dot ${type}`} />{signalLabels[type]}</span><strong>{count}<small>{share}%</small></strong></div>)}</div>
  </div>
}

function EventTable({ observations, onSelect, selectedId, compact = false }: {
  observations: Observation[]
  onSelect: (id: string) => void
  selectedId?: string | null
  compact?: boolean
}) {
  return <table className={compact ? 'event-table compact' : 'event-table'}>
    <thead><tr><th>Signal event</th><th>Node</th><th>Confidence</th><th>Location</th></tr></thead>
    <tbody>{observations.map(event => (
      <tr key={event.id} className={selectedId === event.id ? 'selected' : ''} onClick={() => onSelect(event.id)}>
        <td><span className={`signal-chip ${event.signal_type}`}>{signalLabels[event.signal_type]}</span><small>{formatTime(event.timestamp)}</small></td>
        <td>{formatNodeLabel(event.node_id)}</td>
        <td><Confidence value={event.confidence} /></td>
        <td>{event.coordinates.lat.toFixed(4)}, {event.coordinates.lon.toFixed(4)}</td>
      </tr>
    ))}</tbody>
  </table>
}

function EventDetails({ observation }: { observation: Observation | null }) {
  if (!observation) return <section className="panel details-card"><PanelHeading eyebrow="EVENT DETAILS" title="Select an event" /><p className="chart-caption">Choose a signal event to inspect its recorded details.</p></section>
  const gnssContext = observation.metadata.gnss

  return <section className="panel details-card">
    <PanelHeading eyebrow="EVENT DETAILS" title={signalLabels[observation.signal_type]} />
    <div className={`detail-signal ${observation.signal_type}`}><span className="detail-signal-icon">{observation.signal_type === 'normal' ? 'OK' : observation.signal_type === 'spoofing' ? 'SP' : 'JM'}</span><span>{signalLabels[observation.signal_type]} signal</span></div>
    <Confidence value={observation.confidence} full />
    <p className="confidence-description">{confidenceDescription(observation.confidence)} <span>· not severity</span></p>
    <dl><dt>Node</dt><dd>{formatNodeLabel(observation.node_id)}</dd><dt>Observed</dt><dd>{formatTime(observation.timestamp)}</dd><dt>Coordinates</dt><dd>{observation.coordinates.lat}, {observation.coordinates.lon}</dd></dl>
    {gnssContext !== undefined && <details className="metadata-details"><summary>GNSS event context</summary><code>{JSON.stringify(gnssContext, null, 2)}</code></details>}
  </section>
}

function PanelHeading({ eyebrow, title }: { eyebrow: string; title: string }) {
  return <div><p className="eyebrow">{eyebrow}</p><h2>{title}</h2></div>
}

function Metric({ label, value, note, tone }: { label: string; value: string; note: string; tone: string }) {
  return <article className={`metric ${tone}`}><div className="metric-topline"><span>{label}</span><i aria-hidden="true" /></div><strong>{value}</strong><small>{note}</small></article>
}

function Confidence({ value, full = false }: { value: number; full?: boolean }) {
  return <div className={full ? 'confidence full' : 'confidence'}>
    <span>{confidenceLabel(value)}</span>
    <div aria-label={`Detector confidence ${confidenceLabel(value)}`} className="confidence-track"><i style={{ width: `${value * 10}%` }} /></div>
  </div>
}

function StatusPanel({ title, message, action }: { title: string; message: string; action?: ReactNode }) {
  return <section className="status-panel" role="status"><span className="status-mark">!</span><h2>{title}</h2><p>{message}</p>{action}</section>
}

function percent(value: number, total: number): number {
  return total === 0 ? 0 : Math.round(value / total * 100)
}

function averageConfidence(observations: Observation[]): number {
  return observations.length === 0
    ? 0
    : observations.reduce((total, event) => total + event.confidence, 0) / observations.length
}
