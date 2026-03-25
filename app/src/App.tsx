import { useEffect, useMemo, useState } from 'react';
import { DecisionCard } from './components/DecisionCard';
import { MapCard } from './components/MapCard';
import { MetricPill } from './components/MetricPill';
import { ReadmePage } from './ReadmePage';
import { ReflectionCard } from './components/ReflectionCard';
import { applyScenarioOption, canAdvance, createNewSession } from './game/engine';
import {
  countryPulse,
  currentNationalPosture,
  describeLeader,
  institutionFeelingSummary,
  institutionSpotlight,
  institutionsUnderStrain,
  labelForMetric,
  mostHopefulRegions,
  mostImportantIssues,
  mostNeglectedRegions,
  regionFeelingSummary,
  stewardshipSignal,
  strongestInstitutions,
  topPressuredRegions,
} from './game/selectors';
import { MetricKey, RegionState, ScenarioOption, WorldState } from './game/types';

type ScreenKey = 'home' | 'region' | 'decision' | 'reflection';
type ViewKey = 'play' | 'readme';

function viewFromHash(hash: string): ViewKey {
  return hash === '#readme' ? 'readme' : 'play';
}

const primaryMetrics: Array<{ key: MetricKey; label: string }> = [
  { key: 'happiness', label: 'Happiness' },
  { key: 'health', label: 'Health' },
  { key: 'safety', label: 'Safety' },
  { key: 'fairness', label: 'Fairness' },
  { key: 'prosperity', label: 'Prosperity' },
  { key: 'trust', label: 'Trust' },
  { key: 'resilience', label: 'Resilience' },
  { key: 'stress', label: 'Stress' },
  { key: 'fragility', label: 'Fragility' },
];

