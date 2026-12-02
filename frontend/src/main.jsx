import React, { useEffect, useMemo, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { AnimatePresence, motion } from 'framer-motion'
import {
  Activity, ArrowDownRight, ArrowUpRight, BellRing, ChevronDown, CircleHelp,
  Clock3, Download, Eye, Fingerprint, Gauge, Layers3, Network, RefreshCw,
  Search, ShieldAlert, ShieldCheck, SlidersHorizontal, Sparkles, WalletCards,
} from 'lucide-react'
import './styles.css'

const iconByType = {
  structuring: WalletCards,
  layering: Layers3,
  mule: Network,
  round_tripping: RefreshCw,
  shell_company: Fingerprint,
}

function formatNumber(value) {
  return new Intl.NumberFormat('fr-FR').format(value ?? 0)
}

function formatDate(value) {
  if (!value) return '—'
  return new Intl.DateTimeFormat('fr-FR', {
    day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit',
  }).format(new Date(value))
}

function exportRows(rows, kind) {
  const columns = ['account_id', 'tx_id', 'risk_score', 'typologies', 'model', 'timestamp']
  const quote = (value) => `"${String(value ?? '').replaceAll('"', '""')}"`
  const body = [columns.join(','), ...rows.map((row) => columns.map((key) => quote(key === 'typologies' ? (row[key] || []).join('|') : typeof row[key] === 'object' ? JSON.stringify(row[key]) : row[key])).join(','))].join('\n')
  const url = URL.createObjectURL(new Blob(['\ufeff', body], { type: 'text/csv;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = `aml-${kind}.csv`
  link.click()
  URL.revokeObjectURL(url)
}

function scoreTone(score) {
  if (score >= 0.85) return 'critical'
  if (score >= 0.65) return 'high'
  return 'medium'
}

function TrendChart({ rows }) {
  const points = useMemo(() => {
    const list = rows.slice(-14)
    if (!list.length) return { scores: '', alerts: '', labels: [] }
    const max = Math.max(1, ...list.map((row) => row.scores))
    const xy = (value, i) => {
      const x = list.length === 1 ? 50 : 8 + (i / (list.length - 1)) * 484
      const y = 146 - (value / max) * 122
      return `${x},${y}`
    }
    return {
      scores: list.map((row, i) => xy(row.scores, i)).join(' '),
      alerts: list.map((row, i) => xy(row.alerts, i)).join(' '),
      labels: list,
    }
  }, [rows])

  if (!points.labels.length) return <div className="empty-chart">Les scores apparaîtront ici après leur passage dans le pipeline.</div>
  return <div className="chart-wrap">
    <div className="chart-legend"><span><i className="legend-blue" />Transactions scorées</span><span><i className="legend-coral" />Alertes</span></div>
    <svg className="trend-chart" viewBox="0 0 500 170" role="img" aria-label="Volume quotidien réel des scores et alertes">
      {[24, 64, 104, 146].map((y) => <line key={y} x1="8" x2="492" y1={y} y2={y} className="grid-line" />)}
      <polyline points={points.scores} className="line-scores" />
      <polyline points={points.alerts} className="line-alerts" />
      {points.labels.map((row, i) => {
        const x = points.labels.length === 1 ? 50 : 8 + (i / (points.labels.length - 1)) * 484
        const max = Math.max(1, ...points.labels.map((item) => item.scores))
        const y = 146 - (row.scores / max) * 122
        return <circle key={row.date} cx={x} cy={y} r="3" className="chart-dot" />
      })}
    </svg>
    <div className="chart-dates"><span>{points.labels[0]?.date}</span><span>{points.labels.at(-1)?.date}</span></div>
  </div>
}

function App() {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [updated, setUpdated] = useState(null)
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState('all')
  const [activeTab, setActiveTab] = useState('alerts')
  const [selectedAlert, setSelectedAlert] = useState(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [detailError, setDetailError] = useState('')

  async function loadDashboard() {
    try {
      const response = await fetch('/api/dashboard', { cache: 'no-store' })
      if (!response.ok) throw new Error(`API indisponible (${response.status})`)
      const next = await response.json()
      setData(next)
      setUpdated(new Date())
      setError('')
    } catch (err) {
      setError(err.message || 'Connexion aux données impossible')
    }
  }

  async function openAlert(row) {
    setSelectedAlert({ ...row, loading: true })
    setDetailLoading(true)
    setDetailError('')
    try {
      const path = `/api/alerts/${encodeURIComponent(row.tx_id)}?account_id=${encodeURIComponent(row.account_id)}`
      const response = await fetch(path, { cache: 'no-store' })
      if (!response.ok) throw new Error(response.status === 404 ? 'Cette alerte n’existe plus dans PostgreSQL.' : 'Impossible de charger le détail de l’alerte.')
      setSelectedAlert(await response.json())
    } catch (err) {
      setDetailError(err.message)
    } finally {
      setDetailLoading(false)
    }
  }

  useEffect(() => {
    loadDashboard()
    const interval = setInterval(loadDashboard, 5000)
    return () => clearInterval(interval)
  }, [])

  useEffect(() => {
    function closeOnEscape(event) {
      if (event.key === 'Escape') setSelectedAlert(null)
    }
    window.addEventListener('keydown', closeOnEscape)
    return () => window.removeEventListener('keydown', closeOnEscape)
  }, [])

  const events = useMemo(() => {
    const rows = activeTab === 'alerts' ? (data?.alerts_list || []) : (data?.scores_list || [])
    return rows.filter((row) => {
      const text = `${row.account_id} ${row.tx_id} ${(row.typologies || []).join(' ')}`.toLowerCase()
      const matchesQuery = text.includes(query.toLowerCase())
      const matchesFilter = filter === 'all' || (row.typologies || []).includes(filter)
      return matchesQuery && matchesFilter
    })
  }, [activeTab, data, query, filter])

  const total = data?.totals || {}
  const priorityAlert = data?.alerts_list?.[0]
  const topRisk = priorityAlert?.risk_score
  const alertThreshold = priorityAlert?.threshold
  const testCoverage = total.test_labels ? (100 * total.test_scored / total.test_labels).toFixed(1) : '0.0'

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><ShieldCheck size={22} /></div><span>sentinel<span className="brand-light">AML</span></span></div>
      <div className="side-label">SUPERVISION</div>
      <button className="nav-item selected"><Gauge size={18} /><span>Vue d’ensemble</span><span className="nav-marker" /></button>
      <button className="nav-item" onClick={() => { setActiveTab('alerts'); document.getElementById('activity')?.scrollIntoView({ behavior: 'smooth' }) }}><BellRing size={18} /><span>Alertes</span><span className="nav-count">{total.alerts ?? '—'}</span></button>
      <button className="nav-item" onClick={() => { setActiveTab('scores'); document.getElementById('activity')?.scrollIntoView({ behavior: 'smooth' }) }}><Activity size={18} /><span>Transactions scorées</span></button>
      <button className="nav-item" onClick={() => document.getElementById('typologies')?.scrollIntoView({ behavior: 'smooth' })}><Network size={18} /><span>Typologies AML</span></button>
      <div className="side-label side-label-lower">ESPACE PROJET</div>
      <div className="workspace-card"><div className="workspace-avatar">P</div><div><b>Projet PFA</b><small>Environnement local</small></div><ChevronDown size={15} /></div>
      <div className="sidebar-bottom"><div className="user-avatar">AM</div><div><b>Analyste AML</b><small>Équipe de détection</small></div><CircleHelp size={17} /></div>
    </aside>

    <main className="main-content">
      <header className="topbar">
        <div className="breadcrumb">Supervision <span>/</span> <b>Vue d’ensemble</b></div>
        <div className="topbar-right">
          <div className="live-pill"><span className={`live-dot ${error ? 'offline' : ''}`} />{error ? 'API déconnectée' : 'PostgreSQL connecté'}</div>
          <button className="icon-button" title="Actualiser" onClick={loadDashboard}><RefreshCw size={17} /></button>
          <button className="profile-button"><div className="user-avatar small">AM</div><ChevronDown size={14} /></button>
        </div>
      </header>

      <section className="page-heading">
        <div><div className="eyebrow"><Sparkles size={14} /> CENTRE DE CONTRÔLE AML</div><h1>Vue d’ensemble</h1><p>Surveillance des scores et des alertes issus du pipeline de détection.</p></div>
        <div className="heading-actions"><div className="date-select"><Clock3 size={16} /><span>Activité récente</span><ChevronDown size={14} /></div><button className="export-button" onClick={() => exportRows(activeTab === 'alerts' ? (data?.alerts_list || []) : (data?.scores_list || []), activeTab)}><Download size={16} /> Exporter CSV</button></div>
      </section>

      {error && <div className="error-banner"><ShieldAlert size={17} />{error} — Vérifie que les services Docker et le service dashboard-api sont actifs.</div>}

      <div className="data-notice"><div className="notice-icon"><Eye size={17} /></div><span><b>Données lues en direct depuis PostgreSQL.</b> Les catégories AML sont rapprochées après scoring avec les labels du jeu de test généré; elles ne sont pas injectées au modèle.</span><span className="update-time">{updated ? `Interface actualisée ${formatDate(updated)}` : 'Connexion…'}</span></div>

      <section className="metrics-grid">
        <MetricCard icon={BellRing} label="Alertes détectées" value={formatNumber(total.alerts)} detail="Enregistrées par le scorer" tone="coral" delay={0.02} />
        <MetricCard icon={Activity} label="Transactions scorées" value={formatNumber(total.scores)} detail="Événements traités" tone="blue" delay={0.08} />
        <MetricCard icon={Network} label="Comptes analysés" value={formatNumber(total.features)} detail="Lignes de features en base" tone="violet" delay={0.14} />
        <MetricCard icon={ShieldCheck} label="Transactions de test scorées" value={formatNumber(total.test_scored)} detail={`${formatNumber(total.test_labels)} transactions AML étiquetées`} tone="green" delay={0.2} />
      </section>

      <section className="overview-grid">
        <motion.div className="panel trend-panel" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.23 }}>
          <div className="panel-header"><div><h2>Activité du pipeline</h2><p>Scores et alertes réellement persistés</p></div><div className="chart-period"><span className="period-dot" />Derniers jours</div></div>
          <TrendChart rows={data?.daily || []} />
          <div className="trend-summary"><span><b>{formatNumber(total.scores)}</b> scores traités</span><span><b>{formatNumber(total.alerts)}</b> alertes générées</span></div>
        </motion.div>
        <motion.div className="panel risk-panel" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.29 }}>
          <div className="panel-header"><div><h2>Score du modèle</h2><p>Valeur calculée pour l’alerte prioritaire</p></div><div className="risk-icon"><ShieldAlert size={18} /></div></div>
          <div className="risk-value">{topRisk == null ? '—' : `${(topRisk * 100).toFixed(1)} / 100`}</div>
          <div className="risk-meter"><span style={{ width: `${Math.min(100, (topRisk || 0) * 100)}%` }} /></div>
          <div className="risk-scale"><span>Modéré</span><span>Élevé</span><span>Critique</span></div>
          <div className="risk-footnote"><ArrowUpRight size={15} />Score réel : {topRisk == null ? 'aucune alerte' : `${(topRisk * 100).toFixed(1)} %`}{alertThreshold == null ? '' : ` · seuil : ${(alertThreshold * 100).toFixed(1)} %`}</div>
        </motion.div>
      </section>

      <section className="evaluation-section panel">
        <div className="section-heading evaluation-heading"><div><div className="eyebrow">PIPELINE EN DIRECT</div><h2>Résultats actuels sur les scénarios de test</h2><p>Valeurs recalculées depuis les scores et alertes PostgreSQL à chaque actualisation.</p></div><div className="truth-badge"><Activity size={15} />Couverture {testCoverage}%</div></div>
        <div className="evaluation-grid"><div className="evaluation-card"><div className="evaluation-model">Transactions AML étiquetées</div><div className="evaluation-values"><span><small>Scénario</small><b>{formatNumber(total.test_labels)}</b></span><span><small>Scorées</small><b>{formatNumber(total.test_scored)}</b></span><span><small>En alerte</small><b>{formatNumber(total.test_alerts)}</b></span></div></div></div>
        <div className="evaluation-caption">Les catégories de fraude sont rattachées après scoring à partir des labels synthétiques. Le score est un indice de risque des règles, pas une probabilité calibrée.</div>
      </section>

      <section id="typologies" className="section-block">
        <div className="section-heading"><div><div className="eyebrow">SCÉNARIOS DU SIMULATEUR</div><h2>Typologies de blanchiment</h2><p>Cas et transactions issus des labels synthétiques générés pour les tests.</p></div><div className="truth-badge"><Fingerprint size={15} />Vérité terrain du test</div></div>
        <div className="typology-grid">
          {(data?.typologies || []).map((item, index) => <TypologyCard key={item.id} item={item} index={index} onSelect={() => { setFilter(filter === item.id ? 'all' : item.id); setActiveTab('alerts'); document.getElementById('activity')?.scrollIntoView({ behavior: 'smooth' }) }} active={filter === item.id} />)}
          {!data?.typologies?.length && <div className="empty-state">Aucun label de test chargé. Génère le profil light pour alimenter cette vue.</div>}
        </div>
      </section>

      <section id="activity" className="panel activity-panel">
        <div className="activity-header"><div><div className="eyebrow">DONNÉES OPÉRATIONNELLES</div><h2>{activeTab === 'alerts' ? 'Alertes récentes' : 'Dernières transactions scorées'}</h2><p>{activeTab === 'alerts' ? 'Alertes écrites par le scorer dans PostgreSQL.' : 'Scores réels écrits par le scorer dans PostgreSQL.'}</p></div><button className="filter-button" onClick={() => setFilter(filter === 'all' ? 'structuring' : 'all')}><SlidersHorizontal size={16} />{filter === 'all' ? 'Filtres' : 'Réinitialiser'}</button></div>
        <div className="table-toolbar"><div className="tabs"><button className={activeTab === 'alerts' ? 'active' : ''} onClick={() => { setActiveTab('alerts'); setFilter('all') }}>Alertes <span>{formatNumber(total.alerts)}</span></button><button className={activeTab === 'scores' ? 'active' : ''} onClick={() => { setActiveTab('scores'); setFilter('all') }}>Scores réels <span>{formatNumber(total.scores)}</span></button></div><label className="search-box"><Search size={16} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Rechercher un compte ou une transaction" /></label></div>
        <div className="table-scroll"><table><thead><tr><th>COMPTE / TRANSACTION</th><th>SCORE CALCULÉ PAR LE MODÈLE</th><th>TYPE DE BLANCHIMENT</th><th>MODÈLE / EXPLICATION</th><th>DATE</th></tr></thead><tbody>
          <AnimatePresence mode="popLayout">
            {events.map((row, index) => <motion.tr key={`${row.account_id}-${row.tx_id}`} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0 }} transition={{ delay: Math.min(index * 0.025, 0.25) }} className={activeTab === 'alerts' ? 'clickable-row' : ''} onClick={() => activeTab === 'alerts' && openAlert(row)}>
              <td><b className="account-id">{row.account_id}</b><small>{row.tx_id}</small></td>
              <td><span className={`score-pill ${scoreTone(row.risk_score)}`}><span />{(row.risk_score * 100).toFixed(1)}%</span></td>
              <td>{row.typologies?.length ? <div className="type-tags">{row.typologies.map((type) => <span key={type} className="type-tag">{data.typologies.find((item) => item.id === type)?.name || type}</span>)}<small className="label-origin">label test</small></div> : <span className="unclassified">À qualifier</span>}</td>
              <td><span className="model-name">{typeof row.model === 'object' ? Object.keys(row.model || {}).join(', ') : row.model || 'rules'}</span><small className="explanation">{row.explanation ? JSON.stringify(row.explanation).slice(0, 100) : 'Score réel du pipeline'}</small></td>
              <td className="date-cell">{formatDate(row.timestamp)}</td>
            </motion.tr>)}
          </AnimatePresence>
          {!events.length && <tr><td colSpan="5" className="table-empty">{error ? 'En attente de connexion à PostgreSQL…' : activeTab === 'alerts' ? 'Aucune alerte correspondante dans PostgreSQL.' : 'Aucun score correspondant dans PostgreSQL.'}</td></tr>}
        </tbody></table></div>
        <div className="table-footer"><span>Source : PostgreSQL <span className="footer-separator">·</span> toutes les lignes chargées</span><span>Rafraîchissement automatique toutes les 5 secondes <span className="live-dot" /></span></div>
      </section>

      <footer className="page-footer"><span>Sentinel AML <i>•</i> Environnement de démonstration local</span><span>Transactions et labels synthétiques uniquement</span></footer>
    </main>
    <AnimatePresence>{selectedAlert && <AlertModal alert={selectedAlert} loading={detailLoading} error={detailError} onClose={() => setSelectedAlert(null)} typologies={data?.typologies || []} />}</AnimatePresence>
  </div>
}

