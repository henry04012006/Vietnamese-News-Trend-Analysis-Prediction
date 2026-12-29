/* Vietnamese Burst New Detection — Latest Stitch Design + Real Parquet Data */

const SOURCE_COLORS = {
  'Thanh Niên': '#009FDB',
  'Tuổi Trẻ': '#B30910',
  'VietnamNet': '#273889',
  'VietNamNet': '#273889',
};

const SOURCE_LOGOS = {
  'Thanh Niên': { src: '/assets/logo-thanhnien.svg', h: 'h-3.5' },
  'Tuổi Trẻ': { src: '/assets/logo-tuoitre.svg', h: 'h-3.5' },
  'VietnamNet': { src: '/assets/logo-vietnamnet.png', h: 'h-4' },
  'VietNamNet': { src: '/assets/logo-vietnamnet.png', h: 'h-4' },
};

const I18N = {
  vi: {
    nav_overview: 'Tổng quan',
    nav_detail: 'Chi tiết sự kiện',
    nav_lifecycles: 'Hình thái vòng đời',
    nav_validation: 'Kiểm chứng',
    title_overview: 'Tổng quan Trend',
    title_detail: 'Giải phẫu Sự kiện',
    title_lifecycles: 'Hình thái Vòng đời',
    title_validation: 'Mô phỏng & Kiểm chứng',
    btn_export: 'Xuất CSV',
    branch_event: 'Sự kiện',
    branch_term: 'Từ khóa',
    opt_all_arch: 'Tất cả hình thái',
    chk_cross: 'Xác nhận chéo A↔B',
    search_ph: 'Tìm kiếm...',
    sec_stats: 'Chỉ số tổng quan',
    kpi_arch: 'Hình thái',
    kpi_valid: 'Ngày hợp lệ',
    kpi_cross: 'Xác nhận chéo Top-100',
    filtered_suffix: 'đang lọc',
    masked_suffix: 'ngày bị che',
    rows_suffix: 'kết quả',
    empty_catalog: 'Không có kết quả.',
    yes: 'Có',
    chart_corpus_pre: 'Lưu lượng bài',
    chart_corpus_post: '& Mật độ Trend / tháng',
    plot_n_avg: 'N(t) TB 14 ngày',
    plot_trend_mo: 'Trend / tháng',
    plot_masked: 'Ngày che M(t)=0',
    plot_art_day: 'Bài / ngày',
    sec_catalog: 'Danh mục Trend',
    col_name: 'Tên sự kiện / thực thể',
    col_onset: 'Bắt đầu',
    col_peak: 'Đỉnh',
    col_articles: 'Số bài',
    col_sources: 'Nguồn',
    chart_ev_vol: 'Diễn biến',
    chart_ev_src: 'Phân rã theo nguồn báo',
    sec_articles: 'Số bài báo gốc',
    tab_art_burst: 'Thuộc Burst',
    tab_art_all: 'Toàn bộ sự kiện',
    unit_day: 'ngày',
    unit_article: 'bài',
    unit_source: 'báo',
    empty_articles: 'Không có bài báo mẫu.',
    chart_lc_pre: 'Centroid hình thái vòng đời',
    plot_tau: 'τ (ngày so với đỉnh)',
    plot_l2: 'Cường độ chuẩn hóa L2',
    sec_profiles: 'Đặc trưng cụm',
    col_arch: 'Hình thái',
    col_num_trends: 'Số Trend',
    col_share: 'Tỷ trọng',
    col_dur: 'Độ dài TB',
    col_avg_weight: 'Weight TB',
    sec_ksel: 'Chọn số cụm',
    lbl_replay_date: 'Ngày phát lại',
    alert_unit: 'cảnh báo',
    sec_alerts: 'Cảnh báo bùng phát trực tuyến',
    empty_alerts: 'Không có cảnh báo trực tuyến trong ngày này.',
    col_event: 'Sự kiện',
    chart_quarterly: 'Trend theo quý (2023Q1 – 2026Q4)',
    chart_sens: 'Độ bền tham số (Top-100 Overlap %)',
    sec_latency: 'Độ trễ Online',
    lbl_status: 'Trạng thái',
    lbl_awaiting: 'Chờ nhãn',
    lbl_total_samples: 'Tổng mẫu',
    lbl_labeled: 'Đã gán',
    lbl_on_before_peak: '≤ Đỉnh',
    lbl_zero_lag: 'Zero-lag',
    lbl_lead_avg: 'Lead TB',
    lead_unit: 'ngày',
    plot_events: 'Sự kiện',
    plot_per_1k: '/ 1k bài',
  },
  en: {
    nav_overview: 'Overview',
    nav_detail: 'Event Detail',
    nav_lifecycles: 'Lifecycles',
    nav_validation: 'Validation',
    title_overview: 'Trend Overview',
    title_detail: 'Event Anatomy',
    title_lifecycles: 'Lifecycle Archetypes',
    title_validation: 'Replay & Validation',
    btn_export: 'Export CSV',
    branch_event: 'Events',
    branch_term: 'Terms',
    opt_all_arch: 'All archetypes',
    chk_cross: 'Cross-confirmed A↔B',
    search_ph: 'Search...',
    sec_stats: 'Overview Metrics',
    kpi_arch: 'Archetypes',
    kpi_valid: 'Valid Days',
    kpi_cross: 'Top-100 Cross-Confirmed',
    filtered_suffix: 'filtered',
    masked_suffix: 'masked',
    rows_suffix: 'results',
    empty_catalog: 'No matching results.',
    yes: 'Yes',
    chart_corpus_pre: 'Article Volume',
    chart_corpus_post: '& Monthly Trend Density',
    plot_n_avg: 'N(t) 14d avg',
    plot_trend_mo: 'Trends / month',
    plot_masked: 'Masked M(t)=0',
    plot_art_day: 'Articles / day',
    sec_catalog: 'Trend Catalog',
    col_name: 'Event / Term',
    col_onset: 'Onset',
    col_peak: 'Peak',
    col_articles: 'Articles',
    col_sources: 'Sources',
    chart_ev_vol: 'Series',
    chart_ev_src: 'Source Breakdown',
    sec_articles: 'Source Articles',
    tab_art_burst: 'In Burst',
    tab_art_all: 'Full Event',
    unit_day: 'days',
    unit_article: 'articles',
    unit_source: 'sources',
    empty_articles: 'No sample articles.',
    chart_lc_pre: 'Lifecycle Centroids',
    plot_tau: 'τ (days from peak)',
    plot_l2: 'L2-Normalized Intensity',
    sec_profiles: 'Cluster Profiles',
    col_arch: 'Archetype',
    col_num_trends: 'Trends',
    col_share: 'Share',
    col_dur: 'Avg Days',
    col_avg_weight: 'Avg Weight',
    sec_ksel: 'Cluster Selection',
    lbl_replay_date: 'As-of Date',
    alert_unit: 'alerts',
    sec_alerts: 'Online Burst Alerts',
    empty_alerts: 'No online burst alerts on this date.',
    col_event: 'Event',
    chart_quarterly: 'Quarterly Trends (2023Q1 – 2026Q4)',
    chart_sens: 'Parameter Robustness (Top-100 Overlap %)',
    sec_latency: 'Online Latency',
    lbl_status: 'Status',
    lbl_awaiting: 'Pending',
    lbl_total_samples: 'Samples',
    lbl_labeled: 'Labeled',
    lbl_on_before_peak: '≤ Peak',
    lbl_zero_lag: 'Zero-lag',
    lbl_lead_avg: 'Avg Lead',
    lead_unit: 'd',
    plot_events: 'Events',
    plot_per_1k: '/ 1k art.',
  },
};

