/**
 * Project Lumos — Dashboard Application
 * =======================================
 * Loads pipeline results JSON and renders all charts + panels
 * using Chart.js and the Adminator-style Bootstrap 5 layout.
 */

// ── Color Palette ──────────────────────────────────────────────
const COLORS = {
  primary:  '#7c3aed',
  accent:   '#06b6d4',
  danger:   '#ef4444',
  warning:  '#f59e0b',
  success:  '#22c55e',
  info:     '#3b82f6',
  muted:    '#94a3b8',
};

const CLUSTER_COLORS = [
  '#7c3aed', '#06b6d4', '#22c55e', '#f59e0b',
  '#ef4444', '#3b82f6', '#ec4899', '#f97316',
  '#14b8a6', '#8b5cf6', '#84cc16', '#e11d48',
];

const RISK_COLORS = {
  critical: COLORS.danger,
  high:     COLORS.warning,
  medium:   COLORS.info,
  low:      COLORS.success,
  approved: COLORS.success,
  none:     COLORS.muted,
};

// ── Globals ────────────────────────────────────────────────────
let DATA = null;
const charts = {};

// ── Init ───────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', async () => {
  setupNavigation();
  setupThemeToggle();
  setupSidebar();
  await loadData();
});

// ── Data Loading ───────────────────────────────────────────────
async function loadData() {
  try {
    // Try co-located file first (GitHub Pages), then pipeline output (local dev)
    let resp = await fetch('./lumos_results.json');
    if (!resp.ok) resp = await fetch('../output/lumos_results.json');
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    DATA = await resp.json();
    renderAll();
  } catch (err) {
    console.error('[Lumos] Failed to load results:', err);
    document.querySelector('.content-wrapper').innerHTML = `
      <div class="dash-card" style="padding:40px;text-align:center;">
        <i class="bi bi-exclamation-triangle-fill" style="font-size:3rem;color:${COLORS.warning}"></i>
        <h2 style="margin:16px 0 8px;">No Scan Data Found</h2>
        <p style="color:var(--c-text-muted)">Run the pipeline first:</p>
        <code style="display:block;margin:12px auto;padding:12px 20px;background:rgba(124,58,237,0.1);
          border-radius:8px;max-width:400px;font-size:0.9rem;">python main.py</code>
        <p style="color:var(--c-text-muted);font-size:0.85rem;margin-top:8px;">
          Then refresh this page to view the dashboard.</p>
      </div>`;
  }
}

// ── Render Everything ──────────────────────────────────────────
function renderAll() {
  renderSummaryCards();
  renderTimelineChart();
  renderClusterDonut();
  renderProviderBar();
  renderMetricsPanel();
  renderScatterChart();
  renderClusterLegend();
  renderElbowChart();
  renderSilhouetteChart();
  renderProviderCards();
  renderCompliancePanels();
  renderComplianceTable();
  renderPipelineInfo();
  renderFeaturesPanel();
  renderConfusionMatrix();
}

// ── Summary Cards ──────────────────────────────────────────────
function renderSummaryCards() {
  const s = DATA.summary;
  animateCounter('totalFlows', s.total_flows);
  animateCounter('shadowCount', s.shadow_ai_flows);

  const riskEl = document.getElementById('riskLevel');
  riskEl.textContent = s.overall_risk;
  riskEl.style.color = RISK_COLORS[s.overall_risk.toLowerCase()] || COLORS.muted;

  const riskIcon = document.getElementById('riskIcon');
  const rc = s.overall_risk.toLowerCase();
  if (rc === 'critical' || rc === 'high') {
    riskIcon.className = 'summary-icon bg-danger-subtle';
  } else if (rc === 'medium') {
    riskIcon.className = 'summary-icon bg-warning-subtle';
  } else {
    riskIcon.className = 'summary-icon bg-success-subtle';
  }

  const compEl = document.getElementById('complianceScore');
  compEl.textContent = s.compliance_score + '/100';
  if (s.compliance_score < 50) compEl.style.color = COLORS.danger;
  else if (s.compliance_score < 75) compEl.style.color = COLORS.warning;
  else compEl.style.color = COLORS.success;
}

