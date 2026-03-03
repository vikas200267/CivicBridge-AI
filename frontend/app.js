/* ============================================================
   CivicBridge AI — Frontend Application Logic
   JWT auth, API calls, SPA navigation, and UI interactions
   ============================================================ */

const API_BASE = 'http://localhost:8000';

// ─── State ─────────────────────────────────────────────
const state = {
  accessToken: null,
  refreshToken: null,
  userId: '',
  role: '',
  applications: [],
};

// ─── Utility: API Fetch ────────────────────────────────
async function api(path, options = {}) {
  const headers = {
    'Content-Type': 'application/json',
    ...(state.accessToken ? { Authorization: `Bearer ${state.accessToken}` } : {}),
    ...options.headers,
  };
  try {
    const res = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers,
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || `HTTP ${res.status}`);
    }
    return data;
  } catch (err) {
    if (err.message.includes('Failed to fetch')) {
      throw new Error('Cannot connect to server. Is the backend running on port 8000?');
    }
    throw err;
  }
}

// ─── Toast Notifications ───────────────────────────────
function showToast(message, type = 'info') {
  const container = document.getElementById('toastContainer');
  const icons = { success: '✅', error: '❌', info: 'ℹ️' };
  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;
  toast.innerHTML = `<span>${icons[type] || ''}</span> ${escapeHtml(message)}`;
  container.appendChild(toast);
  setTimeout(() => {
    toast.style.opacity = '0';
    toast.style.transform = 'translateX(100%)';
    toast.style.transition = 'all 0.3s ease';
    setTimeout(() => toast.remove(), 300);
  }, 4000);
}

function escapeHtml(str) {
  const div = document.createElement('div');
  div.textContent = str;
  return div.innerHTML;
}

// ─── Loading State Helper ──────────────────────────────
function setLoading(btnId, loading) {
  const btn = document.getElementById(btnId);
  if (!btn) return;
  if (loading) {
    btn.dataset.originalText = btn.textContent;
    btn.innerHTML = '<div class="spinner"></div> Loading...';
    btn.disabled = true;
    btn.style.opacity = '0.7';
  } else {
    btn.textContent = btn.dataset.originalText || 'Submit';
    btn.disabled = false;
    btn.style.opacity = '1';
  }
}

// ─── Authentication ────────────────────────────────────
function selectRole(el) {
  document.querySelectorAll('.role-option').forEach(o => o.classList.remove('active'));
  el.classList.add('active');
}

async function login() {
  const userId = document.getElementById('loginUserId').value.trim();
  const roleEl = document.querySelector('.role-option.active');
  const role = roleEl ? roleEl.dataset.role : 'citizen';

  if (!userId) {
    showToast('Please enter a User ID', 'error');
    return;
  }

  setLoading('loginBtn', true);
  try {
    const data = await api('/auth/token', {
      method: 'POST',
      body: JSON.stringify({ user_id: userId, role }),
    });

    state.accessToken = data.access_token;
    state.refreshToken = data.refresh_token;
    state.userId = userId;
    state.role = role;

    // Update UI
    document.getElementById('userName').textContent = userId;
    document.getElementById('userRoleBadge').textContent = role;
    document.getElementById('userAvatar').textContent = userId.charAt(0).toUpperCase();
    document.getElementById('welcomeName').textContent = userId;

    // Show/hide admin features
    const crisisNav = document.getElementById('crisisNavItem');
    if (role !== 'admin') {
      crisisNav.style.display = 'none';
    } else {
      crisisNav.style.display = '';
    }

    // Switch to dashboard
    document.getElementById('loginPage').classList.add('hidden');
    document.getElementById('dashboardPage').classList.remove('hidden');

    showToast(`Welcome, ${userId}! Signed in as ${role}`, 'success');
    loadDashboardData();
  } catch (err) {
    showToast(err.message, 'error');
  } finally {
    setLoading('loginBtn', false);
  }
}

function logout() {
  state.accessToken = null;
  state.refreshToken = null;
  state.userId = '';
  state.role = '';

  document.getElementById('loginPage').classList.remove('hidden');
  document.getElementById('dashboardPage').classList.add('hidden');
  showToast('Signed out successfully', 'info');
}

// ─── Navigation ────────────────────────────────────────
function navigate(page, btn) {
  // Hide all pages
  document.querySelectorAll('.page-section').forEach(s => s.classList.add('hidden'));
  // Show target
  const target = document.getElementById(`page-${page}`);
  if (target) {
    target.classList.remove('hidden');
    target.classList.remove('animate-slideUp');
    void target.offsetWidth; // force reflow
    target.classList.add('animate-slideUp');
  }
  // Update nav active state
  document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
  if (btn) btn.classList.add('active');

  // Close mobile sidebar
  document.getElementById('sidebar').classList.remove('open');
}