const PLOT_CFG = { responsive: true, displayModeBar: false };
const BASE_FONT = { family: 'Hanken Grotesk, sans-serif', color: '#1e293b', size: 12 };

const state = {
  lang: 'vi',
  tab: 'overview',
  branch: 'event',
  archetype: '',
  archetypeOptions: [],
  offset: 0,
  limit: 50,
  totalRows: 0,
  selectedEventId: null,
  selectedTrendId: null,
  articleScope: 'burst',
  lifecyclesLoaded: false,
  archetypesPopulated: false,
  cache: {
    overview: null,
    event: null,
    lifecycles: null,
    validation: null,
  },
  dirty: {
    overview: false,
    'event-detail': false,
    lifecycles: false,
    validation: false,
  },
};

function t(key) {
  return (I18N[state.lang] || I18N.vi)[key] || key;
}

function fmtArch(name) {
  if (!name) return '—';
  const s = String(name);
  if (state.lang === 'en') {
    const idx = s.indexOf('(');
    return idx > 0 ? s.slice(0, idx).trim() : s;
  }
  return s;
}

function fmtInt(n) {
  if (n === null || n === undefined || Number.isNaN(n)) return '—';
  return Number(n).toLocaleString('en-US');
}

function fmtFloat(n, d = 1) {
  if (n === null || n === undefined || Number.isNaN(n)) return '—';
  return Number(n).toFixed(d);
}

function esc(s) {
  return String(s ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');
}

function renderMath() {
  if (!window.katex) return;
  document.querySelectorAll('.math[data-tex]').forEach((el) => {
    try {
      window.katex.render(el.dataset.tex, el, { throwOnError: false });
    } catch (_) {
      el.textContent = el.dataset.tex;
    }
  });
}

function skel(w, h = '16px', inline = false) {
  return `<span class="skeleton ${inline ? 'skeleton-inline' : ''}" style="width:${w};height:${h};"></span>`;
}

function renderPlot(id, traces, layout) {
  const el = document.getElementById(id);
  if (el) {
    el.querySelectorAll('.skeleton').forEach((n) => n.remove());
  }
  Plotly.newPlot(id, traces, layout, PLOT_CFG);
}

function applyLang(lang) {
  state.lang = lang;
  document.documentElement.lang = lang;
  const dict = I18N[lang] || I18N.vi;
  document.querySelectorAll('[data-i18n]').forEach((el) => {
    const k = el.dataset.i18n;
    if (dict[k]) el.textContent = dict[k];
  });
  document.querySelectorAll('[data-i18n-ph]').forEach((el) => {
    const k = el.dataset.i18nPh;
    if (dict[k]) el.placeholder = dict[k];
  });
  document.querySelectorAll('.lang-btn').forEach((b) => {
    const active = b.dataset.lang === lang;
    b.className = active
      ? 'lang-btn px-2.5 py-0.5 rounded-sm bg-primary text-white font-label text-[12px] font-semibold cursor-pointer transition-colors'
      : 'lang-btn px-2.5 py-0.5 rounded-sm bg-transparent text-on-surface-body hover:text-on-surface font-label text-[12px] font-medium cursor-pointer transition-colors';
  });
  if (state.archetypesPopulated) renderArchetypeMenu();
  state.dirty = {
    overview: true,
    'event-detail': true,
    lifecycles: true,
    validation: true,
  };
  if (state.tab === 'overview' && state.cache.overview) {
    renderOverview(state.cache.overview);
    state.dirty.overview = false;
  } else if (state.tab === 'event-detail' && state.cache.event) {
    renderEventDetail(state.cache.event);
    state.dirty['event-detail'] = false;
  } else if (state.tab === 'lifecycles' && state.cache.lifecycles) {
    renderLifecycles(state.cache.lifecycles);
    state.dirty.lifecycles = false;
  } else if (state.tab === 'validation' && state.cache.validation) {
    renderValidation(state.cache.validation);
    state.dirty.validation = false;
  }
}

function renderArchetypeMenu() {
  const menu = document.getElementById('archetypeMenu');
  const labelEl = document.getElementById('archetypeLabel');
  if (!menu || !labelEl) return;
  const allText = t('opt_all_arch');
  labelEl.textContent = state.archetype ? fmtArch(state.archetype) : allText;

  const opts = [{ value: '', label: allText }].concat(
    (state.archetypeOptions || []).map((a) => ({ value: a, label: fmtArch(a) }))
  );

  menu.innerHTML = opts
    .map((opt) => {
      const selected = opt.value === state.archetype;
      return `
        <button type="button" role="option" aria-selected="${selected}" data-val="${esc(opt.value)}"
          class="w-full text-left px-3 py-2 text-[13px] font-body flex items-center justify-between gap-2 transition-colors cursor-pointer ${
            selected
              ? 'bg-primary/5 text-primary font-semibold'
              : 'text-on-surface-body hover:bg-surface-container-low hover:text-on-surface'
          }">
          <span class="truncate">${esc(opt.label)}</span>
          ${selected ? '<span class="material-symbols-outlined text-[16px] text-primary shrink-0">check</span>' : ''}
        </button>
      `;
    })
    .join('');

  menu.querySelectorAll('button[role="option"]').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.archetype = btn.dataset.val;
      renderArchetypeMenu();
      closeArchetypeMenu();
      state.offset = 0;
      loadOverview();
    });
  });
}