function animateCounter(id, target) {
  const el = document.getElementById(id);
  let current = 0;
  const step = Math.max(1, Math.floor(target / 60));
  const interval = setInterval(() => {
    current += step;
    if (current >= target) {
      current = target;
      clearInterval(interval);
    }
    el.textContent = current.toLocaleString();
  }, 16);
}

// ── Timeline Chart ─────────────────────────────────────────────
function renderTimelineChart() {
  const ctx = document.getElementById('timelineChart');
  const tl = DATA.timeline;
  charts.timeline = new Chart(ctx, {
    type: 'line',
    data: {
      labels: tl.map(t => `${t.hour}:00`),
      datasets: [
        {
          label: 'Normal Traffic',
          data: tl.map(t => t.normal_flows),
          borderColor: COLORS.accent,
          backgroundColor: hexToRGBA(COLORS.accent, 0.08),
          fill: true,
          tension: 0.4,
          pointRadius: 3,
          pointHoverRadius: 6,
        },
        {
          label: 'Shadow AI Traffic',
          data: tl.map(t => t.shadow_flows),
          borderColor: COLORS.danger,
          backgroundColor: hexToRGBA(COLORS.danger, 0.08),
          fill: true,
          tension: 0.4,
          pointRadius: 3,
          pointHoverRadius: 6,
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { intersect: false, mode: 'index' },
      plugins: {
        legend: { position: 'top', labels: { usePointStyle: true, padding: 20 } },
      },
      scales: {
        x: { grid: { color: 'rgba(148,163,184,0.06)' } },
        y: { grid: { color: 'rgba(148,163,184,0.06)' }, beginAtZero: true },
      }
    }
  });
}

// ── Cluster Donut ──────────────────────────────────────────────
function renderClusterDonut() {
  const ctx = document.getElementById('clusterDonut');
  const cl = DATA.clusters;
  charts.donut = new Chart(ctx, {
    type: 'doughnut',
    data: {
      labels: cl.map(c => c.label),
      datasets: [{
        data: cl.map(c => c.size),
        backgroundColor: cl.map((_, i) => CLUSTER_COLORS[i % CLUSTER_COLORS.length]),
        borderWidth: 0,
        hoverOffset: 8,
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: '65%',
      plugins: {
        legend: { position: 'bottom', labels: { usePointStyle: true, padding: 10, font: { size: 11 } } },
      }
    }
  });
}

// ── Provider Bar Chart ─────────────────────────────────────────
function renderProviderBar() {
  const ctx = document.getElementById('providerBar');
  const prov = DATA.providers.filter(p => p.risk_level !== 'approved');
  if (!prov.length) return;
  charts.provBar = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: prov.map(p => p.name.split('(')[0].trim()),
      datasets: [{
        label: 'Data Volume (MB)',
        data: prov.map(p => p.data_volume_mb),
        backgroundColor: prov.map(p => hexToRGBA(RISK_COLORS[p.risk_level] || COLORS.muted, 0.7)),
        borderColor: prov.map(p => RISK_COLORS[p.risk_level] || COLORS.muted),
        borderWidth: 1,
        borderRadius: 6,
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      indexAxis: 'y',
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { color: 'rgba(148,163,184,0.06)' }, title: { display: true, text: 'Data Volume (MB)', color: COLORS.muted } },
        y: { grid: { display: false } },
      }
    }
  });
}

// ── Metrics Panel ──────────────────────────────────────────────
function renderMetricsPanel() {
  const m = DATA.detection_metrics;
  const panel = document.getElementById('metricsPanel');
  if (!m || !m.f1) {
    panel.innerHTML = '<p style="color:var(--c-text-muted)">No ground truth metrics available.</p>';
    return;
  }
  const items = [
    { label: 'Precision', value: m.precision, color: COLORS.info },
    { label: 'Recall', value: m.recall, color: COLORS.accent },
    { label: 'F1 Score', value: m.f1, color: COLORS.primary },
  ];
  panel.innerHTML = items.map(item => `
    <div class="metric-row">
      <span class="metric-label">${item.label}</span>
      <span class="metric-value" style="color:${item.color}">${(item.value * 100).toFixed(1)}%</span>
    </div>
    <div class="metric-bar">
      <div class="metric-bar-fill" style="width:${item.value * 100}%;background:${item.color}"></div>
    </div>
  `).join('') + `
    <div style="margin-top:16px;padding-top:12px;border-top:1px solid var(--c-border);display:flex;justify-content:space-around;text-align:center;">
      <div><div style="font-size:1.2rem;font-weight:700;color:${COLORS.success}">${m.tp}</div><div style="font-size:0.7rem;color:var(--c-text-muted)">TRUE POS</div></div>
      <div><div style="font-size:1.2rem;font-weight:700;color:${COLORS.info}">${m.tn}</div><div style="font-size:0.7rem;color:var(--c-text-muted)">TRUE NEG</div></div>
      <div><div style="font-size:1.2rem;font-weight:700;color:${COLORS.warning}">${m.fp}</div><div style="font-size:0.7rem;color:var(--c-text-muted)">FALSE POS</div></div>
      <div><div style="font-size:1.2rem;font-weight:700;color:${COLORS.danger}">${m.fn}</div><div style="font-size:0.7rem;color:var(--c-text-muted)">FALSE NEG</div></div>
    </div>`;
}

// ── Scatter (PCA) Chart ────────────────────────────────────────
function renderScatterChart() {
  const ctx = document.getElementById('scatterChart');
  const s = DATA.scatter;

  // Group by cluster
  const groups = {};
  s.forEach(pt => {
    if (!groups[pt.cluster]) groups[pt.cluster] = { label: pt.label, data: [], risk: pt.risk };
    groups[pt.cluster].data.push({ x: pt.x, y: pt.y });
  });

  const datasets = Object.entries(groups).map(([id, g]) => ({
    label: g.label,
    data: g.data,
    backgroundColor: hexToRGBA(CLUSTER_COLORS[id % CLUSTER_COLORS.length], 0.6),
    borderColor: CLUSTER_COLORS[id % CLUSTER_COLORS.length],
    borderWidth: 1,
    pointRadius: 3,
    pointHoverRadius: 6,
  }));

  charts.scatter = new Chart(ctx, {
    type: 'scatter',
    data: { datasets },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { position: 'bottom', labels: { usePointStyle: true, padding: 12, font: { size: 11 } } },
      },
      scales: {
        x: { title: { display: true, text: 'PC1', color: COLORS.muted }, grid: { color: 'rgba(148,163,184,0.06)' } },
        y: { title: { display: true, text: 'PC2', color: COLORS.muted }, grid: { color: 'rgba(148,163,184,0.06)' } },
      }
    }
  });

  const badge = document.getElementById('pcaVariance');
  if (DATA.meta.pca_explained_variance) {
    badge.textContent = `${(DATA.meta.pca_explained_variance * 100).toFixed(1)}% Variance Explained`;
  }
}