function toggleSidebar() {
  document.getElementById('sidebar').classList.toggle('open');
}

// ─── Dashboard ─────────────────────────────────────────
const SCHEMES = [
  {
    id: 'SCH001',
    name: 'National Merit Scholarship',
    category: 'scholarship',
    categoryColor: 'info',
    description: 'Scholarship for meritorious students from economically weaker sections. Covers tuition fees and provides monthly stipend.',
    criteria: ['Income < ₹2.5L', 'Age < 25', 'Education: 10th/12th/Graduate'],
    icon: '🎓',
  },
  {
    id: 'SCH002',
    name: 'Skill India Training',
    category: 'skill',
    categoryColor: 'purple',
    description: 'Free skill training for unemployed youth in rural areas. 3-month certified program with placement assistance.',
    criteria: ['Age: 18-35', 'Unemployed', 'Education: 8th/10th/12th'],
    icon: '🛠️',
  },
  {
    id: 'SCH003',
    name: 'Emergency Flood Relief',
    category: 'emergency',
    categoryColor: 'error',
    description: 'Immediate financial aid for families affected by floods in eligible states. Quick disbursement within 48 hours.',
    criteria: ['State: Assam/Bihar/Kerala/WB', 'Income < ₹5L'],
    icon: '🌊',
  },
];

function loadDashboardData() {
  const grid = document.getElementById('schemesGrid');
  grid.innerHTML = SCHEMES.map(s => `
    <div class="scheme-card glass-card" onclick="navigate('eligibility', document.querySelector('[data-page=eligibility]'))">
      <span class="badge badge-${s.categoryColor} scheme-category">${s.icon} ${s.category}</span>
      <h3>${escapeHtml(s.name)}</h3>
      <p>${escapeHtml(s.description)}</p>
      <div class="scheme-criteria">
        ${s.criteria.map(c => `<span class="criteria-tag">${escapeHtml(c)}</span>`).join('')}
      </div>
    </div>
  `).join('');
}

// ─── Eligibility Check ─────────────────────────────────
async function checkEligibility() {
  const profile = buildProfile('ageInput', 'incomeInput', 'educationInput', 'stateInput', 'employmentInput');
  const schemeId = document.getElementById('schemeSelect').value;

  if (!profile.age && !profile.income) {
    showToast('Please fill in at least age or income', 'error');
    return;
  }

  setLoading('checkEligBtn', true);
  try {
    const body = { user_profile: profile };
    if (schemeId) body.scheme_id = schemeId;
    const result = await api('/check-eligibility', {
      method: 'POST',
      body: JSON.stringify(body),
    });

    renderEligibilityResults(result, schemeId);
  } catch (err) {
    showToast(err.message, 'error');
  } finally {
    setLoading('checkEligBtn', false);
  }
}