function MetricCard({ icon: Icon, label, value, detail, tone, delay }) {
  return <motion.div className="metric-card" initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ delay }} whileHover={{ y: -3 }}>
    <div className={`metric-icon ${tone}`}><Icon size={18} /></div><div className="metric-label">{label}</div><div className="metric-value">{value}</div><div className="metric-detail">{detail}</div>
  </motion.div>
}

function TypologyCard({ item, index, onSelect, active }) {
  const Icon = iconByType[item.id] || ShieldAlert
  return <motion.button className={`typology-card ${active ? 'typology-active' : ''}`} onClick={onSelect} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.3 + index * 0.06 }} whileHover={{ y: -3 }}>
    <div className={`type-icon type-${index}`}><Icon size={18} /></div><div className="typology-title">{item.name}</div><p>{item.description}</p><div className="typology-stats"><span><b>{formatNumber(item.alerted_cases)}/{formatNumber(item.cases)}</b> cas alertés</span><span><b>{formatNumber(item.scored_transactions)}/{formatNumber(item.test_transactions)}</b> tx scorées</span><span><b>{formatNumber(item.alerts)}</b> alertes</span></div>
  </motion.button>
}

function AlertModal({ alert, loading, error, onClose, typologies }) {
  const explanation = alert.explanation || {}
  const transaction = alert.transaction
  const label = alert.label_context?.[0]
  const typeName = (id) => typologies.find((item) => item.id === id)?.name || id
  const ruleNames = (explanation.fired_rules || []).map((rule) => rule.replaceAll('_', ' '))
  return <motion.div className="modal-backdrop" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
    <motion.section className="alert-modal" role="dialog" aria-modal="true" aria-labelledby="alert-dialog-title" initial={{ opacity: 0, y: 18, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: 12, scale: 0.98 }} transition={{ duration: 0.18 }}>
      <header className="modal-header"><div><div className="eyebrow"><ShieldAlert size={14} /> ALERTE DE RISQUE</div><h2 id="alert-dialog-title">Détail de l’alerte</h2><p>{alert.tx_id} <span>·</span> {alert.account_id}</p></div><button className="modal-close" onClick={onClose} aria-label="Fermer">×</button></header>
      {loading && <div className="modal-loading"><RefreshCw size={17} className="spin" /> Lecture de l’alerte et des transactions associées…</div>}
      {error && <div className="modal-error">{error}</div>}
      {!loading && !error && <div className="modal-body">
      <div className="modal-score"><div><small>Score calculé par le modèle</small><b className={`score-big ${scoreTone(alert.risk_score)}`}>{`${(alert.risk_score * 100).toFixed(2)} / 100`}</b><span className="threshold-line">Seuil d’alerte : {alert.threshold == null ? 'non enregistré' : `${(alert.threshold * 100).toFixed(1)} / 100`}</span></div><div className="modal-type-wrap"><small>Typologie rapprochée</small>{alert.typologies?.length ? alert.typologies.map((item) => <span className="type-tag" key={item}>{typeName(item)}</span>) : <span className="unclassified">Aucune correspondance dans le label de test</span>}</div></div>
        <div className="detail-grid"><Detail label="Date de l’alerte" value={formatDate(alert.timestamp)} /><Detail label="Compte concerné" value={alert.account_id} /><Detail label="Transaction" value={alert.tx_id} /><Detail label="Modèle utilisé" value={typeof alert.model === 'object' ? Object.keys(alert.model || {}).join(', ') : alert.model || explanation.model || '—'} /></div>
        <div className="modal-subheading">Transaction observée</div>
        {transaction ? <div className="detail-grid transaction-grid"><Detail label="Montant" value={`${formatNumber(Number(transaction.amount).toFixed(2))} ${transaction.currency}`} /><Detail label="Canal" value={transaction.channel?.replaceAll('_', ' ')} /><Detail label="Compte source" value={transaction.source_account_id} /><Detail label="Compte destinataire" value={transaction.target_account_id} /><Detail label="Horodatage événement" value={formatDate(transaction.timestamp)} /><Detail label="Ville" value={transaction.city} /></div> : <div className="source-empty">Détail transactionnel indisponible pour cet identifiant dans le CSV source généré.</div>}
        <div className="modal-subheading">Pourquoi cette alerte ?</div><div className="explanation-box">{explanation.message_fr || 'Le score a atteint le seuil configuré pour le modèle.'}</div>
        {!!ruleNames.length && <div className="rule-list">{ruleNames.map((rule) => <span className="rule-chip" key={rule}><ShieldCheck size={12} />{rule}</span>)}</div>}
        {!!label && <div className="label-context"><Fingerprint size={15} /><div><b>Correspondance avec la vérité terrain du test</b><span>{typeName(label.scenario)} · rôle : {label.role?.replaceAll('_', ' ')} · cas : {label.case_id} · niveau : {label.sophistication}</span><small>{formatDate(label.start_ts)} → {formatDate(label.end_ts)}</small></div></div>}
        {alert.related_transactions?.length > 1 && <><div className="modal-subheading">Autres transactions liées au compte</div><div className="related-list">{alert.related_transactions.map((item) => <div className="related-row" key={item.tx_id}><span>{formatDate(item.timestamp)}</span><b>{item.tx_id}</b><span>{item.channel?.replaceAll('_', ' ')}</span><strong>{formatNumber(Number(item.amount).toFixed(2))} {item.currency}</strong></div>)}</div></>}
        <div className="modal-footnote">Source : PostgreSQL et jeu synthétique généré. Le label sert à qualifier le résultat après scoring; il n’entre pas dans le calcul. Le score de règles est un indice de risque, pas une probabilité calibrée.</div>
      </div>}
    </motion.section>
  </motion.div>
}

function Detail({ label, value }) {
  return <div className="detail-field"><small>{label}</small><b>{value || '—'}</b></div>
}

createRoot(document.getElementById('root')).render(<React.StrictMode><App /></React.StrictMode>)