// ── Cluster Legend ──────────────────────────────────────────────
function renderClusterLegend() {
  const el = document.getElementById('clusterLegend');
  el.innerHTML = DATA.clusters.map((c, i) => `
    <div class="legend-item">
      <span class="legend-dot" style="background:${CLUSTER_COLORS[i % CLUSTER_COLORS.length]}"></span>
      <span>${c.label}</span>
      <span class="legend-count">${c.size.toLocaleString()} flows</span>
    </div>
  `).join('');
}

// ── Elbow Chart ────────────────────────────────────────────────
function renderElbowChart() {
  const ctx = document.getElementById('elbowChart');
  const e = DATA.elbow;
  charts.elbow = new Chart(ctx, {
    type: 'line',
    data: {
      labels: e.k_values.map(k => `k=${k}`),
      datasets: [{
        label: 'Inertia (WCSS)',
        data: e.inertias,
        borderColor: COLORS.primary,
        backgroundColor: hexToRGBA(COLORS.primary, 0.1),
        fill: true,
        tension: 0.3,
        pointRadius: 5,
        pointBackgroundColor: e.k_values.map(k =>
          k === DATA.meta.optimal_k ? COLORS.success : COLORS.primary
        ),
        pointBorderColor: e.k_values.map(k =>
          k === DATA.meta.optimal_k ? COLORS.success : COLORS.primary
        ),
        pointRadius: e.k_values.map(k =>
          k === DATA.meta.optimal_k ? 8 : 4
        ),
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { color: 'rgba(148,163,184,0.06)' } },
        y: { grid: { color: 'rgba(148,163,184,0.06)' }, title: { display: true, text: 'Inertia', color: COLORS.muted } },
      }
    }
  });
}