export default function App() {
  const [screen, setScreen] = useState<ScreenKey>('home');
  const [view, setView] = useState<ViewKey>(() => viewFromHash(window.location.hash));
  const [world, setWorld] = useState<WorldState>(() => createNewSession());
  const [lastReflection, setLastReflection] = useState('Start a run and discover what sort of steward you become under real pressure.');
  const [lastDelta, setLastDelta] = useState<Array<{ label: string; delta: number }>>([]);
  const [lastOutcomeSummary, setLastOutcomeSummary] = useState<{ improved: string[]; fragile: string[] }>({ improved: [], fragile: [] });

  const activeScenario = world.scenarios[0] ?? null;
  const selectedRegion = world.regions.find((region) => region.id === world.selectedRegionId) ?? world.regions[0];
  const leaderArchetype = useMemo(() => describeLeader(world.country), [world.country]);
  const nationalPosture = useMemo(() => currentNationalPosture(world.country), [world.country]);
  const stewardship = useMemo(() => stewardshipSignal(world.country), [world.country]);
  const pulse = useMemo(() => countryPulse(world.country), [world.country]);
  const pressuredRegions = useMemo(() => topPressuredRegions(world.regions), [world.regions]);
  const hopefulRegions = useMemo(() => mostHopefulRegions(world.regions), [world.regions]);
  const neglectedRegions = useMemo(() => mostNeglectedRegions(world.regions), [world.regions]);
  const strainedInstitutions = useMemo(() => institutionsUnderStrain(world.institutions), [world.institutions]);
  const confidentInstitutions = useMemo(() => strongestInstitutions(world.institutions), [world.institutions]);
  const spotlightInstitution = useMemo(() => institutionSpotlight(world), [world]);
  const topIssues = useMemo(() => mostImportantIssues(world), [world]);

  useEffect(() => {
    const onHashChange = () => setView(viewFromHash(window.location.hash));
    window.addEventListener('hashchange', onHashChange);
    return () => window.removeEventListener('hashchange', onHashChange);
  }, []);

  function selectView(next: ViewKey) {
    setView(next);
    const hash = next === 'readme' ? '#readme' : '';
    window.history.replaceState(null, '', `${window.location.pathname}${hash}`);
  }

  function selectRegion(regionId: string) {
    setWorld((current) => ({ ...current, selectedRegionId: regionId }));
    setScreen('region');
  }

  function chooseOption(option: ScenarioOption) {
    const result = applyScenarioOption(world, option);
    setWorld(result.world);
    setLastReflection(result.outcome.reflectionText);
    setLastDelta(result.outcome.changedMetrics.slice(0, 5).map((item) => ({ label: labelForMetric(item.key), delta: item.delta })));
    setLastOutcomeSummary({ improved: result.outcome.whatImproved, fragile: result.outcome.whatBecameMoreFragile });
    setScreen('reflection');
  }

  function startFreshRun() {
    setWorld(createNewSession());
    setLastReflection('A new run begins. Choose calmly. Help people live well together.');
    setLastDelta([]);
    setLastOutcomeSummary({ improved: [], fragile: [] });
    setScreen('home');
  }

  return (
    <div className="mobile-scene">
      <div className="mobile-shell">
        <div className="view-toggle-bar">
          <button
            type="button"
            className={`view-toggle-bar__button ${view === 'play' ? 'is-active' : ''}`}
            onClick={() => selectView('play')}
          >
            Experience
          </button>
          <button
            type="button"
            className={`view-toggle-bar__button ${view === 'readme' ? 'is-active' : ''}`}
            onClick={() => selectView('readme')}
          >
            README
          </button>
        </div>

        {view === 'readme' ? <ReadmePage /> : (
          <>
        <header className="hero-card">
          <div>
            <p className="eyebrow">Leoland</p>
            <h1>A society worth stewarding</h1>
            <p className="hero-copy">
              Govern with fairness, practical wisdom, and long-term care. In Leoland, humane choices are not soft choices. They are what make a whole country hold together.
            </p>
          </div>
          <div className="hero-badges">
            <span className="badge">Mobile-first</span>
            <span className="badge badge--soft">Desktop-friendly</span>
            <span className="badge badge--soft">Turn {world.country.turn} · {world.country.season}</span>
          </div>
        </header>

        <section className="wellbeing-grid">
          {primaryMetrics.map((metric) => (
            <MetricPill
              key={metric.key}
              label={metric.label}
              value={world.country.metrics[metric.key]}
              tone={metric.key === 'stress' || metric.key === 'fragility' ? 'warning' : 'good'}
            />
          ))}
        </section>

        {screen === 'home' && (
          <>
            <MapCard
              regions={world.regions.map((region) => ({
                id: region.id,
                name: region.name,
                capital: region.identity.capital,
                moodLabel: region.identity.moodLabel,
                culturalNote: region.identity.culturalNote,
                clubAnchor: region.identity.clubAnchor,
                currentPressure: region.currentKeyIssue,
                whatPeopleCareAbout: region.identity.whatPeopleCareAbout,
                coastline: region.identity.coastline,
                metrics: {
                  trust: region.trust,
                  wellbeing: region.wellbeing,
                  pressure: region.pressure,
                  belonging: region.belonging,
                  civicPride: region.civicPride,
                  neglectFeeling: region.neglectFeeling,
                },
                pulseLabel:
                  region.neglectFeeling >= 60
                    ? 'Strained'
                    : region.communityWarmth >= 66 && region.civicPride >= 66
                      ? 'Hopeful'
                      : 'Holding',
                pulseTone:
                  region.neglectFeeling >= 60
                    ? 'strained'
                    : region.communityWarmth >= 66 && region.civicPride >= 66
                      ? 'hopeful'
                      : 'steady',
              }))}
              selectedRegionId={world.selectedRegionId}
              onSelectRegion={selectRegion}
            />

            <section className="panel pulse-panel panel--accent">
              <div className="pulse-panel__top">
                <div>
                  <p className="eyebrow">Country pulse</p>
                  <h2>{pulse.emotionalWeather}</h2>
                </div>
                <div className="region-tags">
                  <span className="badge">{leaderArchetype}</span>
                  <span className="badge badge--soft">{stewardship}</span>
                </div>
              </div>
              <p>{pulse.summary}</p>
              <div className="pulse-grid">
                <div className="pulse-chip">
                  <span className="tiny-label">National story</span>
                  <strong>{pulse.nationalStory}</strong>
                </div>
                <div className="pulse-chip pulse-chip--soft">
                  <span className="tiny-label">Cultural weather</span>
                  <strong>{pulse.culturalMoment.title}</strong>
                  <span>{pulse.culturalMoment.summary}</span>
                </div>
              </div>
            </section>

            <section className="panel-grid">
              <section className="panel">
                <p className="eyebrow">National posture</p>
                <h2>{nationalPosture}</h2>
                <p>{world.country.headlineSituation}</p>
                <div className="mini-story-grid">
                  <div className="story-box">
                    <span className="tiny-label">Best thing improving</span>
                    <strong>{pulse.bestImproving}</strong>
                  </div>
                  <div className="story-box story-box--warning">
                    <span className="tiny-label">Most fragile now</span>
                    <strong>{pulse.mostFragile}</strong>
                  </div>
                </div>
              </section>
              <section className="panel panel--accent">
                <p className="eyebrow">Current scenario</p>
                <h2>{activeScenario?.title ?? 'No active scenario'}</h2>
                <p>{activeScenario?.whatIsAtStake ?? 'The country is waiting for the next question to become clear.'}</p>
                {activeScenario && (
                  <button className="primary-button" type="button" onClick={() => setScreen('decision')}>
                    Consider response
                  </button>
                )}
              </section>
            </section>

            <section className="panel-grid">
              <section className="panel">
                <p className="eyebrow">Most pressured regions</p>
                <ul className="pressure-list">
                  {pressuredRegions.map((region) => (
                    <li key={region.id}>
                      <strong>{region.name}</strong>
                      <span>{region.currentKeyIssue}</span>
                      <small>{region.headline}</small>
                    </li>
                  ))}
                </ul>
              </section>
              <section className="panel">
                <p className="eyebrow">Institution spotlight</p>
                <h2>{spotlightInstitution.name}</h2>
                <p>{pulse.institutionSpotlightSummary}</p>
                <div className="mini-metrics">
                  <span className="badge badge--soft">Morale {spotlightInstitution.morale}</span>
                  <span className="badge badge--soft">Heldness {spotlightInstitution.heldness}</span>
                  <span className="badge badge--soft">Strain {spotlightInstitution.strain}</span>
                </div>
              </section>
            </section>

            <section className="panel-grid">
              <section className="panel">
                <p className="eyebrow">Most hopeful regions</p>
                <ul className="pressure-list">
                  {hopefulRegions.map((region) => (
                    <li key={region.id}>
                      <strong>{region.name}</strong>
                      <span>{region.identity.whatPeopleCareAbout}</span>
                      <small>{regionFeelingSummary(region)}</small>
                    </li>
                  ))}
                </ul>
              </section>
              <section className="panel">
                <p className="eyebrow">Where neglect still bites</p>
                <ul className="pressure-list">
                  {neglectedRegions.map((region) => (
                    <li key={region.id}>
                      <strong>{region.name}</strong>
                      <span>{region.currentKeyIssue}</span>
                      <small>{regionFeelingSummary(region)}</small>
                    </li>
                  ))}
                </ul>
              </section>
            </section>

            <section className="panel-grid">
              <section className="panel">
                <p className="eyebrow">Institutions under strain</p>
                <ul className="pressure-list">
                  {strainedInstitutions.map((institution) => (
                    <li key={institution.id}>
                      <strong>{institution.name}</strong>
                      <span>{institutionFeelingSummary(institution)}</span>
                    </li>
                  ))}
                </ul>
              </section>
              <section className="panel">
                <p className="eyebrow">Institutions helping life feel held</p>
                <ul className="pressure-list">
                  {confidentInstitutions.map((institution) => (
                    <li key={institution.id}>
                      <strong>{institution.name}</strong>
                      <span>{institutionFeelingSummary(institution)}</span>
                    </li>
                  ))}
                </ul>
              </section>
            </section>

            <section className="panel">
              <p className="eyebrow">Top issue tracks</p>
              <div className="issue-grid">
                {topIssues.map((issue) => (
                  <div key={issue.id} className="issue-chip">
                    <strong>{issue.name}</strong>
                    <span>{issue.headline}</span>
                  </div>
                ))}
              </div>
            </section>
          </>
        )}

        {screen === 'region' && <RegionView region={selectedRegion} onBack={() => setScreen('home')} onDecision={() => setScreen('decision')} />}
        {screen === 'decision' && activeScenario && <DecisionCard decision={activeScenario} onChoose={chooseOption} />}
        {screen === 'reflection' && (
          <>
            <ReflectionCard
              reflection={lastReflection}
              leaderArchetype={leaderArchetype}
              changed={lastDelta}
              pulseSummary={pulse.summary}
              culturalMoment={pulse.culturalMoment.title}
            />
            <section className="panel-grid">
              <section className="panel">
                <p className="eyebrow">What improved</p>
                <ul className="pressure-list">
                  {(lastOutcomeSummary.improved.length ? lastOutcomeSummary.improved : ['Nothing yet']).map((label) => (
                    <li key={label}><strong>{label}</strong></li>
                  ))}
                </ul>
              </section>
              <section className="panel panel--accent">
                <p className="eyebrow">What is still fragile</p>
                <ul className="pressure-list">
                  {(lastOutcomeSummary.fragile.length ? lastOutcomeSummary.fragile : ['The country feels steadier after this turn.']).map((label) => (
                    <li key={label}><strong>{label}</strong></li>
                  ))}
                </ul>
              </section>
            </section>
            <section className="panel-grid">
              <section className="panel">
                <p className="eyebrow">Who is still under pressure</p>
                <ul className="pressure-list">
                  {pressuredRegions.map((region) => (
                    <li key={region.id}>
                      <strong>{region.name}</strong>
                      <span>{region.currentKeyIssue}</span>
                    </li>
                  ))}
                </ul>
              </section>
              <section className="panel panel--accent">
                <p className="eyebrow">What kind of society is emerging</p>
                <p>{pulse.nationalStory}</p>
                <div className="mini-story-grid">
                  <div className="story-box">
                    <span className="tiny-label">Best sign of life</span>
                    <strong>{pulse.bestImproving}</strong>
                  </div>
                  <div className="story-box story-box--warning">
                    <span className="tiny-label">Still needs care</span>
                    <strong>{pulse.mostFragile}</strong>
                  </div>
                </div>
              </section>
            </section>
            <section className="panel-grid">
              <section className="panel">
                <p className="eyebrow">National pulse now</p>
                <h2>{pulse.emotionalWeather}</h2>
                <p>{pulse.summary}</p>
              </section>
              <section className="panel panel--accent">
                <p className="eyebrow">Next move</p>
                <p>
                  {canAdvance(world)
                    ? 'Return to the country view, notice which regions and institutions changed, and take the next decision with the whole society in mind.'
                    : 'This first run is complete. Start another and see whether a different kind of stewardship creates a steadier country.'}
                </p>
                <div className="panel-actions">
                  {canAdvance(world) ? (
                    <button className="primary-button" type="button" onClick={() => setScreen('home')}>
                      Back to country
                    </button>
                  ) : (
                    <button className="primary-button" type="button" onClick={startFreshRun}>
                      Start a fresh run
                    </button>
                  )}
                </div>
              </section>
            </section>
          </>
        )}

        <nav className="bottom-nav">
          <button className={screen === 'home' ? 'active' : ''} onClick={() => setScreen('home')}>Country</button>
          <button className={screen === 'region' ? 'active' : ''} onClick={() => setScreen('region')}>Region</button>
          <button className={screen === 'decision' ? 'active' : ''} onClick={() => setScreen('decision')} disabled={!activeScenario}>Decision</button>
          <button className={screen === 'reflection' ? 'active' : ''} onClick={() => setScreen('reflection')}>Reflection</button>
        </nav>
        </>
        )}
      </div>
    </div>
  );
}