function closeArchetypeMenu() {
  const menu = document.getElementById('archetypeMenu');
  const trigger = document.getElementById('archetypeTrigger');
  const chev = document.getElementById('archetypeChevron');
  if (menu) menu.classList.add('hidden');
  if (trigger) trigger.setAttribute('aria-expanded', 'false');
  if (chev) chev.style.transform = '';
}

function switchTab(tab) {
  state.tab = tab;
  document.querySelectorAll('.nav-tab').forEach((btn) => {
    const active = btn.dataset.tab === tab;
    btn.classList.toggle('border-primary', active);
    btn.classList.toggle('text-primary', active);
    btn.classList.toggle('border-transparent', !active);
    btn.classList.toggle('text-on-surface-variant', !active);
  });
  document.querySelectorAll('.sticky-view-bar').forEach((el) => {
    el.classList.toggle('hidden', el.id !== `stickyBar-${tab}`);
  });
  document.querySelectorAll('.view-panel').forEach((el) => {
    el.classList.toggle('hidden', el.id !== `panel-${tab}`);
  });

  if (tab === 'overview') {
    if (state.dirty.overview && state.cache.overview) {
      renderOverview(state.cache.overview);
      state.dirty.overview = false;
    } else {
      window.dispatchEvent(new Event('resize'));
    }
  } else if (tab === 'event-detail') {
    if (state.dirty['event-detail'] && state.cache.event && state.selectedEventId) {
      renderEventDetail(state.cache.event);
      state.dirty['event-detail'] = false;
    } else {
      ensureEventsAndLoad(state.selectedEventId, state.selectedTrendId);
    }
  } else if (tab === 'lifecycles') {
    if (state.dirty.lifecycles && state.cache.lifecycles) {
      renderLifecycles(state.cache.lifecycles);
      state.dirty.lifecycles = false;
    } else {
      loadLifecycles();
    }
  } else if (tab === 'validation') {
    if (state.dirty.validation && state.cache.validation) {
      renderValidation(state.cache.validation);
      state.dirty.validation = false;
    } else {
      loadValidation();
    }
  }
  window.scrollTo({ top: 0, behavior: 'instant' });
}

function showOverviewSkeleton() {
  ['kpiEventTotal', 'kpiTermTotal', 'kpiSelectedK', 'kpiValidDays', 'kpiCrossConf'].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.innerHTML = skel('78px', '28px', true);
  });
  const ch = document.getElementById('chartCorpus');
  if (ch && !ch.data) ch.innerHTML = '<div class="skeleton skeleton-chart"></div>';
  const tb = document.getElementById('catalogTbody');
  if (tb && tb.children.length === 0) {
    tb.innerHTML = Array.from({ length: 8 })
      .map(
        () =>
          `<tr><td class="px-4 py-3">${skel('74px', '14px')}</td><td class="px-4 py-3">${skel('85%', '14px')}</td><td class="px-4 py-3">${skel('76px', '14px')}</td><td class="px-4 py-3">${skel('76px', '14px')}</td><td class="px-4 py-3 text-right">${skel('38px', '14px', true)}</td><td class="px-4 py-3 text-right">${skel('52px', '14px', true)}</td><td class="px-4 py-3 text-right">${skel('40px', '14px', true)}</td><td class="px-4 py-3">${skel('48px', '14px')}</td><td class="px-4 py-3">${skel('28px', '14px')}</td></tr>`
      )
      .join('');
  }
}

function showEventDetailSkeleton() {
  document.getElementById('evIdChip').innerHTML = skel('64px', '14px', true);
  document.getElementById('evTitle').innerHTML = skel('320px', '20px', true);
  ['evPeriod', 'evTotalArts', 'evWeight', 'evLift', 'evSources'].forEach((id) => {
    document.getElementById(id).innerHTML = skel('72px', '14px', true);
  });
  document.getElementById('evArticlesCount').innerHTML = skel('96px', '26px', true);
  document.getElementById('evArticlesList').innerHTML = Array.from({ length: 6 })
    .map(
      () =>
        `<div class="px-4 py-3 space-y-2"><div class="flex justify-between">${skel('76px', '12px')}${skel('68px', '12px')}</div>${skel('92%', '14px')}${skel('65%', '12px')}</div>`
    )
    .join('');
  ['chartEventVolume', 'chartEventSurprise', 'chartEventSources'].forEach((id) => {
    const el = document.getElementById(id);
    if (el && !el.data) el.innerHTML = '<div class="skeleton skeleton-chart"></div>';
  });
}

function showLifecyclesSkeleton() {
  const ch = document.getElementById('chartCentroids');
  if (ch && !ch.data) ch.innerHTML = '<div class="skeleton skeleton-chart"></div>';
  const tb1 = document.getElementById('lcProfilesTbody');
  if (tb1 && tb1.children.length === 0) {
    tb1.innerHTML = Array.from({ length: 4 })
      .map(() => `<tr><td class="px-4 py-3">${skel('32px', '14px')}</td><td class="px-4 py-3">${skel('75%', '14px')}</td><td class="px-4 py-3 text-right">${skel('36px', '14px', true)}</td><td class="px-4 py-3 text-right">${skel('40px', '14px', true)}</td><td class="px-4 py-3 text-right">${skel('40px', '14px', true)}</td><td class="px-4 py-3 text-right">${skel('48px', '14px', true)}</td></tr>`)
      .join('');
  }
}

function showValidationSkeleton() {
  const tb = document.getElementById('valAlertsTbody');
  if (tb && tb.children.length === 0) {
    tb.innerHTML = Array.from({ length: 3 })
      .map(() => `<tr><td class="px-4 py-3">${skel('68px', '14px')}</td><td class="px-4 py-3">${skel('80%', '14px')}</td><td class="px-4 py-3 text-right">${skel('36px', '14px', true)}</td><td class="px-4 py-3 text-right">${skel('38px', '14px', true)}</td><td class="px-4 py-3 text-right">${skel('38px', '14px', true)}</td><td class="px-4 py-3 text-right">${skel('38px', '14px', true)}</td><td class="px-4 py-3">${skel('32px', '14px')}</td><td class="px-4 py-3">${skel('110px', '14px')}</td></tr>`)
      .join('');
  }
  ['chartQuarterly', 'chartSensitivity'].forEach((id) => {
    const el = document.getElementById(id);
    if (el && !el.data) el.innerHTML = '<div class="skeleton skeleton-chart"></div>';
  });
}