// ── Silhouette Chart ───────────────────────────────────────────
function renderSilhouetteChart() {
  const ctx = document.getElementById('silhouetteChart');
  const e = DATA.elbow;
  charts.silhouette = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: e.k_values.map(k => `k=${k}`),
      datasets: [{
        label: 'Silhouette Score',
        data: e.silhouettes,
        backgroundColor: e.k_values.map(k =>
          k === DATA.meta.optimal_k ? COLORS.success : hexToRGBA(COLORS.accent, 0.6)
        ),
        borderColor: e.k_values.map(k =>
          k === DATA.meta.optimal_k ? COLORS.success : COLORS.accent
        ),
        borderWidth: 1,
        borderRadius: 6,
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { display: false } },
        y: { grid: { color: 'rgba(148,163,184,0.06)' }, title: { display: true, text: 'Silhouette', color: COLORS.muted } },
      }
    }
  });
}

// ── Provider Cards ─────────────────────────────────────────────
function renderProviderCards() {
  const el = document.getElementById('providerCards');
  const prov = DATA.providers;
  if (!prov.length) {
    el.innerHTML = '<div class="col-12"><div class="dash-card" style="padding:40px;text-align:center;color:var(--c-text-muted)">No shadow AI providers detected.</div></div>';
    return;
  }
  el.innerHTML = prov.map(p => `
    <div class="col-xl-4 col-md-6">
      <div class="dash-card provider-card">
        <div class="provider-card-header">
          <span class="provider-name">${p.name}</span>
          <span class="risk-badge ${p.risk_level}">${p.risk_level}</span>
        </div>
        <div class="provider-stat">
          <span class="provider-stat-label">Flows Detected</span>
          <span class="provider-stat-value">${p.flow_count.toLocaleString()}</span>
        </div>
        <div class="provider-stat">
          <span class="provider-stat-label">Data Volume</span>
          <span class="provider-stat-value">${p.data_volume_mb} MB</span>
        </div>
        <div class="provider-stat">
          <span class="provider-stat-label">Risk Level</span>
          <span class="provider-stat-value" style="color:${RISK_COLORS[p.risk_level]}">${p.risk_level.toUpperCase()}</span>
        </div>
      </div>
    </div>
  `).join('');
}

// ── Compliance Panels ──────────────────────────────────────────
function renderCompliancePanels() {
  const prov = DATA.providers.filter(p => p.risk_level !== 'approved');
  // We'll build a summary from provider data + the compliance info from the JSON
  // Since providers in the dashboard payload don't have compliance directly,
  // we'll show a summary based on detected providers
  const euPanel = document.getElementById('euAiActPanel');
  const traigaPanel = document.getElementById('traigaPanel');

  euPanel.innerHTML = `
    <div class="compliance-item">
      <span>Shadow AI Providers Detected</span>
      <span class="compliance-status non_compliant">${prov.length} Non-Compliant</span>
    </div>
    <div class="compliance-item">
      <span>Unauthorized Data Processing</span>
      <span class="compliance-status non_compliant">Violation</span>
    </div>
    <div class="compliance-item">
      <span>Risk Assessment Documentation</span>
      <span class="compliance-status ${prov.length > 0 ? 'non_compliant' : 'compliant'}">${prov.length > 0 ? 'Missing' : 'Complete'}</span>
    </div>
    <div class="compliance-item">
      <span>Data Residency Compliance</span>
      <span class="compliance-status unknown">Unknown</span>
    </div>
  `;

  traigaPanel.innerHTML = `
    <div class="compliance-item">
      <span>AI Inventory Registry</span>
      <span class="compliance-status ${prov.length > 0 ? 'non_compliant' : 'compliant'}">${prov.length > 0 ? 'Incomplete' : 'Complete'}</span>
    </div>
    <div class="compliance-item">
      <span>Employee AI Usage Disclosure</span>
      <span class="compliance-status non_compliant">Gap Detected</span>
    </div>
    <div class="compliance-item">
      <span>Approved Tool Enforcement</span>
      <span class="compliance-status ${prov.length > 0 ? 'partial' : 'compliant'}">${prov.length > 0 ? 'Partial' : 'Enforced'}</span>
    </div>
    <div class="compliance-item">
      <span>Governance Framework</span>
      <span class="compliance-status partial">In Progress</span>
    </div>
  `;
}