function renderEligibilityResults(result, schemeId) {
  const container = document.getElementById('eligibilityResults');
  container.classList.remove('hidden');

  if (schemeId) {
    // Single scheme result
    const eligible = result.eligible;
    container.innerHTML = `
      <div class="result-card glass-card animate-slideUp">
        <div class="result-header">
          <span class="result-icon">${eligible ? '✅' : '❌'}</span>
          <div>
            <h3>${eligible ? 'You Are Eligible!' : 'Not Eligible Yet'}</h3>
            <p style="margin: 0;">${escapeHtml(result.scheme_name || '')}</p>
          </div>
          <span class="badge ${eligible ? 'badge-success' : 'badge-error'}" style="margin-left: auto;">
            ${eligible ? 'ELIGIBLE' : 'NOT ELIGIBLE'}
          </span>
        </div>
        ${result.explanation ? `
          <div class="alert alert-info" style="margin-bottom: 12px;">
            ${escapeHtml(result.explanation.summary || '')}
          </div>
        ` : ''}
        <ul class="result-list">
          ${(result.matched || []).map(m => `<li class="matched">✅ ${escapeHtml(m)} — criteria met</li>`).join('')}
          ${(result.missing || []).map(m => `<li class="missing">❌ ${escapeHtml(m)} — not met</li>`).join('')}
        </ul>
        ${result.explanation && result.explanation.actionable_steps ? `
          <div style="margin-top: 16px;">
            <h4 style="font-size: 0.9rem; margin-bottom: 8px; color: var(--text-secondary);">💡 Next Steps</h4>
            <ul class="key-points-list">
              ${result.explanation.actionable_steps.map(s => `<li>${escapeHtml(s)}</li>`).join('')}
            </ul>
          </div>
        ` : ''}
      </div>
    `;
    // Update stat
    document.getElementById('statEligible').textContent = eligible ? '✅' : '0';
  } else {
    // All schemes result
    const results = result.results || [];
    const eligibleCount = result.eligible_count || 0;
    document.getElementById('statEligible').textContent = eligibleCount;
    container.innerHTML = `
      <div style="margin-top: 20px;" class="animate-slideUp">
        <div class="alert ${eligibleCount > 0 ? 'alert-success' : 'alert-warning'}" style="margin-bottom: 16px;">
          You are eligible for <strong>${eligibleCount}</strong> out of <strong>${result.total_schemes}</strong> schemes
        </div>
        ${results.map(r => `
          <div class="result-card glass-card" style="margin-bottom: 12px;">
            <div class="result-header">
              <span class="result-icon">${r.eligible ? '✅' : '❌'}</span>
              <h3>${escapeHtml(r.scheme_name)}</h3>
              <span class="badge ${r.eligible ? 'badge-success' : 'badge-error'}" style="margin-left: auto;">
                ${r.eligible ? 'ELIGIBLE' : `${r.matched.length}/${r.matched.length + r.missing.length}`}
              </span>
            </div>
            <ul class="result-list">
              ${r.matched.map(m => `<li class="matched">✅ ${escapeHtml(m)}</li>`).join('')}
              ${r.missing.map(m => `<li class="missing">❌ ${escapeHtml(m)}</li>`).join('')}
            </ul>
          </div>
        `).join('')}
      </div>
    `;
  }
}

// ─── Opportunities ─────────────────────────────────────
async function findOpportunities() {
  const profile = buildProfile('oppAge', 'oppIncome', 'oppEducation', 'oppState', 'oppEmployment');

  setLoading('oppBtn', true);
  try {
    const result = await api('/suggest-opportunities', {
      method: 'POST',
      body: JSON.stringify({ user_profile: profile }),
    });
    renderOpportunities(result);
  } catch (err) {
    showToast(err.message, 'error');
  } finally {
    setLoading('oppBtn', false);
  }
}

function renderOpportunities(result) {
  const container = document.getElementById('opportunityResults');
  container.classList.remove('hidden');

  const eligible = result.eligible || [];
  const near = result.near_eligible || [];

  container.innerHTML = `
    <div class="animate-slideUp">
      ${eligible.length > 0 ? `
        <div class="opp-section">
          <h3>✅ Fully Eligible (${eligible.length})</h3>
          ${eligible.map(e => `
            <div class="glass-card" style="padding: 16px; margin-bottom: 10px;">
              <div class="flex justify-between items-center">
                <div>
                  <strong>${escapeHtml(e.scheme_name)}</strong>
                  <span class="badge badge-success" style="margin-left: 8px;">100% Match</span>
                </div>
              </div>
              <div class="gap-bar-container">
                <div class="gap-bar full" style="width: 100%;"></div>
              </div>
            </div>
          `).join('')}
        </div>
      ` : ''}

      ${near.length > 0 ? `
        <div class="opp-section">
          <h3>🔶 Near Eligible (${near.length})</h3>
          ${near.map(e => `
            <div class="glass-card" style="padding: 16px; margin-bottom: 10px;">
              <div class="flex justify-between items-center">
                <div>
                  <strong>${escapeHtml(e.scheme_name)}</strong>
                  <span class="badge badge-warning" style="margin-left: 8px;">${Math.round(e.gap_score * 100)}% Match</span>
                </div>
              </div>
              <div class="gap-bar-container">
                <div class="gap-bar near" style="width: ${e.gap_score * 100}%;"></div>
              </div>
              ${e.missing.length > 0 ? `
                <div style="margin-top: 8px; font-size: 0.8rem; color: var(--text-muted);">
                  Missing: ${e.missing.map(m => `<span class="criteria-tag" style="margin-left: 4px;">${escapeHtml(m)}</span>`).join('')}
                </div>
              ` : ''}
            </div>
          `).join('')}
        </div>
      ` : ''}

      ${eligible.length === 0 && near.length === 0 ? `
        <div class="empty-state glass-card" style="margin-top: 20px;">
          <div class="icon">📭</div>
          <h3>No matching schemes found</h3>
          <p>Try updating your profile details</p>
        </div>
      ` : ''}
    </div>
  `;
}