function getOverviewParams(includePaging = true) {
  const params = new URLSearchParams();
  params.set('branch', state.branch);
  const ds = document.getElementById('filterStart').value;
  const de = document.getElementById('filterEnd').value;
  const arch = state.archetype;
  const conf = document.getElementById('filterConfirmed').checked;
  const q = document.getElementById('filterQuery').value.trim();

  if (ds) params.set('date_start', ds);
  if (de) params.set('date_end', de);
  if (state.branch === 'event' && arch) params.set('archetypes', arch);
  if (conf) params.set('confirmed_only', '1');
  if (q) params.set('query', q);
  if (includePaging) {
    params.set('limit', String(state.limit));
    params.set('offset', String(state.offset));
  }
  return params;
}

async function loadOverview() {
  showOverviewSkeleton();
  const params = getOverviewParams(true);
  const res = await fetch(`/api/overview?${params.toString()}`);
  const data = await res.json();
  state.cache.overview = data;

  if (!state.archetypesPopulated && data.archetype_options) {
    state.archetypeOptions = data.archetype_options;
    state.archetypesPopulated = true;
    renderArchetypeMenu();
  }
  renderOverview(data);
}

function renderOverview(data) {
  const archBtn = document.getElementById('archetypeTrigger');
  if (archBtn) {
    archBtn.disabled = state.branch !== 'event';
    if (state.branch !== 'event') closeArchetypeMenu();
  }

  const k = data.kpis;
  document.getElementById('kpiEventTotal').textContent = fmtInt(k.event_trends);
  document.getElementById('kpiFilteredSub').textContent = `${fmtInt(k.filtered_count)} ${t('filtered_suffix')}`;
  document.getElementById('kpiTermTotal').textContent = fmtInt(k.term_bursts);
  document.getElementById('kpiCrossConf').textContent = `${fmtFloat(k.top100_confirmed_pct, 1)}%`;
  document.getElementById('kpiSelectedK').textContent = `K = ${k.selected_k}`;
  document.getElementById('kpiValidDays').textContent = fmtInt(k.valid_days);
  document.getElementById('kpiMaskedSub').textContent = `${fmtInt(k.masked_days)} ${t('masked_suffix')}`;

  const c = data.corpus_ts;
  const m = data.monthly_trends;
  const traces = [
    {
      x: c.dates,
      y: c.roll14,
      name: t('plot_n_avg'),
      type: 'scatter',
      mode: 'lines',
      line: { color: '#0f172a', width: 2 },
      yaxis: 'y',
    },
    {
      x: m.months,
      y: m.counts,
      name: t('plot_trend_mo'),
      type: 'bar',
      marker: { color: 'rgba(13, 148, 136, 0.28)', line: { color: 'rgba(13, 148, 136, 0.5)', width: 1 } },
      yaxis: 'y2',
    },
  ];
  if (c.masked_dates && c.masked_dates.length > 0) {
    traces.push({
      x: c.masked_dates,
      y: c.masked_totals,
      name: t('plot_masked'),
      type: 'scatter',
      mode: 'markers',
      marker: { color: '#9D1D1F', size: 7, symbol: 'x' },
      yaxis: 'y',
    });
  }

  renderPlot('chartCorpus', traces, {
    font: BASE_FONT,
    paper_bgcolor: 'transparent',
    plot_bgcolor: 'transparent',
    margin: { l: 52, r: 46, t: 28, b: 32 },
    hovermode: 'x unified',
    legend: { orientation: 'h', x: 0, y: 1.15, font: { size: 11.5 } },
    xaxis: { gridcolor: '#f1f5f9', linecolor: '#e2e8f0' },
    yaxis: { title: t('plot_art_day'), gridcolor: '#f1f5f9', zeroline: false },
    yaxis2: { title: t('plot_trend_mo'), overlaying: 'y', side: 'right', showgrid: false, zeroline: false },
  });

  state.totalRows = data.total_rows;
  document.getElementById('catalogCountLabel').textContent = `${fmtInt(data.total_rows)} ${t('rows_suffix')}`;
  const totalPages = Math.max(1, Math.ceil(data.total_rows / state.limit));
  const curPage = Math.floor(state.offset / state.limit) + 1;
  document.getElementById('pagerInfo').textContent = `${curPage} / ${totalPages}`;
  document.getElementById('btnPrevPage').disabled = state.offset <= 0;
  document.getElementById('btnNextPage').disabled = state.offset + state.limit >= data.total_rows;

  const tbody = document.getElementById('catalogTbody');
  if (!data.rows.length) {
    tbody.innerHTML = `<tr><td colspan="9" class="px-4 py-8 text-center text-on-surface-variant">${esc(t('empty_catalog'))}</td></tr>`;
    return;
  }

  tbody.innerHTML = data.rows
    .map((r, i) => {
      const isEv = r.branch === 'event';
      const nSrc = Number(r.n_sources || 0);
      const dots = [
        '<span class="src-dot" style="background:#009FDB"></span>',
        '<span class="src-dot" style="background:#B30910"></span>',
        '<span class="src-dot" style="background:#273889"></span>',
      ]
        .slice(0, Math.min(3, Math.max(0, nSrc)))
        .join('');
      const zebra = i % 2 === 1 ? 'bg-surface/60' : 'bg-surface-container-lowest';
      const confBadge = r.cross_branch_confirmed
        ? `<span class="inline-block px-2 py-0.5 rounded text-[11.5px] font-semibold text-emerald-700 bg-emerald-50">${esc(t('yes'))}</span>`
        : '<span class="text-on-surface-variant">—</span>';
      return `
        <tr class="${zebra} ${isEv ? 'clickable-row' : ''} transition-colors" data-eid="${esc(r.object_id)}" data-tid="${esc(r.trend_id)}">
          <td class="px-4 py-2.5"><span class="font-id text-[12px] text-on-surface-variant">${esc(r.trend_id)}</span></td>
          <td class="px-4 py-2.5 font-medium text-on-surface max-w-[420px]">${esc(r.name)}</td>
          <td class="px-4 py-2.5 tabular-nums text-on-surface-variant whitespace-nowrap">${esc(r.onset_date)}</td>
          <td class="px-4 py-2.5 tabular-nums text-on-surface-variant whitespace-nowrap">${esc(r.peak_date)}</td>
          <td class="px-4 py-2.5 text-right tabular-nums">${fmtInt(r.total_burst_articles)}</td>
          <td class="px-4 py-2.5 text-right tabular-nums font-semibold">${fmtFloat(r.burst_weight, 2)}</td>
          <td class="px-4 py-2.5 text-right tabular-nums">${fmtFloat(r.max_surprise_score, 1)}</td>
          <td class="px-4 py-2.5 whitespace-nowrap"><span class="inline-flex items-center gap-1">${dots} <span class="text-[12px] text-on-surface-variant tabular-nums ml-1">${nSrc}/3</span></span></td>
          <td class="px-4 py-2.5">${confBadge}</td>
        </tr>
      `;
    })
    .join('');

  tbody.querySelectorAll('tr.clickable-row').forEach((tr) => {
    tr.addEventListener('click', () => {
      state.selectedEventId = tr.dataset.eid;
      state.selectedTrendId = tr.dataset.tid;
      switchTab('event-detail');
    });
  });
}