function RegionView({ region, onBack, onDecision }: { region: RegionState; onBack: () => void; onDecision: () => void }) {
  return (
    <section className="region-screen">
      <div className="panel panel--accent">
        <p className="eyebrow">Region view</p>
        <h2>{region.name}</h2>
        <p>{region.identity.culturalNote}</p>
      </div>
      <section className="panel-grid">
        <section className="panel">
          <h3>What people care about</h3>
          <p>{region.identity.whatPeopleCareAbout}</p>
          <div className="region-tags">
            <span className="badge">{region.identity.capital}</span>
            <span className="badge badge--soft">{region.identity.clubAnchor}</span>
            <span className="badge badge--soft">{region.identity.coastline}</span>
          </div>
        </section>
        <section className="panel">
          <h3>Current pressure</h3>
          <p>{region.currentKeyIssue}</p>
          <div className="mini-metrics">
            <MetricPill label="Regional trust" value={region.trust} tone="good" />
            <MetricPill label="Wellbeing" value={region.wellbeing} tone="good" />
            <MetricPill label="Pressure" value={region.pressure} tone="warning" />
          </div>
        </section>
      </section>
      <section className="panel-grid">
        <section className="panel">
          <h3>Belonging and resilience</h3>
          <p>{region.headline}</p>
          <div className="mini-metrics">
            <MetricPill label="Belonging" value={region.belonging} tone="good" />
            <MetricPill label="Resilience" value={region.resilience} tone="good" />
            <MetricPill label="Service strain" value={region.serviceStrain} tone="warning" />
          </div>
          <div className="mini-metrics">
            <MetricPill label="Civic pride" value={region.civicPride} tone="good" />
            <MetricPill label="Warmth" value={region.communityWarmth} tone="good" />
          </div>
        </section>
        <section className="panel">
          <h3>Youth and confidence</h3>
          <div className="mini-metrics">
            <MetricPill label="Youth outlook" value={region.youthOutlook} tone="good" />
            <MetricPill label="Neglect feeling" value={region.neglectFeeling} tone="warning" />
          </div>
          <p>{regionFeelingSummary(region)}</p>
        </section>
      </section>
      <section className="panel-grid">
        <section className="panel">
          <h3>Regional note</h3>
          <p>{region.notes}</p>
          <span className="badge badge--soft">{region.identity.moodLabel}</span>
        </section>
        <section className="panel panel--accent">
          <h3>Cultural weather</h3>
          <p>{region.identity.clubAnchor} gives this region a shared ritual, but it is only part of the story.</p>
          <p className="muted">Football is soft civic texture here: belonging, conversation, pride, and the feeling that place still matters.</p>
        </section>
      </section>
      <div className="panel-actions">
        <button className="secondary-button" type="button" onClick={onBack}>Back to country</button>
        <button className="primary-button" type="button" onClick={onDecision}>Respond to the active issue</button>
      </div>
    </section>
  );
}