// ─── Application Submit ────────────────────────────────
async function submitApplication() {
  const schemeId = document.getElementById('applyScheme').value;
  const name = document.getElementById('applyName').value.trim();
  const phone = document.getElementById('applyPhone').value.trim();
  const consent = document.getElementById('consentCheck').checked;

  if (!consent) {
    showToast('You must provide consent before applying', 'error');
    return;
  }
  if (!name) {
    showToast('Please enter your full name', 'error');
    return;
  }

  setLoading('applyBtn', true);
  try {
    const result = await api('/apply', {
      method: 'POST',
      body: JSON.stringify({
        user_id: state.userId,
        scheme_id: schemeId,
        form_data: { name, phone },
        consent: true,
      }),
    });

    state.applications.push(result);
    document.getElementById('statApps').textContent = state.applications.length;

    const container = document.getElementById('applyResult');
    container.classList.remove('hidden');
    container.innerHTML = `
      <div class="alert alert-success animate-slideUp" style="margin-top: 16px;">
        <div>
          <strong>Application Submitted! 🎉</strong><br>
          <span style="font-size: 0.85rem;">Application ID: <code style="background: rgba(255,255,255,0.1); padding: 2px 8px; border-radius: 4px; font-family: var(--font-mono);">${escapeHtml(result.application_id)}</code></span><br>
          <span style="font-size: 0.8rem; color: var(--text-muted);">Status: ${escapeHtml(result.status)} • Save your ID to track your application</span>
        </div>
      </div>
    `;
    showToast('Application submitted successfully!', 'success');

    // Auto-fill tracker
    document.getElementById('trackerId').value = result.application_id;
  } catch (err) {
    showToast(err.message, 'error');
  } finally {
    setLoading('applyBtn', false);
  }
}

// ─── Application Tracker ───────────────────────────────
async function trackApplication() {
  const appId = document.getElementById('trackerId').value.trim();
  if (!appId) {
    showToast('Please enter an application ID', 'error');
    return;
  }

  setLoading('trackBtn', true);
  try {
    const result = await api(`/status/${encodeURIComponent(appId)}`);
    renderTracker(result);
  } catch (err) {
    showToast(err.message, 'error');
  } finally {
    setLoading('trackBtn', false);
  }
}

function renderTracker(app) {
  const container = document.getElementById('trackerResults');
  container.classList.remove('hidden');

  const statusColors = {
    draft: 'badge-info',
    submitted: 'badge-warning',
    under_review: 'badge-purple',
    approved: 'badge-success',
    rejected: 'badge-error',
    appealed: 'badge-warning',
  };

  const timeline = app.timeline || [];

  container.innerHTML = `
    <div class="glass-card animate-slideUp" style="padding: 24px; margin-top: 16px;">
      <div class="flex justify-between items-center" style="margin-bottom: 20px;">
        <div>
          <h3 style="margin-bottom: 4px;">Application Details</h3>
          <p style="font-size: 0.8rem; font-family: var(--font-mono); color: var(--text-muted);">${escapeHtml(app.application_id)}</p>
        </div>
        <span class="badge ${statusColors[app.status] || 'badge-info'}">${escapeHtml(app.status)}</span>
      </div>

      <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 20px;">
        <div>
          <div style="font-size: 0.75rem; color: var(--text-muted);">Scheme ID</div>
          <div style="font-weight: 600;">${escapeHtml(app.scheme_id)}</div>
        </div>
        <div>
          <div style="font-size: 0.75rem; color: var(--text-muted);">User ID</div>
          <div style="font-weight: 600;">${escapeHtml(app.user_id)}</div>
        </div>
        <div>
          <div style="font-size: 0.75rem; color: var(--text-muted);">Created</div>
          <div style="font-weight: 600;">${formatDate(app.created_at)}</div>
        </div>
      </div>

      <h4 style="margin-bottom: 12px; font-size: 0.9rem; color: var(--text-secondary);">📍 Timeline</h4>
      <div class="timeline">
        ${timeline.map((t, i) => `
          <div class="timeline-entry">
            <div class="timeline-dot ${i === timeline.length - 1 ? 'active' : ''}"></div>
            <div class="timeline-status">${escapeHtml(t.status)}</div>
            <div class="timeline-time">${formatDate(t.timestamp)}</div>
            ${t.notes ? `<div class="timeline-notes">${escapeHtml(t.notes)}</div>` : ''}
          </div>
        `).join('')}
      </div>
    </div>
  `;
}