async function ensureEventsAndLoad(eventId = null, trendId = null) {
  showEventDetailSkeleton();
  if (!eventId) {
    const res = await fetch('/api/events/list?limit=1');
    const data = await res.json();
    if (data.events && data.events.length > 0) {
      eventId = data.events[0].object_id;
      trendId = data.events[0].trend_id;
    }
  }
  if (eventId) {
    state.selectedEventId = eventId;
    state.selectedTrendId = trendId;
    await loadEventDetail(eventId, trendId);
  }
}

async function loadEventDetail(eventId, trendId = null) {
  showEventDetailSkeleton();
  const url = trendId
    ? `/api/events/${encodeURIComponent(eventId)}?trend_id=${encodeURIComponent(trendId)}`
    : `/api/events/${encodeURIComponent(eventId)}`;
  const res = await fetch(url);
  if (!res.ok) return;
  const data = await res.json();
  state.cache.event = data;
  renderEventDetail(data);
}

function renderEventDetail(data) {
  const m = data.meta;
  const eventId = m.object_id;

  document.getElementById('evIdChip').textContent = `${m.trend_id}`;
  document.getElementById('evTitle').textContent = m.name || eventId;
  document.getElementById('evPeriod').textContent = `${m.onset_date} → ${m.end_date} (${fmtInt(m.duration_days)} ${t('unit_day')})`;
  document.getElementById('evTotalArts').textContent = `${fmtInt(m.total_burst_articles)} ${t('unit_article')}`;
  document.getElementById('evWeight').textContent = `W = ${fmtFloat(m.burst_weight, 1)}`;
  document.getElementById('evLift').textContent = `${fmtFloat(m.max_lift_ratio, 1)}×`;
  document.getElementById('evSources').textContent = `${fmtInt(m.n_sources)}/3 ${t('unit_source')}`;
  document.getElementById('evConfirm').textContent = m.cross_branch_confirmed ? 'A↔B' : '—';
  document.getElementById('evArchetype').textContent = fmtArch(m.archetype_name);

  const linksBar = document.getElementById('evLinksBar');
  if (m.confirmed_links && String(m.confirmed_links).trim()) {
    const chips = String(m.confirmed_links)
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean)
      .map((s) => `<span class="px-2 py-0.5 rounded bg-surface-container-low border border-border text-[12px] text-on-surface-body">${esc(s)}</span>`)
      .join('');
    linksBar.innerHTML = `<span class="font-label text-micro-label uppercase text-on-surface-variant">A↔B</span>${chips}`;
    linksBar.classList.remove('hidden');
  } else {
    linksBar.classList.add('hidden');
  }

  const s = data.series;
  const barColors = s.is_burst_day.map((b) => (b ? '#9D1D1F' : '#cbd5e1'));
  renderPlot(
    'chartEventVolume',
    [
      { x: s.dates, y: s.article_count, type: 'bar', name: 'y_e(t)', marker: { color: barColors } },
      { x: s.dates, y: s.expected_baseline, type: 'scatter', mode: 'lines', name: 'λ̂_e(t)', line: { color: '#0f172a', width: 2.2, dash: 'dash' } },
    ],
    {
      font: BASE_FONT,
      paper_bgcolor: 'transparent',
      plot_bgcolor: 'transparent',
      margin: { l: 48, r: 16, t: 28, b: 32 },
      hovermode: 'x unified',
      legend: { orientation: 'h', x: 0, y: 1.15, font: { size: 11.5 } },
      xaxis: { gridcolor: '#f1f5f9', linecolor: '#e2e8f0' },
      yaxis: { title: t('plot_art_day'), gridcolor: '#f1f5f9', zeroline: false },
      shapes: [
        { type: 'rect', xref: 'x', yref: 'paper', x0: m.onset_date, x1: m.end_date, y0: 0, y1: 1, fillcolor: '#fef3c7', opacity: 0.45, line: { width: 0 }, layer: 'below' },
      ],
    }
  );

  renderPlot(
    'chartEventSurprise',
    [{ x: s.dates, y: s.poisson_surprise, type: 'scatter', mode: 'lines+markers', name: 'S_Pois(e,t)', line: { color: '#273889', width: 2 }, marker: { size: 4 } }],
    {
      font: BASE_FONT,
      paper_bgcolor: 'transparent',
      plot_bgcolor: 'transparent',
      margin: { l: 48, r: 16, t: 14, b: 32 },
      hovermode: 'x unified',
      xaxis: { gridcolor: '#f1f5f9', linecolor: '#e2e8f0' },
      yaxis: { title: '-log10(p)', gridcolor: '#f1f5f9', zeroline: false },
      shapes: [{ type: 'line', xref: 'paper', yref: 'y', x0: 0, x1: 1, y0: 3.0, y1: 3.0, line: { color: '#9D1D1F', width: 1.5, dash: 'dot' } }],
      annotations: [{ xref: 'paper', yref: 'y', x: 0.99, y: 3.0, text: 'S = 3.0', showarrow: false, xanchor: 'right', yanchor: 'bottom', font: { size: 11, color: '#9D1D1F' } }],
    }
  );

  const sd = data.source_daily || [];
  const srcOrder = ['Thanh Niên', 'Tuổi Trẻ', 'VietnamNet'];
  renderPlot(
    'chartEventSources',
    srcOrder.map((srcName) => {
      const pts = sd.filter((r) => r.source === srcName);
      return { x: pts.map((p) => p.date), y: pts.map((p) => p.articles), type: 'bar', name: srcName, marker: { color: SOURCE_COLORS[srcName] } };
    }),
    {
      font: BASE_FONT,
      barmode: 'stack',
      paper_bgcolor: 'transparent',
      plot_bgcolor: 'transparent',
      margin: { l: 48, r: 16, t: 10, b: 32 },
      showlegend: false,
      hovermode: 'x unified',
      xaxis: { gridcolor: '#f1f5f9', linecolor: '#e2e8f0' },
      yaxis: { title: t('col_articles'), gridcolor: '#f1f5f9', zeroline: false },
    }
  );

  renderEventArticles(data);
}