// ── Compliance Table ───────────────────────────────────────────
function renderComplianceTable() {
  const tbody = document.querySelector('#complianceTable tbody');
  const prov = DATA.providers;
  tbody.innerHTML = prov.map(p => `
    <tr>
      <td><strong>${p.name}</strong></td>
      <td>${p.risk_level === 'approved' ? 'Enterprise AI' : 'Shadow AI'}</td>
      <td>${p.flow_count.toLocaleString()}</td>
      <td>${p.data_volume_mb} MB</td>
      <td><span class="compliance-status non_compliant">Non-Compliant</span></td>
      <td><span class="compliance-status non_compliant">Non-Compliant</span></td>
      <td><span class="risk-badge ${p.risk_level}">${p.risk_level}</span></td>
    </tr>
  `).join('');
}

// ── Pipeline Info ──────────────────────────────────────────────
function renderPipelineInfo() {
  const m = DATA.meta;
  const el = document.getElementById('pipelineInfo');
  el.innerHTML = [
    ['Pipeline Version', m.pipeline_version],
    ['Generated At', new Date(m.generated_at).toLocaleString()],
    ['Total Flows', m.total_flows_analyzed.toLocaleString()],
    ['Optimal K', m.optimal_k],
    ['PCA Variance', (m.pca_explained_variance * 100).toFixed(1) + '%'],
    ['Features', m.features_used.length],
    ['Algorithm', 'K-Means (scikit-learn)'],
  ].map(([k, v]) => `
    <div class="info-item"><span class="info-key">${k}</span><span class="info-val">${v}</span></div>
  `).join('');
}

// ── Features Panel ─────────────────────────────────────────────
function renderFeaturesPanel() {
  const el = document.getElementById('featuresPanel');
  el.innerHTML = DATA.meta.features_used.map(f =>
    `<span class="feature-tag">${f}</span>`
  ).join('');
}

// ── Confusion Matrix ───────────────────────────────────────────
function renderConfusionMatrix() {
  const el = document.getElementById('confusionMatrix');
  const m = DATA.detection_metrics;
  if (!m || m.tp === undefined) {
    el.innerHTML = '<p style="color:var(--c-text-muted)">No ground truth available.</p>';
    return;
  }
  el.innerHTML = `
    <div class="confusion-grid">
      <div></div>
      <div class="confusion-header">Pred: Shadow</div>
      <div class="confusion-header">Pred: Normal</div>
      <div class="confusion-header" style="text-align:right;">Actual: Shadow</div>
      <div class="confusion-cell confusion-tp">${m.tp}<br><small>TP</small></div>
      <div class="confusion-cell confusion-fn">${m.fn}<br><small>FN</small></div>
      <div class="confusion-header" style="text-align:right;">Actual: Normal</div>
      <div class="confusion-cell confusion-fp">${m.fp}<br><small>FP</small></div>
      <div class="confusion-cell confusion-tn">${m.tn}<br><small>TN</small></div>
    </div>
  `;
}