// ─── Policy Translator ─────────────────────────────────
async function translatePolicy() {
  const policyText = document.getElementById('policyInput').value.trim();
  const lang = document.getElementById('langSelect').value;

  if (!policyText) {
    showToast('Please enter policy text to simplify', 'error');
    return;
  }

  setLoading('translateBtn', true);
  try {
    const result = await api('/translate', {
      method: 'POST',
      body: JSON.stringify({
        policy_text: policyText,
        target_language: lang,
      }),
    });

    const output = document.getElementById('translatedOutput');
    output.innerHTML = `
      <div class="animate-fadeIn">
        <p style="line-height: 1.8; margin-bottom: 16px;">${escapeHtml(result.simplified_text)}</p>
        ${result.key_points && result.key_points.length > 0 ? `
          <h4 style="font-size: 0.85rem; color: var(--text-muted); margin-bottom: 8px;">Key Points</h4>
          <ul class="key-points-list">
            ${result.key_points.map(p => `<li>${escapeHtml(p)}</li>`).join('')}
          </ul>
        ` : ''}
        <div style="margin-top: 12px;">
          <span class="badge badge-info">Reading Level: ${escapeHtml(result.reading_level || 'grade_3')}</span>
        </div>
      </div>
    `;
    showToast('Policy simplified!', 'success');
  } catch (err) {
    showToast(err.message, 'error');
  } finally {
    setLoading('translateBtn', false);
  }
}

// ─── Crisis Mode ───────────────────────────────────────
async function activateCrisis() {
  if (state.role !== 'admin') {
    showToast('Only admins can activate crisis mode', 'error');
    return;
  }

  const region = document.getElementById('crisisRegion').value;
  const crisisType = document.getElementById('crisisType').value;

  setLoading('crisisBtn', true);
  try {
    const result = await api('/activate-crisis', {
      method: 'POST',
      body: JSON.stringify({ region, crisis_type: crisisType }),
    });

    const container = document.getElementById('crisisResults');
    container.classList.remove('hidden');

    document.getElementById('crisisStatus').innerHTML = `
      <div class="crisis-active-banner animate-fadeIn">
        <span class="icon">🚨</span>
        <div>
          <strong>Crisis Mode Active</strong> — ${escapeHtml(crisisType)} in ${escapeHtml(region)}
        </div>
      </div>
    `;

    const schemes = result.priority_schemes || [];
    container.innerHTML = `
      <div class="animate-slideUp" style="margin-top: 16px;">
        <h3 style="margin-bottom: 12px;">🏥 Priority Schemes (${schemes.length})</h3>
        ${schemes.map(s => `
          <div class="glass-card" style="padding: 16px; margin-bottom: 8px;">
            <div class="flex justify-between items-center">
              <strong>${escapeHtml(s.name)}</strong>
              <span class="badge badge-error">${escapeHtml(s.category)}</span>
            </div>
          </div>
        `).join('')}
        ${schemes.length === 0 ? '<p style="color: var(--text-muted);">No priority schemes for this region</p>' : ''}
      </div>
    `;

    showToast(`Crisis mode activated for ${region}!`, 'success');
  } catch (err) {
    showToast(err.message, 'error');
  } finally {
    setLoading('crisisBtn', false);
  }
}

// ─── Helpers ───────────────────────────────────────────
function buildProfile(ageId, incomeId, eduId, stateId, empId) {
  const profile = {};
  const age = document.getElementById(ageId).value;
  const income = document.getElementById(incomeId).value;
  const edu = document.getElementById(eduId).value;
  const st = document.getElementById(stateId).value;
  const emp = document.getElementById(empId).value;
  if (age) profile.age = parseInt(age, 10);
  if (income) profile.income = parseFloat(income);
  if (edu) profile.education = edu;
  if (st) profile.state = st;
  if (emp) profile.employment = emp;
  return profile;
}

function formatDate(isoStr) {
  if (!isoStr) return '—';
  try {
    const d = new Date(isoStr);
    return d.toLocaleString('en-IN', {
      day: '2-digit', month: 'short', year: 'numeric',
      hour: '2-digit', minute: '2-digit',
    });
  } catch { return isoStr; }
}

// ─── Keyboard Shortcuts ────────────────────────────────
document.addEventListener('keydown', (e) => {
  if (e.key === 'Enter' && document.getElementById('loginPage').classList.contains('hidden') === false) {
    login();
  }
  if (e.key === 'Escape') {
    document.querySelector('.modal-overlay')?.remove();
  }
});