function renderEventArticles(data) {
  if (!data) return;
  const m = data.meta || {};
  const scope = state.articleScope === 'all' ? 'all' : 'burst';

  document.querySelectorAll('.art-scope-tab').forEach((btn) => {
    const active = btn.dataset.artScope === scope;
    btn.setAttribute('aria-selected', String(active));
    btn.className = active
      ? 'art-scope-tab px-4 py-2.5 text-[13px] font-semibold border-b-2 border-primary text-primary bg-surface-container-lowest transition-colors cursor-pointer'
      : 'art-scope-tab px-4 py-2.5 text-[13px] font-medium border-b-2 border-transparent text-on-surface-variant hover:text-on-surface transition-colors cursor-pointer';
  });

  const srcOrder = ['Thanh Niên', 'Tuổi Trẻ', 'VietnamNet'];
  let srcTotals = {};
  let arts = [];

  if (scope === 'burst' && m.onset_date && m.end_date) {
    (data.source_daily || []).forEach((r) => {
      if (r.date >= m.onset_date && r.date <= m.end_date) {
        srcTotals[r.source] = (srcTotals[r.source] || 0) + Number(r.articles || 0);
      }
    });
    arts = (data.articles || []).filter((a) => a.date >= m.onset_date && a.date <= m.end_date);
  } else {
    srcTotals = data.source_totals || {};
    arts = data.articles || [];
  }

  const totalFromSources = Object.values(srcTotals).reduce((a, b) => a + b, 0);
  document.getElementById('evArticlesCount').textContent = `${fmtInt(totalFromSources)} ${t('unit_article')}`;

  document.getElementById('evSourceCounts').innerHTML = srcOrder
    .map((sName) => {
      const cnt = srcTotals[sName] || 0;
      return `<span class="inline-flex items-center gap-1.5 px-2 py-0.5 rounded border border-border bg-surface font-headline text-[11.5px] font-semibold tabular-nums"><i class="w-2 h-2 rounded-full inline-block" style="background:${SOURCE_COLORS[sName]}"></i>${fmtInt(cnt)}</span>`;
    })
    .join('');

  const listEl = document.getElementById('evArticlesList');
  if (!arts.length) {
    listEl.innerHTML = `<div class="p-6 text-center text-on-surface-variant">${esc(t('empty_articles'))}</div>`;
    return;
  }
  listEl.innerHTML = arts
    .map((a) => {
      const logo = SOURCE_LOGOS[a.source];
      const logoHtml = logo
        ? `<img src="${logo.src}" alt="${esc(a.source)}" class="${logo.h} w-auto object-contain" />`
        : `<span class="text-[12px] font-semibold">${esc(a.source)}</span>`;
      return `
        <a href="${esc(a.url || '#')}" target="_blank" rel="noopener noreferrer" class="block px-4 py-3 hover:bg-surface-container-low transition-colors group">
          <div class="flex items-center justify-between gap-2 mb-1">
            ${logoHtml}
            <span class="text-[11.5px] text-on-surface-variant tabular-nums">${esc(a.date)}</span>
          </div>
          <div class="text-[13.5px] font-medium text-on-surface group-hover:text-primary leading-snug">${esc(a.title)}</div>
          <div class="flex items-center justify-between mt-1 text-[11.5px] text-on-surface-variant tabular-nums">
            <span>${esc(a.category || '—')}</span>
            <span>score ${fmtFloat(a.match_score, 3)}</span>
          </div>
        </a>
      `;
    })
    .join('');
}

async function loadLifecycles() {
  if (state.lifecyclesLoaded) {
    window.dispatchEvent(new Event('resize'));
    return;
  }
  showLifecyclesSkeleton();
  const res = await fetch('/api/lifecycles');
  const data = await res.json();
  state.lifecyclesLoaded = true;
  state.cache.lifecycles = data;
  renderLifecycles(data);
}

function renderLifecycles(data) {
  document.getElementById('lcMetaCount').textContent = `${fmtInt(data.n_event_trends_clustered)} Event Trends · K = ${data.selected_K}`;

  const colors = ['#9D1D1F', '#0f172a', '#009FDB', '#273889', '#B30910', '#047857'];
  const offsets = data.window_offsets || [];
  const profiles = data.archetype_profiles || [];
  const centroids = data.centroids || {};

  renderPlot(
    'chartCentroids',
    profiles.map((p, idx) => ({
      x: offsets,
      y: centroids[`cluster_${p.cluster_id}`] || [],
      mode: 'lines+markers',
      name: `C${p.cluster_id}: ${fmtArch(p.archetype_name)} (${fmtFloat(p.share_pct, 1)}%)`,
      line: { color: colors[idx % colors.length], width: 2.5 },
      marker: { size: 5 },
    })),
    {
      font: BASE_FONT,
      paper_bgcolor: 'transparent',
      plot_bgcolor: 'transparent',
      margin: { l: 54, r: 20, t: 60, b: 42 },
      hovermode: 'x unified',
      legend: { orientation: 'h', x: 0, y: 1.2, font: { size: 11.5 } },
      xaxis: { title: t('plot_tau'), gridcolor: '#f1f5f9', linecolor: '#e2e8f0' },
      yaxis: { title: t('plot_l2'), gridcolor: '#f1f5f9', zeroline: false },
      shapes: [{ type: 'line', xref: 'x', yref: 'paper', x0: 0, x1: 0, y0: 0, y1: 1, line: { color: '#64748b', width: 1.5, dash: 'dash' } }],
    }
  );

  document.getElementById('lcProfilesTbody').innerHTML = profiles
    .map(
      (p, i) => `
      <tr class="${i % 2 === 1 ? 'bg-surface/60' : 'bg-surface-container-lowest'}">
        <td class="px-4 py-3"><span class="font-id text-[12px] text-on-surface-variant">C${p.cluster_id}</span></td>
        <td class="px-4 py-3 font-medium text-on-surface">${esc(fmtArch(p.archetype_name))}</td>
        <td class="px-4 py-3 text-right tabular-nums">${fmtInt(p.n_trends)}</td>
        <td class="px-4 py-3 text-right tabular-nums">${fmtFloat(p.share_pct, 1)}%</td>
        <td class="px-4 py-3 text-right tabular-nums text-on-surface-variant">${fmtFloat(p.mean_duration_days, 2)}</td>
        <td class="px-4 py-3 text-right tabular-nums font-semibold">${fmtFloat(p.mean_burst_weight, 2)}</td>
      </tr>
    `
    )
    .join('');

  document.getElementById('lcKSelTbody').innerHTML = (data.k_evaluation_table || [])
    .map((row) => {
      const kVal = row.K ?? row.k;
      const sil = row.silhouette_score ?? row.silhouette;
      const db = row.davies_bouldin_index ?? row.davies_bouldin;
      const isSel = Number(kVal) === Number(data.selected_K);
      return `
        <tr class="${isSel ? 'highlight-row' : 'bg-surface-container-lowest'}">
          <td class="px-4 py-3 tabular-nums">K = ${kVal}${isSel ? ' ✓' : ''}</td>
          <td class="px-4 py-3 text-right tabular-nums">${fmtFloat(sil, 4)}</td>
          <td class="px-4 py-3 text-right tabular-nums">${fmtFloat(db, 4)}</td>
        </tr>
      `;
    })
    .join('');
}