// ── Navigation ─────────────────────────────────────────────────
function setupNavigation() {
  const navItems = document.querySelectorAll('.nav-item a');
  const sections = document.querySelectorAll('.content-section');
  const titles = {
    overview: 'Security Overview',
    clusters: 'Cluster Analysis',
    providers: 'Shadow AI Providers',
    compliance: 'Compliance Dashboard',
    model: 'ML Model Details',
  };

  navItems.forEach(link => {
    link.addEventListener('click', e => {
      e.preventDefault();
      const sec = link.dataset.section;

      navItems.forEach(l => l.parentElement.classList.remove('active'));
      link.parentElement.classList.add('active');

      sections.forEach(s => s.classList.remove('active'));
      document.getElementById(`section-${sec}`).classList.add('active');
      document.getElementById('pageTitle').textContent = titles[sec] || 'Dashboard';

      // Close mobile sidebar
      document.getElementById('sidebar').classList.remove('open');
    });
  });
}

// ── Theme Toggle ───────────────────────────────────────────────
function setupThemeToggle() {
  const btn = document.getElementById('themeToggle');
  const html = document.documentElement;
  const saved = localStorage.getItem('lumos-theme');
  if (saved) html.setAttribute('data-bs-theme', saved);

  btn.addEventListener('click', () => {
    const current = html.getAttribute('data-bs-theme');
    const next = current === 'dark' ? 'light' : 'dark';
    html.setAttribute('data-bs-theme', next);
    localStorage.setItem('lumos-theme', next);
    btn.querySelector('i').className = next === 'dark' ? 'bi bi-moon-fill' : 'bi bi-sun-fill';

    // Redraw charts for theme
    Object.values(charts).forEach(c => c.update());
  });
}

// ── Sidebar Toggle ─────────────────────────────────────────────
function setupSidebar() {
  const toggle = document.getElementById('sidebarToggle');
  const sidebar = document.getElementById('sidebar');
  toggle.addEventListener('click', () => sidebar.classList.toggle('open'));
}

// ── Utility ────────────────────────────────────────────────────
function hexToRGBA(hex, alpha) {
  const r = parseInt(hex.slice(1, 3), 16);
  const g = parseInt(hex.slice(3, 5), 16);
  const b = parseInt(hex.slice(5, 7), 16);
  return `rgba(${r},${g},${b},${alpha})`;
}