async function loadValidation() {
  showValidationSkeleton();
  const asOf = document.getElementById('replayDate').value || '2026-06-01';
  const res = await fetch(`/api/validation?as_of_date=${encodeURIComponent(asOf)}`);
  const data = await res.json();
  state.cache.validation = data;
  renderValidation(data);
}

function renderValidation(data) {
  document.getElementById('valAlertBadge').textContent = `${fmtInt(data.alerts.length)} ${t('alert_unit')}`;
  document.getElementById('valAlertsDate').textContent = data.as_of_date;

  const alertsBody = document.getElementById('valAlertsTbody');
  if (!data.alerts.length) {
    alertsBody.innerHTML = `<tr><td colspan="8" class="px-4 py-6 text-center text-on-surface-variant">${esc(t('empty_alerts'))}</td></tr>`;
  } else {
    alertsBody.innerHTML = data.alerts
      .map(
        (a, i) => `
        <tr class="${i % 2 === 1 ? 'bg-surface/60' : 'bg-surface-container-lowest'} clickable-row" data-eid="${esc(a.event_id)}">
          <td class="px-4 py-2.5"><span class="font-id text-[12px] text-on-surface-variant">${esc(a.event_id)}</span></td>
          <td class="px-4 py-2.5 font-medium text-on-surface">${esc(a.name)}</td>
          <td class="px-4 py-2.5 text-right tabular-nums">${fmtInt(a.article_count)}</td>
          <td class="px-4 py-2.5 text-right tabular-nums">${fmtFloat(a.expected_baseline, 2)}</td>
          <td class="px-4 py-2.5 text-right tabular-nums text-primary font-semibold">${fmtFloat(a.lift_ratio, 1)}×</td>
          <td class="px-4 py-2.5 text-right tabular-nums">${fmtFloat(a.poisson_surprise, 1)}</td>
          <td class="px-4 py-2.5 tabular-nums">${fmtInt(a.cumulative_sources)}/3</td>
          <td class="px-4 py-2.5 text-on-surface-variant">${esc(fmtArch(a.archetype_name))}</td>
        </tr>
      `
      )
      .join('');
    alertsBody.querySelectorAll('tr.clickable-row').forEach((tr) => {
      tr.addEventListener('click', () => {
        state.selectedEventId = tr.dataset.eid;
        state.selectedTrendId = null;
        switchTab('event-detail');
      });
    });
  }

  const qRows = data.quarterly || [];
  renderPlot(
    'chartQuarterly',
    [
      { x: qRows.map((q) => q.quarter), y: qRows.map((q) => q.event_trends), type: 'bar', name: t('plot_events'), marker: { color: 'rgba(0, 159, 219, 0.55)' }, yaxis: 'y' },
      { x: qRows.map((q) => q.quarter), y: qRows.map((q) => q.trends_per_1k_articles), type: 'scatter', mode: 'lines+markers', name: t('plot_per_1k'), line: { color: '#273889', width: 2.2 }, yaxis: 'y2' },
    ],
    {
      font: BASE_FONT,
      paper_bgcolor: 'transparent',
      plot_bgcolor: 'transparent',
      margin: { l: 48, r: 46, t: 28, b: 48 },
      legend: { orientation: 'h', x: 0, y: 1.15, font: { size: 11.5 } },
      xaxis: { tickangle: -35, gridcolor: '#f1f5f9' },
      yaxis: { title: t('plot_events'), gridcolor: '#f1f5f9', zeroline: false },
      yaxis2: { title: t('plot_per_1k'), overlaying: 'y', side: 'right', showgrid: false },
    }
  );

  const sRows = data.sensitivity || [];
  renderPlot(
    'chartSensitivity',
    [
      {
        y: sRows.map((s) => s.setting),
        x: sRows.map((s) => s.top100_overlap_pct),
        type: 'bar',
        orientation: 'h',
        text: sRows.map((s) => `${fmtFloat(s.top100_overlap_pct, 1)}%`),
        textposition: 'outside',
        marker: { color: '#B30910' },
      },
    ],
    {
      font: BASE_FONT,
      paper_bgcolor: 'transparent',
      plot_bgcolor: 'transparent',
      margin: { l: 255, r: 52, t: 10, b: 32 },
      xaxis: { range: [0, 120], gridcolor: '#f1f5f9' },
      yaxis: { autorange: 'reversed' },
    }
  );

  const hp = data.human_precision || {};
  const precGrid = document.getElementById('valPrecisionGrid');
  if (hp.status === 'awaiting_human_labels') {
    precGrid.innerHTML = `
      <div class="rounded border border-border bg-surface/60 p-3"><span class="font-label text-micro-label uppercase text-on-surface-variant">${esc(t('lbl_status'))}</span><div class="font-body text-[15px] font-bold text-on-surface mt-1">${esc(t('lbl_awaiting'))}</div></div>
      <div class="rounded border border-border bg-surface/60 p-3"><span class="font-label text-micro-label uppercase text-on-surface-variant">${esc(t('lbl_total_samples'))}</span><div class="font-headline text-[22px] font-bold text-on-surface tabular-nums mt-0.5">${fmtInt(hp.total_samples)}</div></div>
      <div class="rounded border border-border bg-surface/60 p-3"><span class="font-label text-micro-label uppercase text-on-surface-variant">${esc(t('lbl_labeled'))}</span><div class="font-headline text-[22px] font-bold text-on-surface tabular-nums mt-0.5">${fmtInt(hp.filled_primary_labels)}</div></div>
    `;
  } else {
    precGrid.innerHTML = Object.entries(hp)
      .slice(0, 3)
      .map(
        ([k, v]) =>
          `<div class="rounded border border-border bg-surface/60 p-3"><span class="font-label text-micro-label uppercase text-on-surface-variant">${esc(k)}</span><div class="font-headline text-[22px] font-bold text-on-surface tabular-nums mt-0.5">${esc(v)}</div></div>`
      )
      .join('');
  }

  const lat = data.online_latency || {};
  document.getElementById('valLatencyGrid').innerHTML = `
    <div class="rounded border border-border bg-surface/60 p-3"><span class="font-label text-micro-label uppercase text-on-surface-variant">${esc(t('lbl_on_before_peak'))}</span><div class="font-headline text-[22px] font-bold text-on-surface tabular-nums mt-0.5">${fmtFloat(lat.detected_on_or_before_peak_pct, 1)}%</div></div>
    <div class="rounded border border-border bg-surface/60 p-3"><span class="font-label text-micro-label uppercase text-on-surface-variant">${esc(t('lbl_zero_lag'))}</span><div class="font-headline text-[22px] font-bold text-on-surface tabular-nums mt-0.5">${fmtFloat(lat.zero_lag_vs_retrospective_viterbi_pct, 1)}%</div></div>
    <div class="rounded border border-border bg-surface/60 p-3"><span class="font-label text-micro-label uppercase text-on-surface-variant">${esc(t('lbl_lead_avg'))}</span><div class="font-headline text-[22px] font-bold text-on-surface tabular-nums mt-0.5">${fmtFloat(lat.mean_lead_days_before_peak, 2)}${esc(t('lead_unit'))}</div></div>
  `;
}