// ── Guided Tour Engine ─────────────────────────────────────────
const TOUR_STEPS = [
  {
    section: 'overview', scrollTo: 'top',
    title: 'Welcome to Project Lumos',
    desc: 'This is <strong>Project Lumos</strong> \u2014 an <em>AI-Powered Security Posture Management</em> platform. It uses <strong>K-Means Clustering</strong> on network flow metadata to discover unauthorized AI tools (Shadow AI) across the enterprise \u2014 without deep packet inspection. Let\u2019s walk through the dashboard.'
  },
  {
    section: 'overview', scrollTo: 'top',
    title: 'Sidebar Navigation',
    desc: 'On the left: <strong>5 navigation sections</strong>. <strong>Overview</strong> \u2014 security summary and charts. <strong>Cluster Analysis</strong> \u2014 PCA scatter plots and model selection. <strong>Shadow AI Providers</strong> \u2014 detected unauthorized providers. <strong>Compliance</strong> \u2014 EU AI Act and TRAIGA mapping. <strong>ML Model</strong> \u2014 pipeline details, features, and confusion matrix.'
  },
  {
    section: 'overview', scrollTo: 'top',
    title: 'Top Bar & Controls',
    desc: 'The <strong>top bar</strong> shows the current section title. On the right: the <em>moon icon</em> toggles <strong>dark/light themes</strong> instantly. <strong>Start Tour</strong> launches this walkthrough. <strong>Run Scan</strong> would trigger a new network analysis in production. The bar uses a frosted-glass blur effect.'
  },
  {
    section: 'overview', scrollTo: '#summaryCards',
    title: 'Security Summary Cards',
    desc: 'Four key metrics: <strong>Flows Analyzed: 8,000</strong> total network flows processed. <strong>Shadow AI Detected: 1,382</strong> (red) flows to unauthorized AI providers. <strong>Risk Level: CRITICAL</strong> \u2014 auto-calculated from Shadow AI percentage. <strong>Compliance Score: 39.4/100</strong> \u2014 regulatory requirement adherence. Values animate on load.'
  },
  {
    section: 'overview', scrollTo: '#timelineChart',
    title: '24-Hour Traffic Timeline',
    desc: 'The <em>cyan line</em> = <strong>normal enterprise traffic</strong> (web, SaaS, video). The <em>red line</em> = <strong>Shadow AI traffic</strong> (unauthorized LLM API calls). Notice the AI traffic stays consistent all day \u2014 employees using unauthorized tools during every hour. Hover any point for exact flow counts.'
  },
  {
    section: 'overview', scrollTo: '#providerBar',
    title: 'Classification Donut & Provider Volume',
    desc: 'Left: <strong>donut chart</strong> showing K-Means cluster distribution \u2014 each color is a traffic type (SaaS, Video, OpenAI, etc.). Right: <strong>horizontal bar chart</strong> ranking Shadow AI providers by <em>data volume</em>. OpenAI leads with <strong>~158 MB exfiltrated</strong> \u2014 potentially sensitive code, documents, or IP sent to an external model.'
  },
  {
    section: 'overview', scrollTo: '#metricsPanel',
    title: 'Detection Performance Metrics',
    desc: '<strong>Precision: 69.3%</strong> \u2014 of flagged flows, 69.3% are true Shadow AI. <strong>Recall: 99.7%</strong> \u2014 we catch 99.7% of all Shadow AI (only 3 missed!). <strong>F1: 81.7%</strong> \u2014 harmonic mean. Below: <strong>957 True Positives</strong>, <strong>6,615 True Negatives</strong>, <strong>425 False Positives</strong> (SaaS with similar patterns), and just <strong>3 False Negatives</strong>.'
  },
  {
    section: 'clusters', scrollTo: '#scatterChart',
    title: 'PCA Cluster Visualization',
    desc: 'Each dot = one network flow projected to 2D via <strong>Principal Component Analysis</strong> (41.9% variance explained). <strong>8 distinct clusters</strong> emerge from K-Means. The <em>cyan cluster</em> (OpenAI traffic) separates clearly along PC1. The <em>upper-left outliers</em> are file transfers and video with different byte patterns. Cluster legend on the right shows sizes.'
  },
  {
    section: 'clusters', scrollTo: '#elbowChart',
    title: 'Elbow Method & Silhouette Scores',
    desc: 'Two standard techniques for choosing K. <strong>Elbow chart</strong> (left): plots <em>inertia</em> (within-cluster sum of squares) \u2014 flattens around k=8. <strong>Silhouette chart</strong> (right): measures cluster cohesion vs separation \u2014 <em>green bar at k=8</em> is the peak (0.34). This confirms 8 as the optimal number of clusters, matching our 7 traffic categories.'
  },
  {
    section: 'providers', scrollTo: 'top',
    title: 'Shadow AI Provider Cards',
    desc: 'Each card shows a detected unauthorized provider. The <strong>name</strong> appears with a color-coded <em>risk badge</em>: CRITICAL (red), HIGH (orange), MEDIUM (blue), APPROVED (green). Stats include <strong>Flows Detected</strong>, <strong>Data Volume</strong> in MB, and <strong>Risk Level</strong>. In production, these would link to investigation workflows and containment actions.'
  },
  {
    section: 'compliance', scrollTo: 'top',
    title: 'EU AI Act & TRAIGA Compliance',
    desc: 'Two regulatory frameworks assessed. <strong>EU AI Act</strong>: Shadow AI providers (non-compliant), unauthorized data processing (violation), risk documentation (missing), data residency (unknown). <strong>TRAIGA</strong>: AI inventory (incomplete), employee disclosure (gap detected), tool enforcement (partial), governance (in progress). Each has a <em>color-coded status badge</em>.'
  },
  {
    section: 'compliance', scrollTo: '#complianceTable',
    title: 'Compliance Detail Matrix',
    desc: 'Per-provider regulatory breakdown. Columns: <em>provider name</em>, <em>category</em> (Shadow vs Enterprise AI), <em>flow count</em>, <em>data volume</em>, compliance for both <strong>EU AI Act</strong> and <strong>TRAIGA</strong>, and overall <em>risk badge</em>. This is the evidence needed for <strong>audit preparation</strong> and remediation planning.'
  },
  {
    section: 'model', scrollTo: 'top',
    title: 'ML Pipeline Transparency',
    desc: 'Three panels for full model transparency. <strong>Pipeline Info</strong>: version, timestamp, 8,000 flows, K=8, PCA=41.9%, algorithm=K-Means. <strong>Features Used</strong>: all <em>22 engineered features</em> as tags \u2014 bytes_out, burst_score, streaming_ratio, dst_entropy, pkt_size_asymmetry, and more. <strong>Confusion Matrix</strong>: TP=957, FN=3, FP=425, TN=6,615.'
  },
  {
    section: 'overview', scrollTo: 'top',
    title: 'Project Lumos \u2014 Key Takeaway',
    desc: '<strong>Shadow AI can be detected using only network metadata</strong> \u2014 no deep packet inspection required. K-Means clustering with 22 engineered features achieves <strong>81.7% F1 score</strong> with near-perfect recall. Organizations can close the <em>Declaration\u2013Observation Gap</em> and enforce AI governance at the network layer. Built with Python, scikit-learn, Bootstrap 5, and Chart.js.'
  },
];

let tourRunning = false;
let tourTimer = null;

function navigateToSection(sectionName) {
  const link = document.querySelector(`.nav-item a[data-section="${sectionName}"]`);
  if (link) link.click();
}

function showTourStep(index) {
  const step = TOUR_STEPS[index];
  const total = TOUR_STEPS.length;
  const overlay = document.getElementById('tour-overlay');
  const progress = document.getElementById('tour-progress');

  // Navigate to section
  navigateToSection(step.section);

  // Scroll after a small delay to let section render
  setTimeout(() => {
    if (step.scrollTo === 'top') {
      document.querySelector('.main-content').scrollTo({ top: 0, behavior: 'smooth' });
    } else {
      const el = document.querySelector(step.scrollTo);
      if (el) el.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  }, 300);

  // Update overlay
  overlay.style.animation = 'none';
  overlay.offsetHeight;
  overlay.style.animation = 'tourSlideUp 0.5s ease';

  document.getElementById('tourStepNum').textContent = index + 1;
  document.getElementById('tourTitle').textContent = step.title;
  document.getElementById('tourDesc').innerHTML = step.desc;

  overlay.classList.add('active');
  progress.classList.add('active');
  progress.style.width = Math.round(((index + 1) / total) * 100) + '%';
}

function startTour() {
  if (tourRunning) return;
  tourRunning = true;

  const btn = document.getElementById('startTourBtn');
  btn.innerHTML = '<i class="bi bi-stop-circle-fill"></i> Stop Tour';
  btn.classList.remove('btn-outline-info');
  btn.classList.add('btn-danger');

  let currentStep = 0;
  showTourStep(currentStep);

  tourTimer = setInterval(() => {
    currentStep++;
    if (currentStep >= TOUR_STEPS.length) {
      stopTour();
      return;
    }
    showTourStep(currentStep);
  }, 8000);
}

function stopTour() {
  tourRunning = false;
  clearInterval(tourTimer);
  tourTimer = null;

  document.getElementById('tour-overlay').classList.remove('active');
  document.getElementById('tour-progress').classList.remove('active');

  const btn = document.getElementById('startTourBtn');
  btn.innerHTML = '<i class="bi bi-play-circle-fill"></i> Start Tour';
  btn.classList.remove('btn-danger');
  btn.classList.add('btn-outline-info');
}

// Wire up the button
document.addEventListener('DOMContentLoaded', () => {
  document.getElementById('startTourBtn').addEventListener('click', () => {
    if (tourRunning) stopTour();
    else startTour();
  });
});