function initDatePickers() {
  if (typeof window.flatpickr !== 'function') return;
  const common = {
    dateFormat: 'Y-m-d',
    allowInput: false,
    disableMobile: true,
    monthSelectorType: 'dropdown',
  };
  window.flatpickr('#filterStart', {
    ...common,
    defaultDate: '2023-01-01',
    minDate: '2023-01-01',
    maxDate: '2026-11-07',
    onChange: () => {
      state.offset = 0;
      loadOverview();
    },
  });
  window.flatpickr('#filterEnd', {
    ...common,
    defaultDate: '2026-11-07',
    minDate: '2023-01-01',
    maxDate: '2026-11-07',
    onChange: () => {
      state.offset = 0;
      loadOverview();
    },
  });
  window.flatpickr('#replayDate', {
    ...common,
    defaultDate: '2026-06-01',
    minDate: '2023-01-01',
    maxDate: '2026-11-06',
    onChange: () => {
      loadValidation();
    },
  });
}

document.addEventListener('DOMContentLoaded', () => {
  if (window.katex) renderMath();
  else window.addEventListener('load', renderMath);

  initDatePickers();

  document.querySelectorAll('.nav-tab').forEach((btn) => {
    btn.addEventListener('click', () => switchTab(btn.dataset.tab));
  });
  document.querySelector('[data-tab-link="overview"]').addEventListener('click', (e) => {
    e.preventDefault();
    switchTab('overview');
  });

  document.querySelectorAll('.lang-btn').forEach((btn) => {
    btn.addEventListener('click', () => applyLang(btn.dataset.lang));
  });

  document.querySelectorAll('.art-scope-tab').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.articleScope = btn.dataset.artScope;
      if (state.cache.event) renderEventArticles(state.cache.event);
    });
  });

  document.querySelectorAll('.branch-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.branch-btn').forEach((b) => {
        const active = b === btn;
        b.className = active
          ? 'branch-btn px-3 py-1 rounded bg-surface-container-lowest text-on-surface border border-border font-label text-label-md font-semibold transition-colors cursor-pointer'
          : 'branch-btn px-3 py-1 rounded bg-transparent text-on-surface-body hover:text-primary font-label text-label-md transition-colors cursor-pointer';
      });
      state.branch = btn.dataset.branch;
      state.offset = 0;
      loadOverview();
    });
  });

  // Custom themed archetype dropdown events
  const archTrigger = document.getElementById('archetypeTrigger');
  const archMenu = document.getElementById('archetypeMenu');
  const archWrap = document.getElementById('archetypeDropdown');
  const archChev = document.getElementById('archetypeChevron');
  if (archTrigger && archMenu) {
    archTrigger.addEventListener('click', (e) => {
      e.stopPropagation();
      if (archTrigger.disabled) return;
      const isHidden = archMenu.classList.contains('hidden');
      archMenu.classList.toggle('hidden', !isHidden);
      archTrigger.setAttribute('aria-expanded', String(isHidden));
      if (archChev) archChev.style.transform = isHidden ? 'rotate(180deg)' : '';
    });
    document.addEventListener('click', (e) => {
      if (archWrap && !archWrap.contains(e.target)) closeArchetypeMenu();
    });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') closeArchetypeMenu();
    });
  }

  document.getElementById('filterConfirmed').addEventListener('change', () => {
    state.offset = 0;
    loadOverview();
  });

  let searchTimer = null;
  document.getElementById('filterQuery').addEventListener('input', () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      state.offset = 0;
      loadOverview();
    }, 220);
  });

  document.getElementById('btnPrevPage').addEventListener('click', () => {
    if (state.offset >= state.limit) {
      state.offset -= state.limit;
      loadOverview();
    }
  });
  document.getElementById('btnNextPage').addEventListener('click', () => {
    if (state.offset + state.limit < state.totalRows) {
      state.offset += state.limit;
      loadOverview();
    }
  });

  document.getElementById('btnExportCsv').addEventListener('click', () => {
    const params = getOverviewParams(false);
    window.location.href = `/api/catalog/export.csv?${params.toString()}`;
  });

  loadOverview();
});
