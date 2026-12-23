/* ==========================================================================
  融境智航——全球跨境 OPC 智能决策与执行平台 — Step 9 Workbench logic
   Contracts: POST /api/workflow/stream (SSE), GET /api/memory, POST /api/memory/reset,
   GET /api/health
   No framework, no build step. All SSE handling, rendering and audit cards are
   written against the frozen backend schema in backend/schemas.py.
   ========================================================================== */
(function () {
  'use strict';

const WORK_NAME = '融境智航——全球跨境 OPC 智能决策与执行平台';
  const WORK_SHORT = '融境智航';
const WORK_NAME_EN = 'RongJing Agent · Global Cross-Border OPC Decision & Execution Platform';
const WORK_FILE_PREFIX = '融境智航_全球跨境OPC智能决策与执行平台';

  const API = {
    health: '/api/health',
    memory: '/api/memory',
    memoryReset: '/api/memory/reset',
    leads: '/api/leads',
    assets: '/api/assets',
    stream: '/api/workflow/stream'
  };

  const COUNTRY_LANGUAGE_CODES = {
    '德国': 'de',
    '美国': 'en',
    '法国': 'fr',
    '日本': 'ja',
    '阿联酋': 'ar',
    '英国': 'en',
    '澳大利亚': 'en',
    '加拿大': 'en',
    '新加坡': 'en'
  };

  // 90s without a new SSE chunk means the stream is effectively dead. Tests can
  // lower this before app.js loads via window.OFO_STREAM_STALL_MS.
  const STREAM_STALL_MS = Math.max(800, Number(window.OFO_STREAM_STALL_MS) || 90000);

  const AGENT_META = {
    supervisor: { name: '总控调度', short: 'SUPERVISOR', icon: 'i-terminal', color: '#f4c474' },
    market_radar: { name: '市场雷达', short: 'RADAR', icon: 'i-radar', color: '#e5a04a' },
    localization_studio: { name: '本地化工作室', short: 'LOCALIZE', icon: 'i-pen', color: '#5cc79a' },
    compliance_critic: { name: '合规批判官', short: 'COMPLIANCE', icon: 'i-shield', color: '#ef7a5f' },
    inquiry_closer: { name: '询盘成交官', short: 'INQUIRY', icon: 'i-mail', color: '#7eb7d9' },
    memory_strategist: { name: '记忆复盘官', short: 'MEMORY', icon: 'i-book', color: '#b79be3' }
  };

  const TEAM_AGENT_IDS = [
    'market_radar',
    'localization_studio',
    'compliance_critic',
    'inquiry_closer',
    'memory_strategist'
  ];

  const TEAM_STATUS_LABELS = {
    idle: '待命',
    thinking: '思考中',
    rejected: '驳回打回',
    done: '已完成'
  };

  const PHASE_LABELS = {
    system: '系统',
    radar: '市场雷达',
    localization: '本地化',
    compliance_review: '合规审查',
    quotation: '询盘报价',
    retrospective: '记忆复盘'
  };

  const ACTION_LABELS = {
    thinking: '思考',
    tool_call: '工具',
    debate_reject: '驳回',
    debate_pass: '通过',
    artifact_ready: '产物',
    hitl_pause: '人工介入'
  };

  const TAB_META = {
    market_radar: { label: '合规与商机', kicker: 'COMPLIANCE & OPPORTUNITY', icon: 'i-radar' },
    landing_page: { label: '独立站预览', kicker: 'LANDING PAGE', icon: 'i-desktop' },
    marketing_pack: { label: '社媒营销', kicker: 'MARKETING PACK', icon: 'i-sparkles' },
    quotation_sheet: { label: '报价与跟单', kicker: 'B2B QUOTATION', icon: 'i-file' },
    memory_insight: { label: '记忆沉淀', kicker: 'MEMORY INSIGHT', icon: 'i-book' }
  };

  const TAB_EMPTY = {
    market_radar: {
      eyebrow: 'AWAITING MARKET RADAR',
      title: '合规与商机，等待雷达扫描',
      desc: '运行后这里会出现目标市场画像、准入与合规要求、页面必填披露清单，以及从成本反推的独立站价格带。'
    },
    landing_page: {
      eyebrow: 'AWAITING LANDING PAGE',
      title: '独立站落地页，等待生成',
      desc: '合规官会真实读取落地页 HTML 并扫描。v1 被拦截后，v2 合规修正版会自动成为默认预览，可随时切回 v1 对照。'
    },
    marketing_pack: {
      eyebrow: 'AWAITING MARKETING PACK',
      title: '社媒营销包，等待生成',
      desc: '这里会收拢 TikTok 短视频分镜、Instagram 贴文与广告标题；v1 的绝对化宣称会在合规辩论中被打回，v2 采用可验证表述。'
    },
    quotation_sheet: {
      eyebrow: 'AWAITING QUOTATION',
      title: 'B2B 阶梯报价单，等待生成',
      desc: '这里会给出 100 / 500 / 1,000 件 FOB 与 CIF、关税、物流、支付手续费、单件净利与净利率，并附德英双语回复邮件。'
    },
    memory_insight: {
      eyebrow: 'AWAITING RETROSPECTIVE',
      title: '记忆复盘，等待沉淀',
      desc: '本轮踩坑、可复用策略与写入后的长期记忆规模，会汇总为可追溯的复盘卡片。你还可以从顶部打开完整长期记忆库。'
    }
  };

  const TOOL_META = {
    calculate_cross_border_quote: {
      alias: 'trade_calculator',
      friendly: '跨境算价 · FOB / CIF / 关税 / 净利',
      icon: 'i-tool'
    },
    lookup_compliance_rules: {
      alias: 'compliance_rules',
      friendly: '目标国合规规则库',
      icon: 'i-shield'
    },
    scan_marketing_text: {
      alias: 'compliance_scan',
      friendly: '宣称与披露扫描',
      icon: 'i-alert'
    }
  };

  const SEVERITY_LABELS = { critical: '关键', high: '高', medium: '中', low: '低' };

  const COMPLIANCE_SHORT_LABELS = {
    EU_GPSR_REP_DISCLOSURE: 'EU 授权代表',
    EU_EPR_PACKAGING_DISCLOSURE: '包装法 EPR',
    EU_WEEE_DISCLOSURE: 'WEEE',
    DE_IMPRESSUM_DISCLOSURE: 'Impressum',
    AE_G_MARK_DISCLOSURE: 'G-Mark / ECAS',
    US_FCC_DISCLOSURE: 'FCC Part 15',
    US_PET_CONTACT_DISCLOSURE: '宠物接触材料',
    US_PROP65_DISCLOSURE: 'Prop 65'
  };

  const DEMO = {
    product_name: '便携太阳能露营灯',
    product_desc: '便携太阳能露营灯：IPX4 防水、单晶硅太阳能板、内置可充电电池、USB-C 补电、三档亮度、轻量便携；适合露营、徒步、应急备用。',
    cost_cny: 45,
    weight_kg: 0.45,
    target_country: '德国',
    target_channel: '独立站',
    demo_mode: true
  };

  const DEMO_INQUIRY = `Betreff: Anfrage: Tragbare Solarlampe für Camping – MOQ, CIF Hamburg und Konformitätsunterlagen

Guten Tag,

wir sind Nordhafen Outdoor GmbH, ein Händler für Outdoor & Camping in Deutschland. Wir prüfen die Aufnahme einer tragbaren Solarlampe in unser Sortiment und bitten um:
- MOQ und Staffelpreise für 100 / 500 / 1.000 Stück
- CIF-Hamburg-Angebot
- CE-Konformitätserklärung, WEEE-Registrierung und Verpackungsregister-Nachweis (LUCID)
- Produktions- und Lieferzeit

Bitte senden Sie uns Ihre Konditionen inklusive Zahlungsbedingungen.

Mit freundlichen Grüßen
Einkaufsteam
Nordhafen Outdoor GmbH`;

  const US_PET_FEEDER_DESC = '智能无线宠物喂食器：2.4GHz Wi-Fi + 手机 App 远程定时定量喂食，4L 密封粮仓，防卡粮出粮结构，可拆洗食品级 304 不锈钢食盆与密封粮桶，双电源（USB-C + 备用电池），适合猫犬日常与出行照护。';

  const US_PET_FEEDER_INQUIRY = `Subject: Wholesale inquiry — Smart Wireless Pet Feeder for DTC + regional retail

Hello,

We are Northstar Pet Supply Co., a Portland-based pet retailer and DTC operator. We are evaluating the Smart Wireless Pet Feeder for our online store and Pacific Northwest retail accounts and would like your best terms for:
- 100, 500 and 1,000 units
- CIF Los Angeles pricing
- FCC Part 15 declaration and FCC ID documentation
- Pet-contact material safety statement with BPA and migration test reports
- California Proposition 65 assessment
- Production lead time and payment terms

Please also confirm scheduled feeding via Wi-Fi app control. We look forward to your quotation.

Best regards,
Maya Chen
Buyer & Partnerships
Northstar Pet Supply Co.`;

  const SCENARIOS = {
    germany_lamp: {
      id: 'germany_lamp',
      code: 'A',
      short: '德国 · 露营灯',
      demoSub: '露营灯 → 德国',
      toast: 'Demo 已载入：便携太阳能露营灯 → 德国，含 Nordhafen Outdoor 买手询盘',
      compliancePreview: ['CE', '包装法 EPR', 'WEEE', 'Impressum'],
      payload: { ...DEMO, buyer_inquiry: DEMO_INQUIRY }
    },
    us_pet_feeder: {
      id: 'us_pet_feeder',
      code: 'B',
      short: '美国 · 喂食器',
      demoSub: '喂食器 → 美国',
      toast: '场景 B 已载入：智能无线宠物喂食器 → 美国，含北美 DTC / 分销买手询盘',
      compliancePreview: ['FCC Part 15', '宠物接触材料', 'Prop 65'],
      payload: {
        product_name: '智能无线宠物喂食器',
        product_desc: US_PET_FEEDER_DESC,
        cost_cny: 110,
        weight_kg: 1.35,
        target_country: '美国',
        target_channel: '独立站',
        buyer_inquiry: US_PET_FEEDER_INQUIRY,
        demo_mode: true
      }
    }
  };
  const DEFAULT_SCENARIO = 'germany_lamp';

  const state = {
    currentPage: 'workbench',
    running: false,
    runToken: 0,
    finalizedToken: null,
    abortController: null,
    runStartedAt: 0,
    health: null,
    healthLoaded: false,
    healthError: false,
    healthLoading: true,
    memory: null,
    memoryOpen: false,
    memoryLoading: false,
    leads: null,
    leadsOpen: false,
    leadsLoading: false,
    assets: [],
    selectedLogoId: '',
    selectedProductId: '',
    assetUploading: false,
    artifacts: {},
    activeTab: 'landing_page',
    selectedLandingVersion: null,
    tabNew: {},
    manualTabThisRun: false,
    device: 'desktop',
    eventCount: 0,
    stagesDone: [false, false, false, false, false, false],
    stage: 0,
    pendingScans: [],
    lastReject: null,
    lastPass: null,
    debate: {
      phase: 'idle',
      rejected: false,
      passed: false
    },
    rejectNode: null,
    passNode: null,
    landingRenderedKey: null,
    completion: null,
    lastEngineMode: null,
    userAborted: false,
    anchorLocked: false,
    activeScenario: DEFAULT_SCENARIO,
    outcome: {
      lifecycle: 'preview',
      targetCountry: '德国',
      compliance: ['CE', '包装法 EPR', 'WEEE', 'Impressum'],
      complianceCaptured: false,
      retail: null,
      b2b: null,
      runStatus: null
    },
    resetConfirmOpen: false,
    resettingMemory: false,
    recoveryNotified: false,
    inputAdjustments: [],
    pitchOpen: false,
    pitchBrief: null,
    lastRunInput: null,
    lastRunScenarioId: null,
    lastRunAt: 0,
    paused: false,
    pauseWaiters: [],
    pausedAt: 0,
    reconnectCount: 0,
    agentEvents: []
  };

  const els = {};

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

  /* ------------------------------------------------------------------------
     Basic helpers
     ------------------------------------------------------------------------ */
  function escapeHtml(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, (char) => {
      switch (char) {
        case '&':
          return '&amp;';
        case '<':
          return '&lt;';
        case '>':
          return '&gt;';
        case '"':
          return '&quot;';
        default:
          return '&#39;';
      }
    });
  }

  function text(value, fallback = '') {
    if (value == null) return fallback;
    const str = String(value).trim();
    return str || fallback;
  }

  function asArray(value) {
    return Array.isArray(value) ? value : [];
  }

  function asObject(value) {
    return value && typeof value === 'object' && !Array.isArray(value) ? value : {};
  }

  function trimDecimal(value) {
    return String(value).replace(/\.0+$/, '').replace(/(\.\d*?)0+$/, '$1');
  }

  function formatPercent(value, digits = 1) {
    const number = Number(value);
    if (!Number.isFinite(number)) return '—';
    const pct = Math.abs(number) <= 1 ? number * 100 : number;
    return `${trimDecimal(pct.toFixed(digits))}%`;
  }

  function formatNumber(value, digits = 0) {
    const number = Number(value);
    if (!Number.isFinite(number)) return '—';
    return trimDecimal(number.toFixed(digits));
  }

  function formatMoney(value, currency = '') {
    const number = Number(value);
    if (!Number.isFinite(number)) return '—';
    const code = currency ? `${String(currency).toUpperCase()} ` : '';
    return `${code}${number.toFixed(2)}`;
  }

  function formatSummaryMoney(value, currency = 'USD') {
    const number = Number(value);
    if (!Number.isFinite(number)) return '—';
    const code = String(currency || 'USD').toUpperCase();
    try {
      return new Intl.NumberFormat('en-US', {
        style: 'currency',
        currency: code,
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
      }).format(number);
    } catch (error) {
      return formatMoney(number, code);
    }
  }

  function formatElapsedLabel() {
    if (!state.runStartedAt) return 'T+0.00s';
    const seconds = Math.max(0, (performance.now() - state.runStartedAt) / 1000);
    return `T+${seconds.toFixed(2)}s`;
  }

  function formatDateTime(value, withSeconds = false) {
    if (!value) return '—';
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return '—';
    const pad = (num) => String(num).padStart(2, '0');
    const base = `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`;
    return withSeconds ? `${base}:${pad(date.getSeconds())}` : base;
  }

  function formatShortDateTime(value) {
    if (!value) return '';
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return '';
    const pad = (num) => String(num).padStart(2, '0');
    return `${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`;
  }

  function formatTimeOnly(value) {
    if (!value) return '';
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return '';
    const pad = (num) => String(num).padStart(2, '0');
    return `${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`;
  }

  function iconSvg(iconName, extraClass = '') {
    return `<svg class="icon ${extraClass}" aria-hidden="true"><use href="#${iconName}"></use></svg>`;
  }

  function safeJson(value) {
    try {
      return JSON.stringify(value, null, 2);
    } catch (error) {
      return String(value);
    }
  }

  function compareVersions(a, b) {
    const numA = Number(String(a).replace(/[^\d]/g, '')) || 0;
    const numB = Number(String(b).replace(/[^\d]/g, '')) || 0;
    return numA - numB;
  }

  function sleep(ms) {
    return new Promise((resolve) => setTimeout(resolve, ms));
  }

  /* ------------------------------------------------------------------------
     Element cache / init
     ------------------------------------------------------------------------ */
  function cacheElements() {
    els.app = $('#app');
    els.mainNav = $('#mainNav');
    els.navLinks = $$('.main-nav-link', els.mainNav);
    els.pageViews = $$('.page-view');
    els.globalRunBadge = $('#globalRunBadge');
    els.globalRunStateLabel = $('#globalRunStateLabel');
    els.quickScenarioSwitch = $('#quickScenarioSwitch');
    els.quickScenarioButtons = $$('.wb-scenario-btn', els.quickScenarioSwitch);
    els.quickScenarioLabel = $('#quickScenarioLabel');
    els.startRunButtons = $$('.js-start-run');
    els.runState = $('#runState');
    els.runStateLabel = $('#runStateLabel');
    els.timeline = $('#timeline');
    els.timelineList = $('#timelineList');
    els.timelineEmpty = $('#timelineEmpty');
    els.eventCount = $('#eventCount');
    els.liveDot = $('#liveDot');
    els.teamStrip = $('#teamStrip');
    els.pipeline = $('#pipeline');
    els.debateBar = $('#debateBar');
    els.debateText = $('#debateText');
    els.debateChain = $('#debateChain');
    els.debateJump = $('#debateJump');

    els.modeBadge = $('#modeBadge');
    els.modeLabel = $('#modeLabel');
    els.pitchBtn = $('#pitchBtn');
    els.memoryBtn = $('#memoryBtn');
    els.memoryCount = $('#memoryCount');
    els.demoBtn = $('#demoBtn');
    els.demoSubLabel = $('#demoSubLabel');
    els.startBtn = $('#startBtn');
    els.startBtnLabel = $('#startBtnLabel');
    els.stopBtn = $('#stopBtn');
    els.resetTaskBtn = $('#resetTaskBtn');
    els.leadsBtn = $('#leadsBtn');
    els.leadCount = $('#leadCount');

    els.missionForm = $('#missionForm');
    els.scenarioSwitch = $('#scenarioSwitch');
    els.scenarioButtons = $$('.scenario-btn', els.scenarioSwitch);
    els.productName = $('#productName');
    els.productDesc = $('#productDesc');
    els.costCny = $('#costCny');
    els.weightKg = $('#weightKg');
    els.targetCountry = $('#targetCountry');
    els.targetChannel = $('#targetChannel');
    els.demoMode = $('#demoMode');
    els.buyerInquiry = $('#buyerInquiry');
    els.contextToggle = $('#contextToggle');
    els.contextPanel = $('#contextPanel');
    els.contextBadge = $('#contextBadge');
    els.clearInquiryBtn = $('#clearInquiryBtn');
    els.logoUpload = $('#logoUpload');
    els.productUpload = $('#productUpload');
    els.logoAssetSelect = $('#logoAssetSelect');
    els.productAssetSelect = $('#productAssetSelect');
    els.logoAssetPreview = $('#logoAssetPreview');
    els.productAssetPreview = $('#productAssetPreview');
    els.logoAssetMeta = $('#logoAssetMeta');
    els.productAssetMeta = $('#productAssetMeta');
    els.logoClear = $('#logoClear');
    els.productClear = $('#productClear');
    els.assetStatus = $('#assetStatus');

    els.studioTabs = $('#studioTabs');
    els.studioHint = $('#studioHint');
    els.artifactHead = $('#artifactHead');
    els.artifactEyebrow = $('#artifactEyebrow');
    els.artifactTitle = $('#artifactTitle');
    els.artifactMeta = $('#artifactMeta');
    els.copyBtn = $('#copyBtn');
    els.downloadBtn = $('#downloadBtn');
    els.landingToolbar = $('#landingToolbar');
    els.landingStatus = $('#landingStatus');
    els.landingStatusText = $('#landingStatusText');
    els.fixStrip = $('#fixStrip');
    els.fixText = $('#fixText');
    els.openLandingBtn = $('#openLandingBtn');
    els.emptyView = $('#emptyView');
    els.emptyEyebrow = $('#emptyEyebrow');
    els.emptyTitle = $('#emptyTitle');
    els.emptyDesc = $('#emptyDesc');
    els.markdownView = $('#markdownView');
    els.markdownBody = $('#markdownBody');
    els.landingView = $('#landingView');
    els.landingFrame = $('#landingFrame');
    els.chromeUrl = $('#chromeUrl');
    els.chromeStatus = $('#chromeStatus');

    els.drawerBackdrop = $('#drawerBackdrop');
    els.memoryDrawer = $('#memoryDrawer');
    els.memoryClose = $('#memoryClose');
    els.memoryStats = $('#memoryStats');
    els.memoryContent = $('#memoryContent');
    els.memoryTitle = $('#memoryTitle');
    els.memoryStoragePath = $('#memoryStoragePath');
    els.memoryRefresh = $('#memoryRefresh');
    els.memoryResetBtn = $('#memoryResetBtn');
    els.resetConfirm = $('#resetConfirm');
    els.resetConfirmBtn = $('#resetConfirmBtn');
    els.resetCancelBtn = $('#resetCancelBtn');
    els.outcomeRibbon = $('#outcomeRibbon');
    els.outcomeStatus = $('#outcomeStatus');
    els.sumMarket = $('#sumMarket');
    els.sumCompliance = $('#sumCompliance');
    els.sumDebate = $('#sumDebate');
    els.sumDebateSub = $('#sumDebateSub');
    els.sumQuote = $('#sumQuote');
    els.sumQuoteSub = $('#sumQuoteSub');
    els.sumMargin = $('#sumMargin');
    els.sumMarginSub = $('#sumMarginSub');
    els.sumMemory = $('#sumMemory');
    els.sumMemorySub = $('#sumMemorySub');
    els.sumMemoryBtn = $('#sumMemoryBtn');
    els.staleNotice = $('#staleNotice');
    els.staleTitle = $('#staleTitle');
    els.staleSummary = $('#staleSummary');
    els.staleRerunBtn = $('#staleRerunBtn');
    els.staleRestoreBtn = $('#staleRestoreBtn');
    els.pitchBackdrop = $('#pitchBackdrop');
    els.pitchModal = $('#pitchModal');
    els.pitchBody = $('#pitchBody');
    els.pitchClose = $('#pitchClose');
    els.pitchCopyAll = $('#pitchCopyAll');
    els.pitchCopyShort = $('#pitchCopyShort');
    els.leadsBackdrop = $('#leadsBackdrop');
    els.leadsModal = $('#leadsModal');
    els.leadsClose = $('#leadsClose');
    els.leadsSummary = $('#leadsSummary');
    els.leadsBody = $('#leadsBody');
    els.leadsRefresh = $('#leadsRefresh');
    els.leadsExportCsv = $('#leadsExportCsv');
    els.leadsExportJson = $('#leadsExportJson');
    els.toastStack = $('#toastStack');

    els.setupReadinessBadge = $('#setupReadinessBadge');
    els.setupReadinessList = $('#setupReadinessList');
    els.setupMarketHints = $('#setupMarketHints');
    els.workbenchRadarBody = $('#workbenchRadarBody');
    els.workbenchRadarEmpty = $('#workbenchRadarEmpty');
    els.radarMeta = $('#radarMeta');
    els.radarCopyBtn = $('#radarCopyBtn');
    els.radarDownloadBtn = $('#radarDownloadBtn');
    els.wbStatusStudio = $('#wbStatusStudio');
    els.wbStatusDeals = $('#wbStatusDeals');
    els.wbStatusMemory = $('#wbStatusMemory');
    els.studioReleaseState = $('#studioReleaseState');
    els.dealsQuotationBody = $('#dealsQuotationBody');
    els.quoteEmpty = $('#quoteEmpty');
    els.quoteMeta = $('#quoteMeta');
    els.quoteCopyBtn = $('#quoteCopyBtn');
    els.quoteDownloadBtn = $('#quoteDownloadBtn');
    els.dealCif = $('#dealCif');
    els.dealCifSub = $('#dealCifSub');
    els.dealRetail = $('#dealRetail');
    els.dealMargin = $('#dealMargin');
    els.dealLeadCount = $('#dealLeadCount');
    els.memoryInsightBody = $('#memoryInsightBody');
    els.memoryInsightEmpty = $('#memoryInsightEmpty');
    els.memoryInsightMeta = $('#memoryInsightMeta');
    els.memoryInsightCopyBtn = $('#memoryInsightCopyBtn');
    els.memoryInsightDownloadBtn = $('#memoryInsightDownloadBtn');

    els.teamCards = {};
    TEAM_AGENT_IDS.forEach((agentId) => {
      els.teamCards[agentId] = $(`.agent-card[data-agent="${agentId}"]`, els.teamStrip);
    });
    els.pipeNodes = $$('.pipe-node', els.pipeline);
    els.tabButtons = $$('.studio-tab', els.studioTabs);
    els.versionButtons = $$('.version-btn', els.landingToolbar);
    els.deviceButtons = $$('.device-btn', els.landingToolbar);
  }

  function init() {
    cacheElements();
    setInert(els.pitchModal, true);
    bindEvents();
    applyScenario(state.activeScenario, { reveal: false, silent: true });
    resetWorkspace({ showEmpty: true });
    updateContextBadge();
    updateModeBadge();
    loadHealth({ silent: true });
    loadMemory({ silent: true });
    loadLeads({ silent: true });
    loadAssets({ silent: true });
    updateStudioHint();
    renderOutcomeSummary();
    if (!location.hash || !location.hash.startsWith('#/')) history.replaceState(null, '', '#/workbench');
    handleRouteChange();
  }

  function setInert(element, value) {
    if (!element) return;
    if (value) {
      element.setAttribute('inert', '');
      element.inert = true;
    } else {
      element.removeAttribute('inert');
      element.inert = false;
    }
  }

  /* ------------------------------------------------------------------------
     Toasts / clipboard / download
     ------------------------------------------------------------------------ */
  function showToast(message, tone = 'info', options = {}) {
    const { duration = 3200, icon = null } = options;
    if (!els.toastStack) return;
    const toast = document.createElement('div');
    toast.className = `toast ${tone}`;
    const iconName = icon || (tone === 'success' ? 'i-check' : tone === 'error' ? 'i-alert' : tone === 'warning' ? 'i-alert' : 'i-sparkles');
    const iconWrap = document.createElement('span');
    iconWrap.innerHTML = iconSvg(iconName);
    const copy = document.createElement('span');
    copy.textContent = String(message);
    toast.appendChild(iconWrap.firstElementChild || iconWrap);
    toast.appendChild(copy);
    els.toastStack.appendChild(toast);
    window.setTimeout(() => {
      toast.classList.add('is-leaving');
      window.setTimeout(() => toast.remove(), 240);
    }, duration);
  }

  async function copyToClipboard(content) {
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(content);
        return true;
      }
    } catch (error) {
      /* fall through to legacy copy */
    }
    try {
      const textarea = document.createElement('textarea');
      textarea.value = content;
      textarea.setAttribute('readonly', '');
      textarea.style.position = 'fixed';
      textarea.style.left = '-9999px';
      textarea.style.top = '0';
      document.body.appendChild(textarea);
      textarea.focus();
      textarea.select();
      const ok = document.execCommand('copy');
      textarea.remove();
      return ok;
    } catch (error) {
      return false;
    }
  }

  function triggerDownload(filename, content, mimeType) {
    const blob = new Blob([content], { type: mimeType });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = filename;
    anchor.style.display = 'none';
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 4000);
  }

  /* ------------------------------------------------------------------------
     Mode badge, health, countries
     ------------------------------------------------------------------------ */
  function getModeInfo() {
    const demoOn = Boolean(els.demoMode && els.demoMode.checked);
    if (state.healthLoading && !state.health) {
      return {
        mode: 'loading',
        label: '连接检测中…',
        detail: '正在读取 /api/health 的运行模式'
      };
    }
    if (!state.health && (state.healthError || !state.healthLoaded)) {
      return {
        mode: 'offline',
        label: '服务离线',
        detail: '无法连接后端 /api/health，请确认 uvicorn 已启动'
      };
    }
    const health = state.health || {};
    const healthMode = health.engine_mode || 'sandbox';
    if (demoOn) {
      const reason = health.sandbox_reason ? `（${health.sandbox_reason}）` : '';
      return {
        mode: 'sandbox',
        label: '高保真沙箱模式',
        detail: healthMode === 'real'
          ? '演示模式已开启：即使配置了 LLM Key，本次运行仍强制走沙箱推理，保证评审可复现'
          : `演示模式已开启：本次运行强制沙箱${reason}`
      };
    }
    if (healthMode === 'real') {
      return {
        mode: 'real',
        label: 'LLM实时模式',
        detail: `真实 LLM 在线：${health.llm?.model || 'deepseek-chat'}；价格、关税、合规结论仍由确定性工具生成`
      };
    }
    if (healthMode === 'sandbox_fallback') {
      return {
        mode: 'sandbox',
        label: '高保真沙箱模式',
        detail: '真实 LLM 调用已熔断，自动降级为高保真沙箱推理'
      };
    }
    return {
      mode: 'sandbox',
      label: '高保真沙箱模式',
      detail: health.sandbox_reason || '未配置 LLM_API_KEY，使用高保真沙箱推理'
    };
  }

  function updateModeBadge() {
    if (!els.modeBadge) return;
    const info = getModeInfo();
    els.modeBadge.dataset.mode = info.mode;
    els.modeLabel.textContent = info.label;
    els.modeBadge.title = info.detail;
    els.modeBadge.setAttribute('aria-label', `当前运行模式：${info.label}。${info.detail}`);
  }

  function notifyMemoryRecovery(data) {
    const recovery = asObject(asObject(data?.memory).recovery);
    if (!recovery.recovered || state.recoveryNotified) return;
    state.recoveryNotified = true;
    const reason = String(recovery.reason || '');
    const message = reason === 'missing'
      ? '长期记忆文件缺失，已自动创建初始种子'
      : '检测到长期记忆文件异常，已自动备份并重建为初始种子';
    showToast(message, 'warning', { duration: 5200, icon: 'i-alert' });
  }

  async function loadHealth({ silent = true } = {}) {
    if (!silent) {
      state.healthLoading = true;
      updateModeBadge();
    }
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 8000);
    try {
      const response = await fetch(API.health, { cache: 'no-store', signal: controller.signal });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json();
      state.health = data;
      state.healthLoaded = true;
      state.healthError = false;
      state.healthLoading = false;
      notifyMemoryRecovery(data);
      if (Array.isArray(data.supported_countries)) {
        syncCountries(data.supported_countries);
      }
      if (data.memory && Number.isFinite(Number(data.memory.interaction_history)) && !state.memory) {
        els.memoryCount.textContent = String(data.memory.interaction_history);
      }
      updateModeBadge();
      renderOutcomeSummary();
      return data;
    } catch (error) {
      state.healthLoading = false;
      if (!state.health) {
        state.healthError = true;
        state.healthLoaded = false;
      }
      updateModeBadge();
      if (!silent) {
        showToast(`健康检查失败：${error.message || '请检查后端服务'}`, 'error');
      }
      return null;
    } finally {
      window.clearTimeout(timer);
    }
  }

  function syncCountries(countries) {
    if (!els.targetCountry || !Array.isArray(countries) || !countries.length) return;
    const current = els.targetCountry.value;
    const unique = Array.from(new Set(countries.map((item) => String(item)).filter(Boolean)));
    if (!unique.length) return;
    els.targetCountry.innerHTML = unique.map((country) => `<option value="${escapeHtml(country)}">${escapeHtml(country)}</option>`).join('');
    if (unique.includes(current)) {
      els.targetCountry.value = current;
    } else if (unique.includes(getScenario().payload.target_country || DEMO.target_country)) {
      els.targetCountry.value = getScenario().payload.target_country || DEMO.target_country;
    } else {
      els.targetCountry.value = unique[0];
    }
  }

  async function handleModeBadgeClick() {
    const data = await loadHealth({ silent: false });
    if (data) {
      const info = getModeInfo();
      showToast(`${info.label} · ${info.detail}`, 'info', { duration: 3200 });
    }
  }

  /* ------------------------------------------------------------------------
     Form / demo / validation
     ------------------------------------------------------------------------ */
  function getScenario(scenarioId = state.activeScenario) {
    return SCENARIOS[scenarioId] || SCENARIOS[DEFAULT_SCENARIO];
  }

  function updateScenarioButtons() {
    const buttons = [...(els.scenarioButtons || []), ...(els.quickScenarioButtons || [])];
    if (!buttons.length) return;
    buttons.forEach((button) => {
      const active = button.dataset.scenario === state.activeScenario;
      button.classList.toggle('is-active', active);
      button.setAttribute('aria-pressed', String(active));
    });
    if (els.quickScenarioLabel) {
      const scenario = getScenario(state.activeScenario);
      els.quickScenarioLabel.textContent = scenario.short ? `${scenario.code ? `${scenario.code} · ` : ''}${scenario.short}` : scenario.demoSub;
    }
  }

  function setOutcomePreviewForScenario(scenario) {
    state.outcome = {
      lifecycle: 'preview',
      targetCountry: scenario.payload.target_country,
      compliance: asArray(scenario.compliancePreview).slice(),
      complianceCaptured: false,
      retail: null,
      b2b: null,
      runStatus: null
    };
    renderOutcomeSummary();
  }

  function applyScenario(scenarioId, { reveal = false, silent = false } = {}) {
    if (state.running) return;
    if (!els.productName) return;
    const scenario = getScenario(scenarioId);
    const payload = scenario.payload;
    const hadResults = hasRunResult();
    clearInvalidFields();
    ensureSelectOption(els.targetCountry, payload.target_country);
    ensureSelectOption(els.targetChannel, payload.target_channel);
    els.productName.value = payload.product_name;
    els.productDesc.value = payload.product_desc;
    els.costCny.value = String(payload.cost_cny);
    els.weightKg.value = String(payload.weight_kg);
    els.targetCountry.value = payload.target_country;
    els.targetChannel.value = payload.target_channel;
    els.demoMode.checked = payload.demo_mode !== false;
    els.buyerInquiry.value = payload.buyer_inquiry || '';
    state.activeScenario = scenario.id;
    updateScenarioButtons();
    setOutcomePreviewForScenario(scenario);
    updateContextBadge();
    updateModeBadge();
    renderSetupReadiness();
    renderSetupMarketHints();
    if (els.demoSubLabel) els.demoSubLabel.textContent = scenario.demoSub;
    if (els.demoBtn) {
      els.demoBtn.setAttribute('aria-label', `一键载入 Demo（${scenario.demoSub}）`);
      els.demoBtn.title = `一键载入 Demo（${scenario.demoSub}）`;
    }
    if (!silent) {
      resetWorkspace({ showEmpty: true });
      setRunState('idle', '待命');
      showToast(
        hadResults
          ? `${scenario.toast}；上一场景结果已清空，请用当前输入重新运行。`
          : scenario.toast,
        hadResults ? 'info' : 'success',
        { duration: hadResults ? 4200 : 3200 }
      );
    }
    if (reveal) {
      setContextOpen(true);
    }
  }

  function applyDemo(options = {}) {
    return applyScenario(state.activeScenario, options);
  }

  function ensureSelectOption(select, value) {
    if (!select) return;
    if (!Array.from(select.options).some((option) => option.value === value)) {
      const option = document.createElement('option');
      option.value = value;
      option.textContent = value;
      select.appendChild(option);
    }
  }

  function setContextOpen(open) {
    if (!els.contextPanel || !els.contextToggle) return;
    els.contextPanel.hidden = !open;
    els.contextToggle.setAttribute('aria-expanded', String(open));
  }

  function updateContextBadge() {
    if (!els.contextBadge || !els.buyerInquiry) return;
    const hasInquiry = Boolean(els.buyerInquiry.value.trim());
    els.contextBadge.textContent = hasInquiry ? '含询盘' : '自动生成';
    els.contextBadge.classList.toggle('is-empty', !hasInquiry);
    els.contextBadge.title = hasInquiry ? '已载入买家询盘' : '买家询盘留空，运行后由系统自动生成';
  }

  function clearInvalidFields() {
    if (!els.missionForm) return;
    $$('.field.is-invalid', els.missionForm).forEach((field) => field.classList.remove('is-invalid'));
  }

  function markInvalid(input, message) {
    if (input) {
      const field = input.closest('.field');
      if (field) field.classList.add('is-invalid');
    }
    return { input, message };
  }

  const OPTIONAL_BRIEF_FIELDS = {
    product_category: 's9ProductCategory',
    sku: 's9Sku',
    material: 's9Material',
    dimensions: 's9Dimensions',
    packaging: 's9Packaging',
    moq: 's9Moq',
    capacity: 's9Capacity',
    target_customer: 's9TargetCustomer',
    target_language: 's9TargetLanguage',
    destination_port: 's9DestinationPort',
    incoterm: 's9Incoterm',
    brand_tone: 's9BrandTone',
    price_position: 's9PricePosition',
    brand_style: 's9BrandStyle'
  };

  function readOptionalBrief() {
    const out = {};
    Object.entries(OPTIONAL_BRIEF_FIELDS).forEach(([key, id]) => {
      const node = document.getElementById(id);
      out[key] = node ? String(node.value || '').trim() : '';
    });
    return out;
  }

  function writeOptionalBrief(snapshot = {}) {
    Object.entries(OPTIONAL_BRIEF_FIELDS).forEach(([key, id]) => {
      const node = document.getElementById(id);
      if (node) node.value = String(snapshot[key] ?? '');
    });
  }

  function collectFormPayload() {
    clearInvalidFields();
    const invalid = [];
    const productName = els.productName.value.trim();
    if (!productName) invalid.push(markInvalid(els.productName, '产品名称'));

    const costRaw = els.costCny.value.trim();
    const cost = Number(costRaw);
    if (!costRaw) invalid.push(markInvalid(els.costCny, '出厂成本'));

    const weightRaw = els.weightKg.value.trim();
    const weight = Number(weightRaw);
    if (!weightRaw) invalid.push(markInvalid(els.weightKg, '单件重量'));

    if (!els.targetCountry.value) invalid.push(markInvalid(els.targetCountry, '目标市场'));
    if (!els.targetChannel.value) invalid.push(markInvalid(els.targetChannel, '目标渠道'));

    if (invalid.length) {
      const first = invalid[0];
      if (first.input) first.input.focus();
      showToast(`请先补全：${invalid.map((item) => item.message).join('、')}`, 'error', { duration: 2800 });
      return null;
    }

    const outOfRange = [];
    if (costRaw && (!Number.isFinite(cost) || cost <= 0 || cost > 1000000)) outOfRange.push('出厂成本');
    if (weightRaw && (!Number.isFinite(weight) || weight <= 0 || weight > 1000)) outOfRange.push('单件重量');
    if (outOfRange.length) {
      showToast(
        `检测到 ${outOfRange.join(' / ')} 越界：提交后由服务端自动校正，并在时间线与完成提示中说明`,
        'warning',
        { duration: 3400 }
      );
    }

    const buyerInquiry = els.buyerInquiry.value.trim();
    return {
      product_name: productName,
      product_desc: els.productDesc.value.trim(),
      cost_cny: Number.isFinite(cost) ? cost : costRaw,
      weight_kg: Number.isFinite(weight) ? weight : weightRaw,
      target_country: els.targetCountry.value,
      target_channel: els.targetChannel.value,
      buyer_inquiry: buyerInquiry || null,
      brand_logo_url: selectedAssetUrl('logo'),
      product_image_url: selectedAssetUrl('product'),
      demo_mode: Boolean(els.demoMode.checked),
      ...readOptionalBrief()
    };
  }

  /* ------------------------------------------------------------------------
     Input ↔ result synchronization
     ------------------------------------------------------------------------ */
  const STALE_FIELD_LABELS = {
    product_name: '产品名称',
    product_desc: '产品描述',
    cost_cny: '出厂成本',
    weight_kg: '单件重量',
    target_country: '目标市场',
    target_channel: '目标渠道',
    buyer_inquiry: '买家询盘',
    brand_logo_url: '品牌 Logo',
    product_image_url: '产品实拍图',
    demo_mode: '运行方式',
    ...Object.fromEntries(Object.keys(OPTIONAL_BRIEF_FIELDS).map((key) => [key, key]))
  };

  function normalizeSnapshotNumber(value) {
    const raw = value == null ? '' : String(value).trim();
    if (raw === '') return '';
    const num = Number(raw);
    return Number.isFinite(num) ? num : raw;
  }

  function snapshotFromPayload(payload = {}) {
    const snap = {
      product_name: String(payload.product_name || '').trim(),
      product_desc: String(payload.product_desc || '').trim(),
      cost_cny: normalizeSnapshotNumber(payload.cost_cny),
      weight_kg: normalizeSnapshotNumber(payload.weight_kg),
      target_country: String(payload.target_country || ''),
      target_channel: String(payload.target_channel || ''),
      buyer_inquiry: String(payload.buyer_inquiry || '').trim(),
      brand_logo_url: String(payload.brand_logo_url || ''),
      product_image_url: String(payload.product_image_url || ''),
      demo_mode: Boolean(payload.demo_mode)
    };
    Object.keys(OPTIONAL_BRIEF_FIELDS).forEach((key) => {
      snap[key] = String(payload[key] ?? '').trim();
    });
    return snap;
  }

  function snapshotFormInput() {
    if (!els.productName) return snapshotFromPayload({});
    const snap = {
      product_name: els.productName.value.trim(),
      product_desc: els.productDesc.value.trim(),
      cost_cny: normalizeSnapshotNumber(els.costCny.value),
      weight_kg: normalizeSnapshotNumber(els.weightKg.value),
      target_country: els.targetCountry.value,
      target_channel: els.targetChannel.value,
      buyer_inquiry: els.buyerInquiry.value.trim(),
      brand_logo_url: selectedAssetUrl('logo'),
      product_image_url: selectedAssetUrl('product'),
      demo_mode: Boolean(els.demoMode.checked)
    };
    Object.assign(snap, readOptionalBrief());
    return snap;
  }

  function diffSnapshotFields(current, last) {
    if (!current || !last) return [];
    return Object.keys(STALE_FIELD_LABELS).filter(
      (key) => String(current[key] ?? '') !== String(last[key] ?? '')
    );
  }

  function hasRunResult() {
    return Boolean(state.artifacts && Object.keys(state.artifacts).length > 0);
  }

  function updateStaleNotice() {
    if (!els.staleNotice) return;
    const current = snapshotFormInput();
    const changed = state.lastRunInput ? diffSnapshotFields(current, state.lastRunInput) : [];
    const show = Boolean(state.lastRunInput && hasRunResult() && changed.length && !state.running);
    els.staleNotice.hidden = !show;
    if (els.outcomeRibbon) els.outcomeRibbon.classList.toggle('is-stale', show);
    if (!show) return;
    const scenario = getScenario(state.lastRunScenarioId || state.activeScenario);
    const timeText = state.lastRunAt ? ` · ${formatShortDateTime(new Date(state.lastRunAt).toISOString())}` : '';
    els.staleTitle.textContent = `当前输入已修改，下方仍显示上一次运行（${scenario.short}${timeText}）的结果`;
    els.staleSummary.textContent = `变更项：${changed.map((key) => STALE_FIELD_LABELS[key] || key).join('、')}。重新运行后才会按当前输入生成新结果。`;
  }

  function restoreLastRunInput() {
    if (!state.lastRunInput || state.running) return;
    const snap = state.lastRunInput;
    clearInvalidFields();
    ensureSelectOption(els.targetCountry, snap.target_country);
    ensureSelectOption(els.targetChannel, snap.target_channel);
    els.productName.value = snap.product_name;
    els.productDesc.value = snap.product_desc;
    els.costCny.value = String(snap.cost_cny);
    els.weightKg.value = String(snap.weight_kg);
    els.targetCountry.value = snap.target_country;
    els.targetChannel.value = snap.target_channel;
    els.demoMode.checked = Boolean(snap.demo_mode);
    els.buyerInquiry.value = snap.buyer_inquiry;
    writeOptionalBrief(snap);
    const logoAsset = asArray(state.assets).find((item) => item.kind === 'logo' && item.url === snap.brand_logo_url);
    const productAsset = asArray(state.assets).find((item) => item.kind === 'product' && item.url === snap.product_image_url);
    state.selectedLogoId = logoAsset ? logoAsset.id : '';
    state.selectedProductId = productAsset ? productAsset.id : '';
    renderAssetPickers();
    if (state.lastRunScenarioId) state.activeScenario = state.lastRunScenarioId;
    updateScenarioButtons();
    updateContextBadge();
    updateModeBadge();
    updateStaleNotice();
    showToast('已恢复上一次运行的输入，下方结果与之对应', 'success', { duration: 2600 });
  }

  function handleStaleRerun() {
    if (state.running) return;
    handleStart();
  }

  function applyFormSnapshot(snapshot = {}) {
    if (!els.productName || state.running) return false;
    const snap = snapshot || {};
    clearInvalidFields();
    if (snap.target_country) ensureSelectOption(els.targetCountry, snap.target_country);
    if (snap.target_channel) ensureSelectOption(els.targetChannel, snap.target_channel);
    if (snap.product_name != null) els.productName.value = snap.product_name;
    if (snap.product_desc != null) els.productDesc.value = snap.product_desc;
    if (snap.cost_cny != null) els.costCny.value = String(snap.cost_cny);
    if (snap.weight_kg != null) els.weightKg.value = String(snap.weight_kg);
    if (snap.target_country) els.targetCountry.value = snap.target_country;
    if (snap.target_channel) els.targetChannel.value = snap.target_channel;
    if (snap.demo_mode != null) els.demoMode.checked = Boolean(snap.demo_mode);
    if (snap.buyer_inquiry != null) els.buyerInquiry.value = snap.buyer_inquiry;
    writeOptionalBrief(snap);
    if (snap.brand_logo_url !== undefined) {
      const logo = asArray(state.assets).find((item) => item.kind === 'logo' && item.url === snap.brand_logo_url);
      state.selectedLogoId = logo ? logo.id : '';
    }
    if (snap.product_image_url !== undefined) {
      const product = asArray(state.assets).find((item) => item.kind === 'product' && item.url === snap.product_image_url);
      state.selectedProductId = product ? product.id : '';
    }
    renderAssetPickers();
    updateContextBadge();
    updateStaleNotice();
    renderSetupReadiness();
    return true;
  }

  function handleDemoClick() {
    if (state.running) return;
    applyDemo({ reveal: true, silent: false });
  }

  function clearInquiry() {
    if (state.running) return;
    els.buyerInquiry.value = '';
    updateContextBadge();
    updateStaleNotice();
    els.buyerInquiry.focus();
    showToast('已清空买家询盘，本次运行将由询盘成交官按目标市场自动生成', 'info', { duration: 2800 });
  }

  function setFormDisabled(disabled) {
    [els.productName, els.productDesc, els.costCny, els.weightKg, els.targetCountry, els.targetChannel, els.demoMode, els.buyerInquiry, els.clearInquiryBtn].forEach((control) => {
      if (control) control.disabled = disabled;
    });
    [...(els.scenarioButtons || []), ...(els.quickScenarioButtons || [])].forEach((button) => {
      button.disabled = disabled;
    });
  }

  function setStartLoading(loading) {
    if (!els.startBtn) return;
    els.startBtn.classList.toggle('is-loading', loading);
    els.startBtn.disabled = loading;
    els.stopBtn.disabled = !loading;
    if (els.resetTaskBtn) els.resetTaskBtn.disabled = loading;
    els.demoBtn.disabled = loading;
    els.startBtnLabel.textContent = loading ? '协同运行中…' : '启动多 Agent 协同';
    updateResetControls();
  }

  /* ------------------------------------------------------------------------
     Run state / team / pipeline / debate bar
     ------------------------------------------------------------------------ */
  function setRunState(kind, label) {
    if (!els.runState) return;
    els.runState.dataset.state = kind;
    els.runStateLabel.textContent = label;
    if (els.globalRunBadge) els.globalRunBadge.dataset.state = kind;
    if (els.globalRunStateLabel) els.globalRunStateLabel.textContent = label;
    if (els.mainNav) els.mainNav.dataset.running = String(kind === 'running');
  }

  function resetAgents() {
    TEAM_AGENT_IDS.forEach((agentId) => setAgentState(agentId, 'idle'));
  }

  function setAgentState(agentId, agentState) {
    const card = els.teamCards[agentId];
    if (!card) return;
    card.dataset.state = agentState;
    const textEl = $('.agent-status-text', card);
    if (textEl) textEl.textContent = TEAM_STATUS_LABELS[agentState] || agentState;
  }

  function relaxThinkingAgents() {
    TEAM_AGENT_IDS.forEach((agentId) => {
      const card = els.teamCards[agentId];
      if (card && card.dataset.state === 'thinking') setAgentState(agentId, 'idle');
    });
  }

  function markAllAgentsDone() {
    TEAM_AGENT_IDS.forEach((agentId) => setAgentState(agentId, 'done'));
  }

  function markStageDone(index) {
    if (index >= 0 && index < state.stagesDone.length) state.stagesDone[index] = true;
  }

  function setStage(index) {
    state.stage = Math.max(0, Math.min(6, index));
    renderPipeline();
  }

  function renderPipeline() {
    if (!els.pipeline) return;
    const allDone = state.stagesDone.every(Boolean);
    const activeIndex = !state.running || state.stage >= 6 || allDone ? -1 : state.stage;
    els.pipeNodes.forEach((node) => {
      const index = Number(node.dataset.stage);
      node.classList.toggle('is-done', Boolean(state.stagesDone[index]));
      node.classList.toggle('is-active', index === activeIndex);
    });
    const progress = Math.min(100, (Math.max(state.stage, 0) / 6) * 100);
    els.pipeline.style.setProperty('--pipeline-progress', `${progress}%`);
    els.pipeline.setAttribute('aria-valuenow', String(Math.min(6, Math.max(state.stage, 0))));
  }

  function updateDebateBar() {
    if (!els.debateBar) return;
    const phase = state.debate.phase;
    let visualState = 'idle';
    let textHtml = '等待合规官审查 v1 初稿';
    let showChain = false;
    let v1Label = 'v1';
    let v2Label = 'v2';

    const reject = state.lastReject;
    const pass = state.lastPass;

    if (phase === 'watching') {
      visualState = 'watching';
      textHtml = '合规官正在独立检索规则并扫描 <strong>v1 初稿</strong>';
      showChain = true;
      v1Label = 'v1';
      v2Label = 'v2';
    } else if (phase === 'rejected') {
      visualState = 'rejected';
      const violationCount = reject ? (reject.violations.length || reject.counts.violations || 0) : 0;
      const missingCount = reject ? (reject.missing.length || reject.counts.missing || 0) : 0;
      const version = reject?.version || 'v1';
      textHtml = `合规官拦截 <strong>${escapeHtml(version)} 初稿</strong> · ${violationCount} 项违规 / ${missingCount} 项缺失披露`;
      showChain = true;
      v1Label = `${version} 打回`;
      v2Label = 'v2 待修订';
    } else if (phase === 'revising') {
      visualState = 'watching';
      textHtml = 'LocalizationStudio 正在按驳回意见修订 <strong>v2</strong>';
      showChain = true;
      v1Label = 'v1 打回';
      v2Label = 'v2 修订中';
    } else if (phase === 'v2ready') {
      visualState = 'watching';
      textHtml = '<strong>v2 修订版</strong>已生成 · 等待合规官复审';
      showChain = true;
      v1Label = 'v1 打回';
      v2Label = 'v2 待复审';
    } else if (phase === 'rereview') {
      visualState = 'watching';
      textHtml = '合规官正在复审 <strong>v2 修订版</strong>';
      showChain = true;
      v1Label = 'v1 打回';
      v2Label = 'v2 复核中';
    } else if (phase === 'passed') {
      visualState = 'passed';
      const fixedCount = pass?.fixedCount ?? (reject ? reject.violations.length + reject.missing.length : 0);
      const version = pass?.version || 'v2';
      textHtml = `<strong>${escapeHtml(version)} 复审通过</strong> · 上一轮 ${fixedCount} 项问题全部修复`;
      showChain = true;
      v1Label = 'v1 打回';
      v2Label = 'v2 通过';
    }

    els.debateBar.dataset.state = visualState;
    els.debateText.innerHTML = textHtml;
    els.debateChain.classList.toggle('is-visible', showChain);
    els.debateChain.innerHTML = showChain
      ? `<span class="chain-v1">${escapeHtml(v1Label)}</span><span class="chain-arrow">→</span><span class="chain-v2">${escapeHtml(v2Label)}</span>`
      : '';
    const canJump = Boolean(state.lastReject || state.lastPass);
    els.debateJump.hidden = !canJump;
    els.debateJump.title = state.debate.passed ? '定位到复审通过记录' : '定位到驳回记录';
    els.debateJump.setAttribute('aria-label', els.debateJump.title);
  }

  function focusTimelineNode(target) {
    if (!target) return;
    // Align the top of tall debate cards with the timeline top so the headline
    // ("合规官拦截打回" / "复审通过") is never scrolled out of view.
    const timelineRect = els.timeline.getBoundingClientRect();
    const targetRect = target.getBoundingClientRect();
    const top = els.timeline.scrollTop + (targetRect.top - timelineRect.top) - 4;
    els.timeline.scrollTo({ top: Math.max(0, top), behavior: 'smooth' });
    target.classList.add('is-highlight');
    window.setTimeout(() => target.classList.remove('is-highlight'), 1800);
  }

  function jumpToDebate() {
    const target = state.debate.passed ? (state.passNode || state.rejectNode) : (state.rejectNode || state.passNode);
    focusTimelineNode(target);
  }

  /* ------------------------------------------------------------------------
     Lead inbox: real local lead capture + view/export
     ------------------------------------------------------------------------ */
  function updateLeadCount() {
    if (!els.leadCount) return;
    const count = state.leads && Array.isArray(state.leads.leads) ? state.leads.leads.length : 0;
    els.leadCount.textContent = String(count);
  }

  async function loadLeads({ silent = true, render = false } = {}) {
    state.leadsLoading = true;
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 9000);
    try {
      const response = await fetch(API.leads, { cache: 'no-store', signal: controller.signal });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json();
      state.leads = data;
      state.leadsLoading = false;
      updateLeadCount();
      if (render || state.leadsOpen) renderLeads();
      return data;
    } catch (error) {
      state.leadsLoading = false;
      if (state.leadsOpen) renderLeadsError(error.message);
      if (!silent) showToast(`读取线索失败：${error.message || '请检查后端'}`, 'error');
      return null;
    } finally {
      window.clearTimeout(timer);
    }
  }

  function leadChip(label, value) {
    const textValue = String(value || '').trim();
    if (!textValue) return '';
    return `<span class="lead-chip">${escapeHtml(label)}：${escapeHtml(textValue)}</span>`;
  }

  function leadNextAction(lead) {
    const message = text(lead.message);
    const quantityText = text(lead.quantity);
    const quantity = Number(String(quantityText).replace(/[^\d.]/g, ''));
    const actions = [];
    if (/compliance|conformity|certificate|fcc|ce\b|测试|认证|合规|报告|文件/i.test(message)) {
      actions.push('先发合规文件、测试报告与符合性声明清单');
    }
    if (Number.isFinite(quantity) && quantity >= 500) {
      actions.push(`按 ${formatNumber(quantity, 0)} 件档准备 CIF 阶梯报价与交期`);
    } else if (!quantityText || quantityText === '—') {
      actions.push('先确认数量、目的港、认证要求与期望交期');
    } else if (Number.isFinite(quantity) && quantity < 100) {
      actions.push('先按样品 / 小批试单核算，确认样品费与运费承担');
    }
    if (/sample|样品/i.test(message)) actions.push('确认样品费、寄样地址与样品交期');
    if (!actions.length) actions.push('24h 内回复：确认数量、目的港、认证与交期');
    actions.push('将来源、报价版本与复盘写入跟进表');
    return actions.join('；') + '。';
  }

  function leadCardHtml(raw) {
    const lead = asObject(raw);
    const name = text(lead.name, '未填写姓名');
    const email = text(lead.email, '');
    const quantity = text(lead.quantity, '—');
    const message = text(lead.message, '').trim();
    const created = lead.created_at ? formatDateTime(lead.created_at) : '';
    const chips = [
      leadChip('产品', lead.product_name),
      leadChip('市场', lead.target_country),
      leadChip('语言', lead.language),
      leadChip('版本', lead.landing_version),
      leadChip('来源', lead.source),
    ]
      .filter(Boolean)
      .join('');
    return `
      <article class="lead-card" data-lead-id="${escapeHtml(text(lead.id, ''))}">
        <div class="lead-main">
          <div class="lead-name">${escapeHtml(name)}</div>
          ${email ? `<a class="lead-email" href="mailto:${escapeHtml(email)}">${escapeHtml(email)}</a>` : ''}
          <div class="lead-meta">${chips}</div>
        </div>
        <div class="lead-message">${message ? escapeHtml(message) : '<span class="lead-chip">未填写留言</span>'}</div>
        <div class="lead-aside">
          <div class="lead-quantity">数量：${escapeHtml(quantity)}</div>
          <div class="lead-id">${escapeHtml(text(lead.id, ''))}</div>
          ${created ? `<div class="lead-id">${escapeHtml(created)}</div>` : ''}
        </div>
        <div class="lead-next"><span>NEXT · 建议跟进</span>${escapeHtml(leadNextAction(lead))}</div>
      </article>`;
  }

  function renderLeads() {
    const data = asObject(state.leads);
    const leads = asArray(data.leads).slice().reverse();
    updateDealsKpis();
    updateWorkbenchOverview();
    if (els.leadsSummary) {
      const updated = data.updated_at ? ` · 最近更新 ${formatDateTime(data.updated_at)}` : '';
      els.leadsSummary.textContent = `共 ${leads.length} 条线索${updated}`;
    }
    if (els.leadsExportCsv) els.leadsExportCsv.disabled = !leads.length;
    if (els.leadsExportJson) els.leadsExportJson.disabled = !leads.length;
    if (!els.leadsBody) return;
    if (!leads.length) {
      els.leadsBody.innerHTML = `
        <div class="leads-empty">
          <strong>还没有线索</strong>
          <span>运行工作流后，在独立站 07 节填写姓名、邮箱、数量与留言并点击发送；线索会真实保存到这里，可导出跟进。</span>
        </div>`;
      return;
    }
    els.leadsBody.innerHTML = `<div class="lead-list">${leads.map(leadCardHtml).join('')}</div>`;
  }

  function renderLeadsLoading() {
    if (els.leadsSummary) els.leadsSummary.textContent = '正在读取线索…';
    if (els.leadsBody) {
      els.leadsBody.innerHTML = '<div class="drawer-loading"><span class="spinner"></span>正在读取线索…</div>';
    }
  }

  function renderLeadsError(message) {
    if (els.leadsSummary) els.leadsSummary.textContent = '线索读取失败';
    if (els.leadsBody) {
      els.leadsBody.innerHTML = `
        <div class="leads-empty">
          <strong>暂时无法读取线索</strong>
          <span>${escapeHtml(message || '请检查后端服务')}</span>
          <button class="btn-paper" type="button" data-leads-retry>重新读取</button>
        </div>`;
    }
  }

  function setLeadsOpen(open) {
    // Step 7: 线索已经进入独立的「报价与线索」页面，不再使用弹窗。
    if (els.leadsModal) els.leadsModal.hidden = !open;
  }

  function openLeads() {
    if (state.currentPage === 'deals') {
      loadLeads({ silent: true, render: true });
      return;
    }
    navigateTo('deals');
  }

  function closeLeads() {
    if (state.currentPage === 'deals') navigateTo('workbench');
  }

  function csvEscape(value) {
    let textValue = String(value == null ? '' : value);
    if (/^[=+\-@]/.test(textValue)) textValue = `'${textValue}`;
    return `"${textValue.replace(/"/g, '""')}"`;
  }

  function downloadLocalFile(content, filename, mime) {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = filename;
    anchor.style.display = 'none';
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 5000);
  }

  function exportLeads(format) {
    const leads = asArray(asObject(state.leads).leads);
    if (!leads.length) {
      showToast('暂无可导出的线索；请先在独立站表单提交一条询盘', 'warning', { duration: 3000 });
      return;
    }
    const stamp = new Date().toISOString().slice(0, 19).replace(/[-:T]/g, '');
    if (format === 'json') {
      const payload = { exported_at: new Date().toISOString(), count: leads.length, leads };
      downloadLocalFile(
        `${JSON.stringify(payload, null, 2)}\n`,
        `${WORK_FILE_PREFIX}_线索记录_${stamp}.json`,
        'application/json;charset=utf-8'
      );
    } else {
      const headers = ['线索编号', '提交时间', '姓名', '邮箱', '数量/兴趣', '留言', '产品', '目标市场', '语言', '落地页版本', '运行ID', '来源'];
      const rows = leads.map((raw) => {
        const lead = asObject(raw);
        return [
          lead.id, lead.created_at, lead.name, lead.email, lead.quantity, lead.message,
          lead.product_name, lead.target_country, lead.language, lead.landing_version, lead.run_id, lead.source,
        ].map(csvEscape).join(',');
      });
      const csv = `\ufeff${headers.map(csvEscape).join(',')}\r\n${rows.join('\r\n')}\r\n`;
      downloadLocalFile(csv, `${WORK_FILE_PREFIX}_线索记录_${stamp}.csv`, 'text/csv;charset=utf-8');
    }
    showToast(`已导出 ${leads.length} 条线索`, 'success', { duration: 2400 });
  }

  async function refreshLeads() {
    if (!els.leadsRefresh) return;
    els.leadsRefresh.disabled = true;
    const data = await loadLeads({ silent: false, render: true });
    els.leadsRefresh.disabled = false;
    if (data) showToast('线索已刷新', 'success', { duration: 2000 });
  }

  async function saveLeadFromLanding(sourceWindow, requestId, payload) {
    const raw = asObject(payload);
    const landingArtifact = getDisplayArtifact('landing_page');
    const country = state.lastRunInput?.target_country || state.outcome?.targetCountry || '';
    const body = {
      name: String(raw.name || '').trim(),
      email: String(raw.email || '').trim(),
      quantity: String(raw.quantity || '').trim(),
      message: String(raw.message || '').trim().slice(0, 2000),
      product_name: String(state.lastRunInput?.product_name || '').trim(),
      target_country: String(country || ''),
      language: COUNTRY_LANGUAGE_CODES[country] || '',
      landing_version: landingArtifact?.version || '',
      run_id: String(state.completion?.run_id || ''),
      source: 'landing_page'
    };
    let ok = false;
    let message = '';
    let lead = null;
    try {
      const response = await fetch(API.leads, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
      });
      const result = await response.json().catch(() => ({}));
      if (!response.ok) {
        const detail = result?.detail;
        throw new Error(typeof detail === 'string' ? detail : `HTTP ${response.status}`);
      }
      ok = true;
      lead = result.lead || null;
      message = result.message || '线索已保存';
    } catch (error) {
      message = error.message || '线索保存失败';
    }
    try {
      if (sourceWindow && typeof sourceWindow.postMessage === 'function') {
        sourceWindow.postMessage({ type: 'ofo:lead:result', requestId, ok, lead, message }, '*');
      }
    } catch (error) {
      /* iframe 已切换时忽略回执 */
    }
    if (ok) {
      await loadLeads({ silent: true, render: state.leadsOpen });
      showToast(`新线索已保存：${body.name} · ${body.email}`, 'success', { duration: 3200 });
    } else {
      showToast(`线索保存失败：${message}`, 'error', { duration: 3600 });
    }
  }

  function handleLandingMessage(event) {
    if (!els.landingFrame || event.source !== els.landingFrame.contentWindow) return;
    const data = asObject(event.data);
    if (data.type !== 'ofo:lead:submit' || !data.requestId) return;
    saveLeadFromLanding(event.source, String(data.requestId), asObject(data.payload));
  }

  /* ------------------------------------------------------------------------
     Brand / product asset uploads (local only)
     ------------------------------------------------------------------------ */
  function setAssetStatus(message, isError = false) {
    if (!els.assetStatus) return;
    els.assetStatus.textContent = message || '';
    els.assetStatus.classList.toggle('is-error', !!isError);
  }

  function selectedAssetUrl(kind) {
    const id = kind === 'logo' ? state.selectedLogoId : state.selectedProductId;
    const asset = asArray(state.assets).find((item) => item.id === id && item.kind === kind);
    return asset?.url || '';
  }

  function assetSelectFor(kind) {
    return kind === 'logo' ? els.logoAssetSelect : els.productAssetSelect;
  }

  function assetPreviewFor(kind) {
    return kind === 'logo' ? els.logoAssetPreview : els.productAssetPreview;
  }

  function assetMetaFor(kind) {
    return kind === 'logo' ? els.logoAssetMeta : els.productAssetMeta;
  }

  function renderAssetPicker(kind) {
    const select = assetSelectFor(kind);
    if (!select) return;
    const selectedId = kind === 'logo' ? state.selectedLogoId : state.selectedProductId;
    const list = asArray(state.assets).filter((item) => item.kind === kind);
    const fallbackLabel = kind === 'logo' ? '使用内置视觉（01 标记）' : '使用内置视觉（SVG 插画）';
    select.innerHTML = '';
    const fallback = document.createElement('option');
    fallback.value = '';
    fallback.textContent = fallbackLabel;
    select.appendChild(fallback);
    list.forEach((asset) => {
      const option = document.createElement('option');
      option.value = asset.id;
      option.textContent = `${asset.filename || 'image'} · ${Math.max(1, Math.round(Number(asset.size || 0) / 1024))} KB`;
      select.appendChild(option);
    });
    const current = list.find((item) => item.id === selectedId);
    const activeId = current ? current.id : '';
    if (kind === 'logo') state.selectedLogoId = activeId;
    else state.selectedProductId = activeId;
    select.value = activeId;
    const preview = assetPreviewFor(kind);
    const meta = assetMetaFor(kind);
    if (preview) {
      preview.innerHTML = current
        ? `<img src="${escapeHtml(current.url)}" alt="${kind === 'logo' ? '品牌 Logo' : '产品实拍图'}预览">`
        : `<span class="asset-fallback">${kind === 'logo' ? '01' : 'SVG'}</span>`;
    }
    if (meta) {
      meta.textContent = current
        ? `已选择：${current.filename || current.id}`
        : (kind === 'logo' ? '未上传：使用内置 01 标记' : '未上传：使用内置 SVG 视觉');
    }
    renderSetupReadiness();
  }

  function renderAssetPickers() {
    renderAssetPicker('logo');
    renderAssetPicker('product');
  }

  async function loadAssets({ silent = true, render = true } = {}) {
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 9000);
    try {
      const response = await fetch(API.assets, { cache: 'no-store', signal: controller.signal });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json();
      state.assets = asArray(data.assets).filter((item) => ['logo', 'product'].includes(item.kind));
      if (render) renderAssetPickers();
      return state.assets;
    } catch (error) {
      if (!silent) showToast(`读取素材库失败：${error.message || '请检查后端'}`, 'error');
      if (render) renderAssetPickers();
      return null;
    } finally {
      window.clearTimeout(timer);
    }
  }

  function readFileAsDataURL(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result || ''));
      reader.onerror = () => reject(new Error('读取图片失败'));
      reader.readAsDataURL(file);
    });
  }

  async function handleAssetUpload(kind, input) {
    if (state.assetUploading || !input || !input.files || !input.files[0]) return;
    const file = input.files[0];
    const allowed = ['image/png', 'image/jpeg', 'image/webp'];
    if (!allowed.includes(file.type)) {
      setAssetStatus('仅支持 PNG / JPEG / WebP 图片，请重新选择', true);
      input.value = '';
      return;
    }
    if (file.size > 4 * 1024 * 1024) {
      setAssetStatus('图片不能超过 4 MB，请压缩后重试', true);
      input.value = '';
      return;
    }
    state.assetUploading = true;
    setAssetStatus('正在上传并保存到本地素材库…', false);
    try {
      const dataUrl = await readFileAsDataURL(file);
      const base64 = String(dataUrl).split(',')[1] || '';
      const response = await fetch(API.assets, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ kind, filename: file.name, mime: file.type, data_base64: base64 })
      });
      const record = await response.json().catch(() => ({}));
      if (!response.ok) {
        const detail = record?.detail;
        throw new Error(typeof detail === 'string' ? detail : `HTTP ${response.status}`);
      }
      if (kind === 'logo') state.selectedLogoId = record.id;
      else state.selectedProductId = record.id;
      if (!asArray(state.assets).some((item) => item.id === record.id)) {
        state.assets = [record, ...asArray(state.assets)];
      }
      await loadAssets({ silent: true });
      setAssetStatus(`已上传并选中：${record.filename || file.name}。独立站与营销物料将使用该图片。`, false);
      showToast(`素材已上传：${record.filename || file.name}`, 'success', { duration: 2400 });
      updateStaleNotice();
    } catch (error) {
      setAssetStatus(`上传失败：${error.message || '请检查图片格式或后端服务'}`, true);
      showToast(`素材上传失败：${error.message || '请重试'}`, 'error', { duration: 3200 });
    } finally {
      state.assetUploading = false;
      input.value = '';
    }
  }

  function clearAssetSelection(kind) {
    if (kind === 'logo') state.selectedLogoId = '';
    else state.selectedProductId = '';
    renderAssetPicker(kind);
    setAssetStatus(kind === 'logo' ? '品牌 Logo 已改用内置 01 标记。' : '产品图已改用内置 SVG 视觉。', false);
    updateStaleNotice();
  }

  /* ------------------------------------------------------------------------
     Memory drawer
     ------------------------------------------------------------------------ */
  function openMemory() {
    if (state.currentPage === 'memory') {
      loadMemory({ silent: true, render: true });
      return;
    }
    navigateTo('memory');
  }

  function closeMemory() {
    if (state.resetConfirmOpen) hideResetConfirm({ restoreFocus: false });
    if (state.currentPage === 'memory') navigateTo('workbench');
  }

  async function refreshMemory() {
    if (!els.memoryRefresh) return;
    els.memoryRefresh.disabled = true;
    const data = await loadMemory({ silent: false, render: true });
    els.memoryRefresh.disabled = false;
    if (data) showToast('长期记忆已刷新', 'success', { duration: 2200 });
  }

  function updateResetControls() {
    if (!els.memoryResetBtn) return;
    const disabled = state.running || state.resettingMemory;
    els.memoryResetBtn.disabled = disabled;
    els.memoryResetBtn.title = state.running
      ? '协同运行中不可重置，请先停止或等待本轮完成'
      : '将长期记忆恢复为初始演示种子（历史 1 条 · 踩坑 3 条 · 策略 3 条）';
    if (state.running && state.resetConfirmOpen) {
      hideResetConfirm({ restoreFocus: false });
    }
  }

  function showResetConfirm() {
    if (!els.resetConfirm || state.resettingMemory) return;
    if (state.running) {
      showToast('协同运行中不可重置演示记忆，请先停止或等待本轮完成', 'warning', { duration: 3000 });
      return;
    }
    state.resetConfirmOpen = true;
    els.resetConfirm.hidden = false;
    if (els.memoryResetBtn) els.memoryResetBtn.setAttribute('aria-expanded', 'true');
    if (els.resetConfirmBtn) {
      els.resetConfirmBtn.disabled = false;
      els.resetConfirmBtn.textContent = '确认重置';
    }
    if (els.resetCancelBtn) els.resetCancelBtn.disabled = false;
    window.setTimeout(() => {
      if (els.resetCancelBtn) els.resetCancelBtn.focus({ preventScroll: true });
    }, 30);
  }

  function hideResetConfirm({ restoreFocus = false } = {}) {
    if (!els.resetConfirm) return;
    if (!els.resetConfirm.hidden) els.resetConfirm.hidden = true;
    state.resetConfirmOpen = false;
    if (els.memoryResetBtn) els.memoryResetBtn.setAttribute('aria-expanded', 'false');
    if (restoreFocus && els.memoryResetBtn && !els.memoryResetBtn.disabled) {
      els.memoryResetBtn.focus({ preventScroll: true });
    }
  }

  async function confirmResetMemory() {
    if (state.resettingMemory) return;
    if (state.running) {
      hideResetConfirm({ restoreFocus: true });
      showToast('协同运行中不可重置演示记忆，请先停止或等待本轮完成', 'warning', { duration: 3000 });
      return;
    }
    state.resettingMemory = true;
    updateResetControls();
    if (els.memoryResetBtn) els.memoryResetBtn.disabled = true;
    if (els.memoryRefresh) els.memoryRefresh.disabled = true;
    if (els.resetConfirmBtn) {
      els.resetConfirmBtn.disabled = true;
      els.resetConfirmBtn.textContent = '重置中…';
    }
    if (els.resetCancelBtn) els.resetCancelBtn.disabled = true;
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 12000);
    try {
      const response = await fetch(API.memoryReset, {
        method: 'POST',
        headers: { Accept: 'application/json' },
        signal: controller.signal,
        cache: 'no-store'
      });
      let data = null;
      try {
        data = await response.json();
      } catch (parseError) {
        data = null;
      }
      if (!response.ok) {
        const detail = apiErrorText(data) || `HTTP ${response.status}`;
        throw new Error(detail);
      }
      const snapshot = asObject(data?.snapshot);
      if (snapshot && Array.isArray(snapshot.interaction_history)) {
        state.memory = snapshot;
        updateMemoryCountFromSnapshot(snapshot);
        setMemoryFooter(snapshot.updated_at);
        if (state.memoryOpen) renderMemory(snapshot);
      } else {
        await loadMemory({ silent: true, render: state.memoryOpen });
      }
      hideResetConfirm({ restoreFocus: false });
      showToast(data?.message || '演示记忆已重置为初始种子', 'success', { duration: 3800 });
      renderOutcomeSummary();
      window.setTimeout(() => {
        if (state.memoryOpen && els.memoryResetBtn) els.memoryResetBtn.focus({ preventScroll: true });
      }, 50);
      if (els.sumMemoryBtn) {
        els.sumMemoryBtn.classList.remove('is-memory-pulse');
        void els.sumMemoryBtn.offsetWidth;
        els.sumMemoryBtn.classList.add('is-memory-pulse');
        window.setTimeout(() => {
          if (els.sumMemoryBtn) els.sumMemoryBtn.classList.remove('is-memory-pulse');
        }, 720);
      }
      loadHealth({ silent: true });
    } catch (error) {
      const message = error?.name === 'AbortError'
        ? '重置请求超时，请稍后重试'
        : (error?.message || '未知错误');
      showToast(`重置演示记忆失败：${message}`, 'error', { duration: 3800 });
      if (els.resetConfirmBtn) els.resetConfirmBtn.textContent = '重试';
    } finally {
      window.clearTimeout(timer);
      state.resettingMemory = false;
      if (els.resetConfirmBtn) els.resetConfirmBtn.disabled = false;
      if (els.resetCancelBtn) els.resetCancelBtn.disabled = false;
      if (els.memoryRefresh) els.memoryRefresh.disabled = false;
      updateResetControls();
    }
  }

  function renderMemoryLoading() {
    els.memoryStats.innerHTML = '';
    els.memoryContent.innerHTML = '<div class="drawer-loading"><span class="spinner"></span>正在读取长期记忆…</div>';
  }

  function renderMemoryError(message) {
    els.memoryStats.innerHTML = '';
    els.memoryContent.innerHTML = `
      <div class="mem-error">
        <div>读取长期记忆失败：${escapeHtml(message || '请检查 /api/memory 是否可用')}</div>
        <div style="margin-top:10px"><button class="text-btn" type="button" data-memory-retry>重新读取</button></div>
      </div>`;
  }

  function setMemoryFooter(updatedAt) {
    if (!els.memoryStoragePath) return;
    const path = state.health?.memory?.storage_path || 'backend/data/memory_db.json';
    const file = String(path).split(/[\\/]/).filter(Boolean).pop() || path;
    const when = updatedAt ? formatShortDateTime(updatedAt) : '';
    els.memoryStoragePath.textContent = when ? `${file} · 更新 ${when}` : file;
    els.memoryStoragePath.title = path;
  }

  function updateMemoryCountFromSnapshot(data) {
    if (!data) return;
    const histories = asArray(data.interaction_history);
    if (els.memoryCount) els.memoryCount.textContent = String(histories.length);
    renderOutcomeSummary();
  }

  async function loadMemory({ silent = true, render = false } = {}) {
    state.memoryLoading = true;
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 9000);
    try {
      const response = await fetch(API.memory, { cache: 'no-store', signal: controller.signal });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json();
      state.memory = data;
      state.memoryLoading = false;
      updateMemoryCountFromSnapshot(data);
      setMemoryFooter(data.updated_at);
      if (render || state.memoryOpen) renderMemory(data);
      return data;
    } catch (error) {
      state.memoryLoading = false;
      if (render || state.memoryOpen) {
        if (!state.memory) renderMemoryError(error.message);
      }
      if (!silent) showToast(`读取长期记忆失败：${error.message || '请检查后端'}`, 'error');
      return null;
    } finally {
      window.clearTimeout(timer);
    }
  }

  function renderMemory(data) {
    if (!data) return;
    const brand = asObject(data.brand_genome);
    const prefs = asObject(data.market_preferences);
    const pitfalls = asArray(data.pitfalls);
    const strategies = asArray(data.winning_strategies);
    const histories = asArray(data.interaction_history);
    const markets = asArray(prefs.priority_markets);

    els.memoryCount.textContent = String(histories.length);
    els.memoryStats.innerHTML = [
      { num: histories.length, label: '历史复盘' },
      { num: pitfalls.length, label: '踩坑档案' },
      { num: strategies.length, label: '验证策略' },
      { num: markets.length, label: '优先市场' }
    ].map((item) => `
      <div class="mem-stat">
        <div class="mem-stat-num">${escapeHtml(item.num)}</div>
        <div class="mem-stat-label">${escapeHtml(item.label)}</div>
      </div>`).join('');

    const sections = [
      renderBrandSection(brand),
      renderMarketSection(prefs),
      renderPitfallsSection(pitfalls),
      renderStrategiesSection(strategies),
      renderHistorySection(histories),
      `<details class="raw-json-details"><summary>查看原始 JSON / RAW MEMORY SNAPSHOT</summary><pre>${escapeHtml(safeJson(data))}</pre></details>`
    ];
    els.memoryContent.innerHTML = sections.join('');
    setMemoryFooter(data.updated_at);
  }

  function memoryTagChips(entry) {
    const tags = asArray(asObject(entry).tags)
      .map((tag) => String(tag || '').trim())
      .filter(Boolean)
      .slice(0, 8);
    if (!tags.length) return '';
    return `<div class="mem-tags" aria-label="记忆标签">${tags.map((tag) => `<span class="mem-tag">#${escapeHtml(tag)}</span>`).join('')}</div>`;
  }

  function memoryReuseAdvice(entry) {
    const record = asObject(entry);
    const advice = text(record.reuse_advice, '').trim();
    if (!advice) return '';
    return `
      <div class="mem-reuse">
        <span class="mem-reuse-label">REUSE / 后续复用建议</span>
        <span class="mem-reuse-text">${escapeHtml(advice)}</span>
      </div>`;
  }

  function renderBrandSection(brand) {
    const voice = asArray(brand.voice);
    const nonNegotiables = asArray(brand.non_negotiables);
    const visual = asObject(brand.visual_identity);
    const layout = asArray(visual.layout_principles);
    const colorValid = (value) => /^#[0-9a-fA-F]{3,8}$/.test(String(value || ''));
    const swatch = (value) => colorValid(value)
      ? `<span class="chip"><span style="width:8px;height:8px;border-radius:50%;background:${escapeHtml(value)};display:inline-block"></span>${escapeHtml(value)}</span>`
      : '';
    const colorChips = [swatch(visual.primary_color), swatch(visual.accent_color)].filter(Boolean).join('');
    const visualRows = [
      visual.typography ? `<div class="mem-list-item"><div class="mem-lesson"><strong>字体系统：</strong>${escapeHtml(visual.typography)}</div></div>` : '',
      layout.length ? `<div class="mem-list-item"><div class="mem-sub-label" style="margin-top:0">LAYOUT PRINCIPLES / 版式纪律</div><ul class="mem-rule-list">${layout.map((item) => `<li>${escapeHtml(item)}</li>`).join('')}</ul></div>` : ''
    ].join('');

    return `
      <section class="mem-section">
        <div class="mem-section-head">
          <div>
            <span class="mem-section-kicker">BRAND GENOME</span>
            <h3 class="mem-section-title">品牌基因</h3>
          </div>
          <span class="mem-section-count">${voice.length} VOICE · ${nonNegotiables.length} RULES</span>
        </div>
        <div class="mem-card">
    <div class="mem-brand-name">${escapeHtml(text(brand.brand_name, WORK_NAME))}</div>
          <div class="mem-promise">${escapeHtml(text(brand.brand_promise, '用可验证的产品力与透明的跨境算账，替代低价内卷。'))}</div>
          ${voice.length ? `<div class="mem-sub-label">VOICE / 品牌声音</div><div class="chip-row">${voice.map((item) => `<span class="chip amber">${escapeHtml(item)}</span>`).join('')}</div>` : ''}
          ${nonNegotiables.length ? `<div class="mem-sub-label">NON-NEGOTIABLES / 表达底线</div><ul class="mem-rule-list">${nonNegotiables.map((item) => `<li>${escapeHtml(item)}</li>`).join('')}</ul>` : ''}
          ${(visualRows || colorChips) ? `<div class="mem-sub-label">VISUAL IDENTITY / 视觉识别</div>${colorChips ? `<div class="chip-row">${colorChips}</div>` : ''}${visualRows ? `<div class="mem-list" style="margin-top:6px">${visualRows}</div>` : ''}` : ''}
        </div>
      </section>`;
  }

  function renderMarketSection(prefs) {
    const policy = asObject(prefs.pricing_policy);
    const markets = asArray(prefs.priority_markets);
    const redLines = asArray(prefs.compliance_red_lines);
    const channelDna = asObject(prefs.channel_dna);
    const channelEntries = Object.entries(channelDna);

    const marketRows = markets.map((market) => {
      const item = asObject(market);
      return `
        <div class="mem-list-item">
          <div class="mem-list-head">
            <span class="chip amber">${escapeHtml(text(item.country, '未命名市场'))}</span>
            ${item.default_channel ? `<span class="chip green">默认渠道 ${escapeHtml(item.default_channel)}</span>` : ''}
          </div>
          <div class="mem-lesson">${escapeHtml(text(item.reason, '—'))}</div>
        </div>`;
    }).join('');

    const channelRows = channelEntries.map(([channel, description]) => `
      <div class="mem-list-item">
        <div class="mem-list-head"><span class="chip">${escapeHtml(channel)}</span></div>
        <div class="mem-lesson">${escapeHtml(String(description))}</div>
      </div>`).join('');

    return `
      <section class="mem-section">
        <div class="mem-section-head">
          <div>
            <span class="mem-section-kicker">MARKET PREFERENCES</span>
            <h3 class="mem-section-title">市场偏好与定价纪律</h3>
          </div>
          <span class="mem-section-count">${markets.length} MARKETS · ${channelEntries.length} CHANNELS</span>
        </div>
        <div class="mem-card">
          <div class="mem-sub-label" style="margin-top:0">PRICING POLICY / 定价纪律</div>
          <div class="mem-two-col">
            <div class="mem-mini-card">
              <div class="mem-mini-label">TARGET NET MARGIN</div>
              <div class="mem-mini-value">${escapeHtml(formatPercent(policy.target_net_margin, 0))}</div>
              <div class="mem-mini-note">目标净利率 · 定价默认瞄准线</div>
            </div>
            <div class="mem-mini-card">
              <div class="mem-mini-label">FLOOR NET MARGIN</div>
              <div class="mem-mini-value">${escapeHtml(formatPercent(policy.floor_net_margin, 0))}</div>
              <div class="mem-mini-note">保底净利率 · 低于此线不接单</div>
            </div>
          </div>
          ${policy.cutoff_rule ? `<div class="history-advice" style="margin-top:8px"><strong>还盘纪律：</strong>${escapeHtml(policy.cutoff_rule)}</div>` : ''}
          <div class="mem-sub-label">PRIORITY MARKETS / 优先市场</div>
          <div class="mem-list">${marketRows || '<div class="mem-list-item"><div class="mem-lesson">暂无优先市场记录。</div></div>'}</div>
          <div class="mem-sub-label">CHANNEL DNA / 渠道打法</div>
          <div class="mem-list">${channelRows || '<div class="mem-list-item"><div class="mem-lesson">暂无渠道打法记录。</div></div>'}</div>
          <div class="mem-sub-label">COMPLIANCE RED LINES / 合规红线</div>
          ${redLines.length ? `<ul class="mem-rule-list">${redLines.map((line) => `<li>${escapeHtml(line)}</li>`).join('')}</ul>` : '<div class="mem-lesson">暂无合规红线记录。</div>'}
        </div>
      </section>`;
  }

  function renderPitfallsSection(pitfalls) {
    const newestFirst = [...pitfalls].reverse();
    const rows = newestFirst.map((item, index) => {
      const entry = asObject(item);
      return `
        <div class="mem-list-item">
          <div class="mem-list-head">
            <span class="mem-index">${String(index + 1).padStart(2, '0')}</span>
            <span class="chip amber">${escapeHtml(text(entry.market, '通用'))}</span>
            <span class="chip red">${escapeHtml(text(entry.category, '通用'))}</span>
            ${entry.code ? `<span class="chip">${escapeHtml(entry.code)}</span>` : ''}
          </div>
          <div class="mem-lesson">${escapeHtml(text(entry.lesson, '—'))}</div>
          ${memoryTagChips(entry)}
          ${memoryReuseAdvice(entry)}
          ${(entry.source_run || entry.recorded_at) ? `<div class="mem-meta">${entry.source_run ? `来源 ${escapeHtml(entry.source_run)}` : ''}${entry.source_run && entry.recorded_at ? ' · ' : ''}${entry.recorded_at ? escapeHtml(formatDateTime(entry.recorded_at)) : ''}</div>` : ''}
        </div>`;
    }).join('');
    return `
      <section class="mem-section">
        <div class="mem-section-head">
          <div>
            <span class="mem-section-kicker">PITFALL ARCHIVE</span>
            <h3 class="mem-section-title">踩坑档案</h3>
          </div>
          <span class="mem-section-count">${pitfalls.length} ITEMS</span>
        </div>
        <div class="mem-list">${rows || '<div class="mem-list-item"><div class="mem-lesson">暂无踩坑记录。</div></div>'}</div>
      </section>`;
  }

  function renderStrategiesSection(strategies) {
    const newestFirst = [...strategies].reverse();
    const rows = newestFirst.map((item, index) => {
      const entry = asObject(item);
      return `
        <div class="mem-list-item">
          <div class="mem-list-head">
            <span class="mem-index">${String(index + 1).padStart(2, '0')}</span>
            <span class="chip amber">${escapeHtml(text(entry.market, '通用'))}</span>
            <span class="chip green">${escapeHtml(text(entry.category, '通用'))}</span>
          </div>
          <div class="mem-lesson">${escapeHtml(text(entry.lesson, '—'))}</div>
          ${memoryTagChips(entry)}
          ${memoryReuseAdvice(entry)}
          ${entry.evidence ? `<div class="mem-meta"><strong>证据：</strong>${escapeHtml(entry.evidence)}</div>` : ''}
          ${(entry.source_run || entry.recorded_at) ? `<div class="mem-meta">${entry.source_run ? `来源 ${escapeHtml(entry.source_run)}` : ''}${entry.source_run && entry.recorded_at ? ' · ' : ''}${entry.recorded_at ? escapeHtml(formatDateTime(entry.recorded_at)) : ''}</div>` : ''}
        </div>`;
    }).join('');
    return `
      <section class="mem-section">
        <div class="mem-section-head">
          <div>
            <span class="mem-section-kicker">WINNING STRATEGIES</span>
            <h3 class="mem-section-title">已验证策略</h3>
          </div>
          <span class="mem-section-count">${strategies.length} ITEMS</span>
        </div>
        <div class="mem-list">${rows || '<div class="mem-list-item"><div class="mem-lesson">暂无策略记录。</div></div>'}</div>
      </section>`;
  }

  function renderHistorySection(histories) {
    const newestFirst = [...histories].reverse();
    const cards = newestFirst.map((item) => {
      const entry = asObject(item);
      const quote = asObject(entry.recommended_quote);
      const tiers = asArray(quote.tiers);
      const reasons = asArray(entry.rejected_reasons);
      const playbook = asArray(entry.next_round_playbook);
      const lessons = asArray(entry.compliance_lessons);
      const advice = text(entry.advice);
      const currency = text(quote.currency, '');
      const accepted = text(entry.accepted_artifact_version, '');
      const title = text(entry.product_name, '未命名产品');
      const market = text(entry.market, '—');
      const channel = text(entry.channel, '—');
      const category = text(entry.category, '');

      const tierRows = tiers.map((tier) => {
        const row = asObject(tier);
        return `<tr>
          <td>${escapeHtml(formatNumber(row.quantity, 0))}</td>
          <td>${escapeHtml(formatMoney(row.fob_unit, currency))}</td>
          <td>${escapeHtml(formatMoney(row.cif_unit, currency))}</td>
          <td>${escapeHtml(formatPercent(row.net_margin_rate, 2))}</td>
        </tr>`;
      }).join('');

      const quoteBlock = tiers.length ? `
        <div class="mem-meta" style="margin-top:8px">建议报价 · ${escapeHtml(text(quote.incoterm, '—'))} ${escapeHtml(text(quote.port, ''))} · 支付通道 ${escapeHtml(text(quote.payment_provider, '—'))} · 目标/底线 ${escapeHtml(formatPercent(quote.target_margin_rate, 0))} / ${escapeHtml(formatPercent(quote.floor_margin_rate, 0))}</div>
        <div class="history-tiers">
          <table>
            <thead><tr><th>数量</th><th>FOB</th><th>CIF</th><th>净利率</th></tr></thead>
            <tbody>${tierRows}</tbody>
          </table>
        </div>` : '';

      const rejectedBlock = reasons.length ? `
        <div class="history-rejected">
          <strong>被驳回 → 已修复</strong>
          <ul>${reasons.map((reason) => `<li>${escapeHtml(reason)}</li>`).join('')}</ul>
        </div>` : '';

      const chips = [];
      if (accepted) chips.push(`<span class="chip green">最终版本 ${escapeHtml(accepted)}</span>`);
      if (entry.review_rounds != null) chips.push(`<span class="chip">复核 ${escapeHtml(entry.review_rounds)} 轮</span>`);
      if (entry.tool_call_count != null) chips.push(`<span class="chip">工具 ${escapeHtml(entry.tool_call_count)} 次</span>`);
      if (entry.cost_cny != null) chips.push(`<span class="chip">成本 ¥${escapeHtml(formatNumber(entry.cost_cny, 2))}</span>`);
      if (entry.weight_kg != null) chips.push(`<span class="chip">重量 ${escapeHtml(formatNumber(entry.weight_kg, 2))} kg</span>`);
      if (entry.retail_anchor_price != null) chips.push(`<span class="chip">零售锚点 ${escapeHtml(formatMoney(entry.retail_anchor_price, entry.retail_anchor_currency || ''))}</span>`);
      if (entry.engine_mode) chips.push(`<span class="chip">${escapeHtml(entry.engine_mode)}</span>`);

      const detailLists = [];
      if (lessons.length) {
        detailLists.push(`<div class="mem-sub-label">COMPLIANCE LESSONS / 本轮合规教训</div><ul>${lessons.map((line) => `<li>${escapeHtml(line)}</li>`).join('')}</ul>`);
      }
      if (playbook.length) {
        detailLists.push(`<div class="mem-sub-label">NEXT-ROUND PLAYBOOK / 下一轮行动清单</div><ul>${playbook.map((line) => `<li>${escapeHtml(line)}</li>`).join('')}</ul>`);
      }
      if (advice && !playbook.length) {
        const adviceLines = advice.split(/[；;]\s*/).map((line) => line.trim()).filter(Boolean);
        detailLists.push(`<div class="mem-sub-label">ADVICE / 复盘建议</div><ul>${adviceLines.map((line) => `<li>${escapeHtml(line)}</li>`).join('')}</ul>`);
      }

      return `
        <div class="history-card">
          <div class="history-head">
            <div>
              <div class="history-title">${escapeHtml(title)}</div>
              <div class="history-sub">${escapeHtml(market)} · ${escapeHtml(channel)}${category ? ` · ${escapeHtml(category)}` : ''}</div>
            </div>
            <div class="history-side">
              ${accepted ? `<div>ACCEPTED ${escapeHtml(accepted)}</div>` : ''}
              <div>${escapeHtml(formatDateTime(entry.recorded_at))}</div>
            </div>
          </div>
          ${entry.summary ? `<div class="history-summary">${escapeHtml(entry.summary)}</div>` : ''}
          ${memoryTagChips(entry)}
          ${chips.length ? `<div class="chip-row">${chips.join('')}</div>` : ''}
          ${rejectedBlock}
          ${quoteBlock}
          ${entry.outcome ? `<p class="history-advice"><strong>结果：</strong>${escapeHtml(entry.outcome)}</p>` : ''}
          ${detailLists.length ? `<details class="history-extra"><summary>复盘建议与下一轮 playbook</summary>${detailLists.join('')}</details>` : ''}
        </div>`;
    }).join('');

    return `
      <section class="mem-section">
        <div class="mem-section-head">
          <div>
            <span class="mem-section-kicker">INTERACTION HISTORY</span>
            <h3 class="mem-section-title">历史复盘</h3>
          </div>
          <span class="mem-section-count">${histories.length} EPISODES · NEWEST FIRST</span>
        </div>
        ${cards || '<div class="mem-list"><div class="mem-list-item"><div class="mem-lesson">尚无历史复盘记录。完成一次多 Agent 协同后，记忆复盘官会写入这里。</div></div></div>'}
      </section>`;
  }

  /* ------------------------------------------------------------------------
     Tabs / artifacts
     ------------------------------------------------------------------------ */
  function getArtifactEntry(id) {
    return state.artifacts[id] || null;
  }

  function getLatestArtifact(id) {
    const entry = getArtifactEntry(id);
    if (!entry) return null;
    return entry.versions[entry.latest] || null;
  }

  function getArtifactVersion(id, version) {
    const entry = getArtifactEntry(id);
    if (!entry) return null;
    return entry.versions[version] || null;
  }

  function getDisplayArtifact(tabId) {
    if (tabId === 'landing_page') {
      if (state.selectedLandingVersion && state.artifacts.landing_page?.versions[state.selectedLandingVersion]) {
        return getArtifactVersion('landing_page', state.selectedLandingVersion);
      }
      return getLatestArtifact('landing_page');
    }
    return getLatestArtifact(tabId);
  }

  function renderTabs() {
    if (!els.tabButtons) return;
    els.tabButtons.forEach((button) => {
      const tabId = button.dataset.tab;
      const active = tabId === state.activeTab;
      button.classList.toggle('is-active', active);
      button.setAttribute('aria-selected', String(active));
      button.tabIndex = active ? 0 : -1;
      const dot = $('.tab-dot', button);
      if (dot) dot.hidden = !(state.tabNew[tabId] && !active);
    });
  }

  function updateStudioHint() {
    if (!els.studioHint) return;
    const count = Object.keys(state.artifacts).length;
    if (state.running) {
      els.studioHint.textContent = `STREAMING · ${count} / 5 ARTIFACTS`;
      return;
    }
    if (state.completion && ['completed', 'completed_with_warnings'].includes(state.completion.status)) {
      els.studioHint.textContent = `MISSION COMPLETE · ${count} / 5 ARTIFACTS`;
      return;
    }
    if (count > 0) {
      els.studioHint.textContent = `${count} / 5 ARTIFACTS READY`;
      return;
    }
    els.studioHint.textContent = 'RUN A MISSION TO GENERATE ARTIFACTS';
  }

  function renderEmptyState(tabId) {
    const empty = TAB_EMPTY[tabId] || TAB_EMPTY.market_radar;
    els.emptyEyebrow.textContent = empty.eyebrow;
    els.emptyTitle.textContent = empty.title;
    els.emptyDesc.textContent = empty.desc;
    els.emptyView.hidden = false;
    els.markdownView.hidden = true;
    els.landingView.hidden = true;
    els.artifactHead.hidden = true;
    els.landingToolbar.hidden = true;
    els.copyBtn.disabled = true;
    els.downloadBtn.disabled = true;
    els.emptyView.scrollTop = 0;
  }

  function renderArtifactHead(artifact, tabId) {
    if (!artifact) {
      els.artifactHead.hidden = true;
      return;
    }
    const meta = TAB_META[tabId] || { kicker: 'ARTIFACT' };
    els.artifactHead.hidden = false;
    els.artifactEyebrow.textContent = `ARTIFACT · ${meta.kicker}`;
    els.artifactTitle.textContent = artifact.title || meta.label || '产物';
    const chips = [
      `<span class="meta-chip strong">${escapeHtml(artifact.version || 'v1')}</span>`,
      `<span class="meta-chip">${escapeHtml(String(artifact.format || 'markdown').toUpperCase())}</span>`,
      `<span class="meta-chip">${escapeHtml(String((artifact.content || '').length))} 字符</span>`,
      `<span class="meta-chip">${escapeHtml(formatTimeOnly(artifact.updated_at) || formatTimeOnly(artifact.created_at) || '—')}</span>`
    ];
    if (tabId === 'landing_page' && state.debate.passed && state.lastPass && artifact.version === 'v2') {
      chips.push('<span class="meta-chip approved"><span class="meta-dot"></span>已通过合规辩论修订</span>');
    }
    els.artifactMeta.innerHTML = chips.join('');
    els.copyBtn.disabled = false;
    els.downloadBtn.disabled = false;
  }

  function renderMarkdown(content) {
    let html;
    if (window.marked && window.DOMPurify) {
      const raw = window.marked.parse(String(content || ''), { gfm: true, breaks: false });
      html = window.DOMPurify.sanitize(raw, { USE_PROFILES: { html: true } });
    } else {
      html = `<pre>${escapeHtml(content || '')}</pre>`;
    }
    return html;
  }

  function fillMarkdown(container, content) {
    if (!container) return;
    container.innerHTML = renderMarkdown(content);
    $$('table', container).forEach((table) => {
      if (table.parentElement && table.parentElement.classList.contains('table-wrap')) return;
      const wrapper = document.createElement('div');
      wrapper.className = 'table-wrap';
      table.parentNode.insertBefore(wrapper, table);
      wrapper.appendChild(table);
    });
    $$('a[href]', container).forEach((anchor) => {
      const href = anchor.getAttribute('href') || '';
      if (/^https?:\/\//i.test(href)) {
        anchor.target = '_blank';
        anchor.rel = 'noopener noreferrer';
      }
    });
  }

  function renderMarkdownView(artifact) {
    fillMarkdown(els.markdownBody, artifact.content);
    els.markdownView.hidden = false;
    els.landingView.hidden = true;
    els.artifactHead.hidden = false;
    els.landingToolbar.hidden = true;
    els.markdownView.scrollTop = 0;
  }

  function updateLandingVersionState() {
    if (!els.versionButtons) return;
    const hasV1 = Boolean(getArtifactVersion('landing_page', 'v1'));
    const hasV2 = Boolean(getArtifactVersion('landing_page', 'v2'));
    const hasV3 = Boolean(getArtifactVersion('landing_page', 'v3'));
    const selected = state.selectedLandingVersion || 'v1';
    let v1State = '';
    let v2State = '';
    if (hasV1) {
      if (state.lastReject && state.lastReject.version === 'v1') v1State = '被驳回';
      else if (state.lastPass && state.lastPass.version === 'v1') v1State = '已通过';
      else if (state.lastReject) v1State = '被驳回';
    }
    if (hasV2) {
      if (state.lastPass && state.lastPass.version === 'v2') v2State = '已通过';
      else v2State = '待复审';
    }
    els.versionButtons.forEach((button) => {
      const version = button.dataset.version;
      const available = version === 'v1' ? hasV1 : version === 'v2' ? hasV2 : hasV3;
      button.hidden = !available;
      button.classList.toggle('is-active', available && version === selected);
      button.setAttribute('aria-pressed', String(available && version === selected));
      const stateEl = $('.v-state', button);
      if (stateEl) {
        const value = version === 'v1' ? v1State : version === 'v2' ? v2State : (hasV3 ? '人工修订' : '');
        stateEl.textContent = value;
        stateEl.classList.toggle('is-rejected', value === '被驳回');
        stateEl.classList.toggle('is-passed', value === '已通过');
      }
    });
  }

  function updateLandingStatus() {
    if (!els.landingStatus) return;
    const v2 = Boolean(getArtifactVersion('landing_page', 'v2'));
    const selected = state.selectedLandingVersion || (v2 ? 'v2' : 'v1');
    let dataState = 'idle';
    let label = '等待合规复核';
    if (selected === 'v3') {
      dataState = 'pending';
      label = 'v3 人工修订草稿 · 待重新合规扫描';
    } else if (selected === 'v2') {
      if (state.lastPass && state.lastPass.version === 'v2') {
        dataState = 'passed';
        label = '已通过合规辩论修订';
      } else if (v2) {
        dataState = 'pending';
        label = 'v2 已生成 · 待合规复审';
      }
    } else {
      if (state.lastReject) {
        dataState = 'rejected';
        label = `${state.lastReject.version || 'v1'} 初稿已被合规官打回`;
      } else if (state.lastPass && state.lastPass.version === 'v1') {
        dataState = 'passed';
        label = '已通过合规复审';
      } else {
        dataState = 'idle';
        label = '等待合规复核';
      }
    }
    els.landingStatus.dataset.state = dataState;
    els.landingStatusText.textContent = label;
  }

  function updateFixStrip() {
    if (!els.fixStrip) return;
    const v2Selected = state.selectedLandingVersion === 'v2';
    const passed = Boolean(state.lastPass && state.lastPass.version === 'v2');
    const reject = state.lastReject;
    if (!v2Selected || !passed || !reject) {
      els.fixStrip.hidden = true;
      return;
    }
    const labels = [];
    reject.violations.forEach((item) => {
      labels.push(`违规“${item.label || item.matched_text || '宣称'}”已移除`);
    });
    reject.missing.forEach((item) => {
      labels.push(`${item.label || '披露'}已补齐`);
    });
    const fixedCount = reject.violations.length + reject.missing.length;
    els.fixText.textContent = fixedCount
      ? `已修复 ${reject.violations.length} 项违规 + 补齐 ${reject.missing.length} 项披露 · ${labels.join(' / ')}`
      : '上一轮问题已全部修复';
    els.fixStrip.hidden = false;
  }

  function renderLanding() {
    const artifact = getDisplayArtifact('landing_page');
    if (!artifact) return;
    const v2 = Boolean(getArtifactVersion('landing_page', 'v2'));
    if (!state.selectedLandingVersion) {
      state.selectedLandingVersion = v2 ? 'v2' : 'v1';
    }
    const selectedArtifact = getDisplayArtifact('landing_page') || artifact;
    const isMobile = state.device === 'mobile';
    updateLandingVersionState();
    updateLandingStatus();
    updateFixStrip();

    els.landingView.classList.toggle('is-mobile', isMobile);
    els.deviceButtons.forEach((button) => {
      const active = button.dataset.device === state.device;
      button.classList.toggle('is-active', active);
      button.setAttribute('aria-pressed', String(active));
    });

    const version = selectedArtifact.version || 'v1';
    const versionLabel = version === 'v3' ? '人工修订草稿' : version === 'v2' ? '合规修正版' : '初稿';
    els.chromeUrl.textContent = `独立站预览 · ${version} · ${versionLabel}`;
    els.chromeStatus.textContent = isMobile ? 'MOBILE 390' : 'DESKTOP';

    const frameKey = `${selectedArtifact.id}:${version}:${selectedArtifact.updated_at || ''}`;
    if (state.landingRenderedKey !== frameKey) {
      state.landingRenderedKey = frameKey;
      els.landingFrame.srcdoc = selectedArtifact.content || '';
    }
    els.landingFrame.title = `独立站落地页预览 · ${version} · ${isMobile ? '移动端 390px' : '桌面端'}`;
    els.markdownView.hidden = true;
    els.landingView.hidden = false;
    els.artifactHead.hidden = false;
    els.landingToolbar.hidden = false;
  }

  function renderActiveArtifact() {
    const tabId = state.activeTab;
    const artifact = getDisplayArtifact(tabId);
    if (!artifact) {
      renderEmptyState(tabId);
      return;
    }
    els.emptyView.hidden = true;
    if (tabId === 'landing_page') {
      renderArtifactHead(artifact, tabId);
      renderLanding();
      return;
    }
    renderArtifactHead(artifact, tabId);
    renderMarkdownView(artifact);
  }

  function selectTab(tabId, { manual = false } = {}) {
    if (!TAB_META[tabId]) return;
    state.activeTab = tabId;
    if (manual && state.running) state.manualTabThisRun = true;
    state.tabNew[tabId] = false;
    renderTabs();
    renderActiveArtifact();
  }

  function selectLandingVersion(version) {
    if (!getArtifactVersion('landing_page', version)) return;
    state.selectedLandingVersion = version;
    renderLanding();
    renderArtifactHead(getDisplayArtifact('landing_page'), 'landing_page');
  }

  function selectDevice(device) {
    if (device !== 'desktop' && device !== 'mobile') return;
    state.device = device;
    renderLanding();
  }

  function openLandingInNewTab() {
    const artifact = getDisplayArtifact('landing_page');
    if (!artifact) return;
    const blob = new Blob([absolutizeLandingAssets(artifact.content || '')], { type: 'text/html;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.target = '_blank';
    anchor.rel = 'noopener noreferrer';
    anchor.style.display = 'none';
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 60000);
  }

  function absolutizeLandingAssets(html) {
    const origin = window.location.origin;
    return String(html || '')
      .replace(/(src=")\/api\/assets\//g, `$1${origin}/api/assets/`)
      .replace(/(href=")\/api\/assets\//g, `$1${origin}/api/assets/`)
      .replace(/data-lead-endpoint=""/g, `data-lead-endpoint="${origin}/api/leads"`);
  }

  async function copyArtifactById(artifactId, { label = '', button = null } = {}) {
    const artifact = artifactId === 'landing_page' ? getDisplayArtifact('landing_page') : getLatestArtifact(artifactId);
    if (!artifact) return;
    if (!artifact.content || !String(artifact.content).trim()) {
      showToast('当前产物内容为空，已取消复制；请重新运行后再试', 'error', { duration: 3200 });
      return;
    }
    const ok = await copyToClipboard(artifact.content || '');
    if (ok) {
      showToast(`已复制 ${label || TAB_META[artifactId]?.label || '产物'}内容`, 'success', { duration: 2200 });
      if (button) {
        const textLabel = button.querySelector('span');
        const old = textLabel ? textLabel.textContent : '';
        button.classList.add('is-copied');
        if (textLabel) textLabel.textContent = '已复制';
        window.setTimeout(() => {
          button.classList.remove('is-copied');
          if (textLabel) textLabel.textContent = old;
        }, 1600);
      }
    } else {
      showToast('复制失败：浏览器未授权剪贴板访问，请手动选择文本复制', 'error', { duration: 3000 });
    }
  }

  async function copyCurrentArtifact() {
    return copyArtifactById(state.activeTab, { button: els.copyBtn });
  }

  function downloadArtifactById(artifactId) {
    const artifact = artifactId === 'landing_page' ? getDisplayArtifact('landing_page') : getLatestArtifact(artifactId);
    if (!artifact) return;
    const ext = artifact.format === 'html' ? 'html' : artifact.format === 'json' ? 'json' : 'md';
    const mime = artifact.format === 'html' ? 'text/html;charset=utf-8' : artifact.format === 'json' ? 'application/json;charset=utf-8' : 'text/markdown;charset=utf-8';
    if (!artifact.content || !String(artifact.content).trim()) {
      showToast('当前产物内容为空，已取消下载；请重新运行后再试', 'error', { duration: 3200 });
      return;
    }
    const filename = buildExportFilename(artifact, ext, artifactId);
    const content = artifact.format === 'html' ? absolutizeLandingAssets(artifact.content) : artifact.content;
    triggerDownload(filename, content, mime);
    showToast(`已下载 ${filename}`, 'success', { duration: 2400 });
  }

  function downloadCurrentArtifact() {
    return downloadArtifactById(state.activeTab);
  }

  /* ------------------------------------------------------------------------
     Step 7 · Multi-page router, page mounts and OPC detail panels
     ------------------------------------------------------------------------ */
  const PAGE_ROUTES = {
    workbench: { label: '协同工作台', title: '协同工作台 · 融境智航', kicker: 'MISSION CONTROL' },
    setup: { label: '任务与素材', title: '任务与素材 · 融境智航', kicker: 'BRIEF & ASSETS' },
    studio: { label: '独立站与营销', title: '独立站与营销 · 融境智航', kicker: 'STUDIO & CONTENT' },
    deals: { label: '报价与线索', title: '报价与线索 · 融境智航', kicker: 'DEAL DESK' },
    memory: { label: '长期记忆', title: '长期记忆 · 融境智航', kicker: 'MEMORY ARCHIVE' }
  };

  const COUNTRY_OPS_HINTS = {
    美国: [
      'FCC Part 15 / FCC ID、宠物接触材料、Prop 65 与加州零售披露按品类核对。',
      'DTC 页面先解释“为什么值得买”，再给送达、退换与材料安全说明。',
      '买家常用 FOB / CIF / DDP 混合询盘；未确认前不要默认承担进口清关。'
    ],
    德国: [
      'CE、电池/包装法 EPR、WEEE 与 Impressum 是页面与报价单的硬披露。',
      '德语表达克制，用可验证参数、测试条件与材质说明替代“100% 环保”等绝对化。',
      'B2B 买家会关注合规文件、交期与付款条件，首单建议 30% 定金 + 发货前尾款。'
    ],
    法国: [
      '欧盟授权代表、包装 EPR、法语披露与欧盟消费者撤回权需要同时出现。',
      '美妆/护肤类优先核对成分、功效宣称依据与本地语言 FAQ；不要写医疗效果。',
      '法语标题可以更有编辑感，但参数、认证与价格口径必须与报价单一致。'
    ],
    英国: [
      'UKCA / 英国 EPR 与 VAT 提示按品类核对，注意英国与 EU 标志规则差异。',
      '英语本地化注意英式拼写、退货与配送时效，不要直接套用美国法规。',
      '买家常问小批量试单；先明确试单价格、样品费与后续阶梯。'
    ],
    日本: [
      '无线产品关注技適，电池/电源关注 PSE 与相关电气安全要求；按品类确认。',
      '日语页面重视细节与礼敬语气，规格、使用场景与售后说明要清楚。',
      'B2B 询盘常先要样品与交期；首单报价建议同时给 FOB/CIF 参考。'
    ],
    澳大利亚: [
      'RCM / 电气安全、电池运输与本地标签要求按品类核对；严格区分认证与测试报告。',
      '英语表达直接，突出使用场景、耐用性与售后；避免未经证实的“环保”比较。',
      '注意 GST、进口清关责任与偏远地区运费，CIF 报价要写清不含项。'
    ],
    加拿大: [
      'ISED / 无线与电气安全、双语标签（英语/法语）与省别要求需要提前核对。',
      '魁北克市场优先准备法语要点；全国页面可用英语主文案 + 关键双语信息。',
      '买家关注清关与交期，首单先锁定贸易术语、包装与合规文件清单。'
    ],
    新加坡: [
      '电器安全登记、无线设备许可与标签要求按品类确认；不能写模糊的“已认证”。',
      '英语为主、中文辅助；强调使用场景、售后与交付时效。',
      '区域买家常以小批量试单切入，适合给出 100/500/1000 件阶梯。'
    ],
    阿联酋: [
      '遵循当地符合性/标签与进口要求；阿拉伯语页面注意从右到左排版与文案长度。',
      '突出耐高温、使用场景与售后；避免不真实的认证或“第一”表述。',
      '买家常关注 CIF 与到门参考，首单需确认清关责任与付款条件。'
    ]
  };

  function routeFromHash() {
    const raw = location.hash || '';
    if (!raw) return 'workbench';
    if (!raw.startsWith('#/')) return null;
    const id = raw.slice(2).split(/[?&]/)[0].replace(/\/+$/, '').toLowerCase();
    if (!id) return 'workbench';
    return PAGE_ROUTES[id] ? id : 'workbench';
  }

  function navigateTo(route, { replace = false } = {}) {
    const next = PAGE_ROUTES[route] ? route : 'workbench';
    const target = `#/${next}`;
    if (location.hash === target) {
      if (state.currentPage !== next) handleRouteChange();
      return;
    }
    if (replace) {
      history.replaceState(null, '', target);
      handleRouteChange();
    } else {
      location.hash = target;
      // hashchange 会再触发一次；立即应用一次，避免点击后一帧的延迟与测试竞态。
      if (routeFromHash() === next) handleRouteChange();
    }
  }

  function handleRouteChange() {
    const route = routeFromHash();
    if (!route) return;
    const previous = state.currentPage;
    const raw = location.hash || '';
    if (raw.startsWith('#/') && raw !== '#/workbench' && !PAGE_ROUTES[raw.slice(2).split(/[?&]/)[0].replace(/\/+$/, '').toLowerCase()]) {
      history.replaceState(null, '', '#/workbench');
    }
    state.currentPage = route;
    state.memoryOpen = route === 'memory';
    state.leadsOpen = route === 'deals';
    document.body.dataset.page = route;
    if (els.pageViews) {
      els.pageViews.forEach((view) => {
        const active = view.dataset.page === route;
        view.hidden = !active;
      });
    }
    if (els.navLinks) {
      els.navLinks.forEach((link) => {
        const active = link.dataset.route === route;
        link.classList.toggle('is-active', active);
        if (active) link.setAttribute('aria-current', 'page');
        else link.removeAttribute('aria-current');
      });
    }
    const meta = PAGE_ROUTES[route];
    if (meta) document.title = meta.title;
    if (route !== 'memory' && state.resetConfirmOpen) hideResetConfirm({ restoreFocus: false });

    if (route === 'workbench') {
      renderWorkbenchRadar();
      updateWorkbenchOverview();
    } else if (route === 'setup') {
      renderSetupReadiness();
      renderSetupMarketHints();
    } else if (route === 'studio') {
      renderTabs();
      renderActiveArtifact();
      updateStudioReleaseState();
    } else if (route === 'deals') {
      if (state.leads) renderLeads();
      else renderLeadsLoading();
      renderDealsQuote();
      updateDealsKpis();
      loadLeads({ silent: true, render: true });
    } else if (route === 'memory') {
      updateResetControls();
      if (state.memory) renderMemory(state.memory);
      else renderMemoryLoading();
      renderMemoryInsight();
      loadMemory({ silent: true, render: true });
    }
    if (previous !== route) {
      window.scrollTo({ top: 0, left: 0, behavior: 'auto' });
      if (route === 'memory' && els.memoryTitle) els.memoryTitle.focus?.({ preventScroll: true });
    }
  }

  function artifactMetaLine(artifact, extra = '') {
    if (!artifact) return '';
    const when = artifact.updated_at || artifact.created_at;
    const bits = [artifact.version || 'v1'];
    if (when && formatDateTime(when) !== '—') bits.push(formatDateTime(when));
    if (artifact.content) bits.push(`${formatNumber(String(artifact.content).length)} 字符`);
    if (extra) bits.push(extra);
    return bits.join(' · ');
  }

  function mountArtifactPanel({ body, empty, meta, copyBtn, downloadBtn }, artifact, emptyMeta, extra = '') {
    if (meta) meta.textContent = artifact ? artifactMetaLine(artifact, extra) : emptyMeta;
    if (copyBtn) copyBtn.disabled = !artifact;
    if (downloadBtn) downloadBtn.disabled = !artifact;
    if (!body || !empty) return;
    if (!artifact) {
      body.hidden = true;
      body.innerHTML = '';
      empty.hidden = false;
      return;
    }
    empty.hidden = true;
    body.hidden = false;
    fillMarkdown(body, artifact.content || '');
  }

  function renderWorkbenchRadar() {
    const artifact = getLatestArtifact('market_radar');
    mountArtifactPanel(
      { body: els.workbenchRadarBody, empty: els.workbenchRadarEmpty, meta: els.radarMeta, copyBtn: els.radarCopyBtn, downloadBtn: els.radarDownloadBtn },
      artifact,
      '等待运行后生成市场雷达'
    );
  }

  function renderDealsQuote() {
    const artifact = getLatestArtifact('quotation_sheet');
    mountArtifactPanel(
      { body: els.dealsQuotationBody, empty: els.quoteEmpty, meta: els.quoteMeta, copyBtn: els.quoteCopyBtn, downloadBtn: els.quoteDownloadBtn },
      artifact,
      '等待运行后生成报价单'
    );
  }

  function renderMemoryInsight() {
    const artifact = getLatestArtifact('memory_insight');
    mountArtifactPanel(
      { body: els.memoryInsightBody, empty: els.memoryInsightEmpty, meta: els.memoryInsightMeta, copyBtn: els.memoryInsightCopyBtn, downloadBtn: els.memoryInsightDownloadBtn },
      artifact,
      '等待运行后生成本轮复盘'
    );
  }

  function updateWorkbenchOverview() {
    if (!els.wbStatusStudio) return;
    const landing = getLatestArtifact('landing_page');
    const v2 = getArtifactVersion('landing_page', 'v2');
    const marketing = getLatestArtifact('marketing_pack');
    const quote = getLatestArtifact('quotation_sheet');
    const leadsCount = asArray(asObject(state.leads).leads).length;
    if (landing) {
      const version = v2 ? 'v2' : (landing.version || 'v1');
      const passed = Boolean(state.lastPass && state.lastPass.version === version);
      els.wbStatusStudio.textContent = `${version}${passed ? ' 已通过' : ' 已生成'} · 营销包${marketing ? '就绪' : '待生成'}`;
    } else {
      els.wbStatusStudio.textContent = '等待运行后生成';
    }
    if (quote) {
      els.wbStatusDeals.textContent = `报价单 ${quote.version || 'v1'} 已生成 · ${leadsCount} 条线索`;
    } else {
      els.wbStatusDeals.textContent = `线索 ${leadsCount} 条 · 等待报价单`;
    }
    if (els.wbStatusMemory) {
      if (state.memory) {
        els.wbStatusMemory.textContent = `历史 ${asArray(state.memory.interaction_history).length} 条 · 踩坑 ${asArray(state.memory.pitfalls).length} · 策略 ${asArray(state.memory.winning_strategies).length}`;
      } else {
        els.wbStatusMemory.textContent = '读取记忆库中…';
      }
    }
  }

  function updateDealsKpis() {
    if (!els.dealCif) return;
    const retail = asObject(state.outcome?.retail);
    const b2b = asObject(state.outcome?.b2b);
    const hasB2B = Number.isFinite(Number(b2b.price));
    const hasRetail = Number.isFinite(Number(retail.price));
    els.dealCif.textContent = hasB2B ? formatSummaryMoney(Number(b2b.price), b2b.currency || 'USD') : '—';
    if (els.dealCifSub) {
      els.dealCifSub.textContent = hasB2B
        ? `${b2b.quantity || 100} 件 · ${b2b.incoterm || 'CIF'} · 目标净利 ${formatPercent(Number(b2b.targetMargin), 1)}`
        : '运行后由工具生成';
    }
    els.dealRetail.textContent = hasRetail ? formatSummaryMoney(Number(retail.price), retail.currency || 'USD') : '—';
    const margin = hasB2B ? Number(b2b.margin) : (hasRetail ? Number(retail.margin) : NaN);
    els.dealMargin.textContent = Number.isFinite(margin) ? formatPercent(margin, 2) : '—';
    if (els.dealLeadCount) els.dealLeadCount.textContent = String(asArray(asObject(state.leads).leads).length);
    if (els.dealLeadCount && hasB2B) {
      els.dealLeadCount.title = `B2B ${b2b.quantity || 100} 件 ${b2b.incoterm || 'CIF'} ${formatSummaryMoney(Number(b2b.price), b2b.currency || 'USD')}`;
    }
  }

  function updateStudioReleaseState() {
    if (!els.studioReleaseState) return;
    const landing = getLatestArtifact('landing_page');
    const v2 = getArtifactVersion('landing_page', 'v2');
    const marketing = getLatestArtifact('marketing_pack');
    if (!landing && !marketing) {
      els.studioReleaseState.textContent = '等待 v2 合规通过 · 等待营销包生成';
      return;
    }
    const parts = [];
    if (landing) {
      const version = v2 ? 'v2' : (landing.version || 'v1');
      parts.push(`${version} 已生成${state.lastPass && state.lastPass.version === version ? '并合规通过' : ''}`);
    }
    parts.push(marketing ? '营销包已就绪' : '营销包待生成');
    els.studioReleaseState.textContent = parts.join(' · ');
  }

  function renderSetupReadiness() {
    if (!els.setupReadinessList || !els.setupReadinessBadge) return;
    if (!els.productName) return;
    const name = text(els.productName.value);
    const desc = text(els.productDesc?.value);
    const cost = Number(els.costCny?.value);
    const weight = Number(els.weightKg?.value);
    const country = text(els.targetCountry?.value);
    const channel = text(els.targetChannel?.value);
    const inquiry = text(els.buyerInquiry?.value);
    const core = [
      { label: '产品名称', ok: Boolean(name), detail: name ? `已填写：${name}` : '还缺产品名称（必填）' },
      { label: '产品描述与卖点', ok: desc.length >= 12, detail: desc ? (desc.length >= 12 ? `已填写 ${desc.length} 字符` : '偏短：建议补充材质、参数与使用场景') : '留空会退回产品名作为最小描述' },
      { label: '成本 / 重量', ok: Number.isFinite(cost) && cost > 0 && Number.isFinite(weight) && weight > 0, detail: Number.isFinite(cost) && Number.isFinite(weight) ? `成本 ¥${formatNumber(cost, 2)} · 单件 ${formatNumber(weight, 2)} kg` : '请填写有效的成本与单件重量' },
      { label: '目标市场 / 渠道', ok: Boolean(country && channel), detail: country && channel ? `${country} · ${channel}` : '请选择目标市场与渠道' }
    ];
    const coreReady = core.filter((item) => item.ok).length;
    const assetReady = [Boolean(state.selectedLogoId), Boolean(state.selectedProductId)].filter(Boolean).length;
    const soft = [
      { label: '买家询盘', ok: Boolean(inquiry), detail: inquiry ? `已填写 ${inquiry.length} 字符；会逐项拆解目标价、MOQ、认证与付款` : '留空：由询盘成交官按市场自动生成高拟真询盘' },
      { label: '品牌 Logo', ok: Boolean(state.selectedLogoId), detail: state.selectedLogoId ? '已选上传素材；用于独立站页头与营销物料' : '未上传：使用内置 01 标记' },
      { label: '产品实拍图', ok: Boolean(state.selectedProductId), detail: state.selectedProductId ? '已选上传素材；用于独立站首屏与营销物料' : '未上传：使用内置 SVG 视觉' }
    ];
    els.setupReadinessBadge.textContent = `核心字段 ${coreReady} / ${core.length} 就绪 · 素材 ${assetReady} / 2 已选`;
    els.setupReadinessBadge.dataset.ready = `${coreReady}/${core.length}`;
    const rows = [
      ...core.map((item) => `<li class="readiness-item ${item.ok ? 'is-ready' : 'is-todo'}"><span class="readiness-mark">${item.ok ? '✓' : '·'}</span><span><strong>${escapeHtml(item.label)}</strong><small>${escapeHtml(item.detail)}</small></span></li>`),
      ...soft.map((item) => `<li class="readiness-item ${item.ok ? 'is-ready' : 'is-soft'}"><span class="readiness-mark">${item.ok ? '✓' : '◦'}</span><span><strong>${escapeHtml(item.label)}</strong><small>${escapeHtml(item.detail)}</small></span></li>`)
    ];
    els.setupReadinessList.innerHTML = rows.join('');
  }

  function renderSetupMarketHints() {
    if (!els.setupMarketHints) return;
    const country = text(els.targetCountry?.value, getScenario().payload.target_country);
    const hints = COUNTRY_OPS_HINTS[country] || [
      '先确认目标市场的准入、标签与强制披露，再定页面与广告表达。',
      '报价单与页面使用同一套产品事实、认证与价格口径。',
      '首单先锁定付款、交期与合规文件，再谈规模。'
    ];
    els.setupMarketHints.innerHTML = `
      <div class="hint-country"><span>当前市场</span><strong>${escapeHtml(country || '未选择')}</strong></div>
      <ul class="plain-list hint-ul">${hints.map((hint) => `<li>${escapeHtml(hint)}</li>`).join('')}</ul>`;
  }

  /* ------------------------------------------------------------------------
     Pitch brief / judge view / stale-input actions
     ------------------------------------------------------------------------ */
  function buildPitchBrief() {
    const scenario = getScenario(state.lastRunScenarioId || state.activeScenario);
    const hasResult = hasRunResult();
    const product = text(state.lastRunInput?.product_name, scenario.payload.product_name);
    const targetCountry = text(state.outcome?.targetCountry, scenario.payload.target_country);
    const running = Boolean(state.running);
    const compliance = asArray(state.outcome?.compliance).filter(Boolean);
    const complianceText = compliance.length ? compliance.join(' · ') : scenario.compliancePreview.join(' · ');
    const retail = asObject(state.outcome?.retail);
    const b2b = asObject(state.outcome?.b2b);
    const retailText = Number.isFinite(Number(retail.price))
      ? `${formatSummaryMoney(Number(retail.price), retail.currency || 'USD')}（净利率 ${formatPercent(Number(retail.margin), 1)}）`
      : '运行后生成';
    const b2bText = Number.isFinite(Number(b2b.price))
      ? `100 件 ${b2b.incoterm || 'CIF'} ${formatSummaryMoney(Number(b2b.price), b2b.currency || 'USD')}（净利率 ${formatPercent(Number(b2b.margin), 1)}）`
      : '运行后生成';
    const requiredCount = state.lastPass?.requiredCount ?? null;
    let debateLine = '';
    if (running) {
      debateLine = '协同运行中：合规官完成 v1 扫描后会在此显示打回与修订结果。';
    } else if (state.lastPass && state.debate.passed) {
      const rejectCounts = asObject(state.lastReject?.counts);
      const violationCount = Number(rejectCounts.violations ?? asArray(state.lastReject?.violations).length);
      const missingCount = Number(rejectCounts.missing ?? asArray(state.lastReject?.missing).length);
      if (state.lastReject && (violationCount || missingCount)) {
        debateLine = `合规官在第 ${state.lastReject.round || 1} 轮拦截 v1（${violationCount} 项宣称风险、${missingCount} 项缺失披露）；v2 修复 ${state.lastPass.fixedCount ?? '—'} 项问题后，第 ${state.lastPass.round} 轮复审通过${requiredCount != null ? `，${requiredCount} 项必填披露在落地页与营销包中均已出现` : ''}。`;
      } else {
        debateLine = `首轮复核通过${requiredCount != null ? `，${requiredCount} 项必填披露齐全` : ''}。`;
      }
    } else if (hasResult) {
      debateLine = state.lastReject ? `已在第 ${state.lastReject.round || 1} 轮打回，尚未通过；需人工复核后重新运行。` : '尚未收到合规通过结论。';
    } else {
      debateLine = '尚未运行。合规官将分别扫描 landing_page 与 marketing_pack，并推动 v1 → v2 修订。';
    }

    const tabLabels = {
      market_radar: '合规与商机',
      landing_page: '独立站',
      marketing_pack: '社媒营销',
      quotation_sheet: '报价与跟单',
      memory_insight: '记忆沉淀'
    };
    const presentArtifacts = Object.keys(state.artifacts || {}).filter((id) => tabLabels[id]);
    const artifactText = presentArtifacts.length
      ? presentArtifacts
          .map((id) => {
            const entry = asObject(state.artifacts[id]);
            return `${tabLabels[id]} ${asArray(entry.order).join('/') || entry.latest || 'v1'}`;
          })
          .join('；')
      : '运行后生成合规与商机、独立站 v1/v2、社媒营销 v1/v2、报价与跟单、记忆沉淀';
    const memory = state.memory || {};
    const memoryText = state.memory
      ? `历史 ${asArray(memory.interaction_history).length} 条 · 踩坑 ${asArray(memory.pitfalls).length} 条 · 策略 ${asArray(memory.winning_strategies).length} 条`
      : '待读取长期记忆';
    const toolCount = state.completion?.tool_call_count;
    const reviewRounds = state.completion?.compliance_rounds ?? state.lastPass?.round ?? '—';
    const engineText = state.lastEngineMode === 'real' ? '真实 LLM' : state.lastEngineMode === 'sandbox' ? '高保真沙箱' : '双模（真实 LLM / 高保真沙箱）';
    const proofLine = hasResult && state.debate.passed
      ? `在本轮「${product} → ${targetCountry}」实测中，${debateLine} 报价由工具生成：独立站锚点 ${retailText}；B2B ${b2bText}。`
      : `在「${product} → ${targetCountry}」场景中，可以完整演练 v1 打回 → v2 修复 → 询盘报价 → 记忆沉淀；当前尚未生成实测结果，本页不虚构数字。`;
    const short = `「${WORK_NAME}」是为跨境 OPC 构建的 AI 首单工作台：把市场雷达、跨文化本地化、合规辩论、B2B 报价、线索与长期记忆交给五位 Agent 接力。它不靠“让模型自己说合规”，而是让独立合规官真实扫描 v1 的落地页与营销包，带着定位、法规依据与修改要求打回，v2 复检通过后才会放行报价。${hasResult && state.debate.passed ? `本轮「${product} → ${targetCountry}」中，${debateLine} 独立站锚点 ${retailText}，B2B ${b2bText}。` : ''}一次首单，留下可复用的报价底稿、合规教训与下一轮行动清单。`;

    const full = [
      `## 01 · 一句话定位`,
      `**${WORK_NAME}**（${WORK_NAME_EN}）是给跨境一人公司（OPC）的「AI 首单工作台」：把市场判断、跨文化本地化、合规审查、B2B 报价、线索跟单与复盘记忆串成一条可审计、可复现的工作流。`,
      ``,
      `## 02 · 我们解决的四个真问题`,
      `- **合规踩坑**：先写文案再补合规，容易在绝对化宣称、认证误用、强制披露上返工。`,
      `- **报价失真**：只算货值不看体积重、关税、支付费与营销预留，首单净利被物流和费率吃掉。`,
      `- **本地化流于翻译**：语言换了，场景、证据、合规与转化路径没有换。`,
      `- **经验留不住**：每一次驳回、还盘和受挫只留在聊天记录里，下一轮又从头开始。`,
      ``,
      `## 03 · 机制：一条可审计的协同链`,
      `0. **五页协同工作台**：协同工作台（过程）、任务与素材（输入/资产）、独立站与营销（内容）、报价与线索（成交）、长期记忆（复盘）分开承载；Hash 路由切换页面时 SSE 流不中断。`,
      `1. **市场雷达**：目标市场画像、买家画像、首单 30 天打法、合规红线、定价区间与跨文化沟通提示。`,
      `2. **本地化工作室**：生成独立站（v1 初稿 → v2 修订）与营销包；落地页含规格、场景、FAQ、质量与合规保障区、**真实询盘表单**（提交保存线索）；支持上传 Logo / 产品实拍图并挂载到独立站与营销物料。`,
      `3. **合规批判官**：独立检索规则，分别扫描落地页 HTML 与营销包 Markdown；法规宣称之外还执行平台广告/内容审核红线门禁；按违规片段、定位上下文、法规依据与修改建议打回；v2 复检通过才放行。`,
      `4. **询盘成交官**：从买手询盘拆解价格、MOQ、认证、交期、付款与贸易术语；用确定性计算器生成 100/500/1000 件阶梯、EXW/FOB/CIF/到门参考、单位成本拆解、敏感性与双语回复邮件。`,
      `5. **记忆复盘官**：把合规教训、报价策略、首单履约与沟通提醒写回真实长期记忆，再抽取下一轮行动清单。`,
      ``,
      `## 04 · 三条评审记忆点`,
      `- **真辩论，不是模型自说自话**：v1 的问题会被真实扫描命中，带着定位、法规依据和修改要求进入驳回记录；v2 重新扫描，计数与修复项可核对。`,
      `- **工具算账，不让 LLM 编数字**：价格、净利率、计费重、贸易术语、成本拆解与敏感性全部来自确定性工具；正文只引用工具出参。`,
      `- **双模可用，演示不靠运气**：真实 LLM 与高保真沙箱共用同一套流程；没有 API Key 也能完整演示 v1→v2 辩论与五类产物。`,
      `- **从留资到跟进**：独立站表单真实写入本地 leads.json，报价与线索页可查看、导出 CSV/JSON，并给出下一步跟进建议；不只是“预览成功”。`,
      ``,
      `## 05 · 设计原则：人机协同 × 跨文化 × 合规优先`,
      `- **人机协同**：人给目标、约束与最终判断；五位 Agent 分工完成研究、生产、审查、报价与复盘；合规官独立拦截，v2 复检通过才放行。`,
      `- **跨文化与合规**：五语本地化、九市场规则与跨文化商务提示；语言、强制披露、平台红线放进同一条内容与审查链，避免“翻译即本地化”。`,
      `- **多智能体分工**：市场雷达 → 本地化工作室 → 合规批判官 → 询盘成交官 → 记忆复盘官；共享确定性工具与可追溯证据，让一个人也拥有团队级交付能力。`,
      `- **为一人公司而设计**：用 AI Agent + OPC 打破语言、地域、合规与文化壁垒，让中国品牌与服务出海拥有可交互、可复现的交付流程。`,
      ``,
      `## 06 · 本轮实测（场景 ${scenario.code} · ${product} → ${targetCountry}）`,
      `- **合规辩论**：${debateLine}`,
      `- **价格与利润**：独立站锚点 ${retailText}；B2B ${b2bText}。`,
      `- **核心合规**：${complianceText}。`,
      `- **产物**：${artifactText}。`,
      `- **长期记忆**：${memoryText}。`,
      `- **运行信息**：${hasResult ? `工具调用 ${toolCount ?? '—'} 次；合规复核 ${reviewRounds} 轮；引擎 ${engineText}。` : '尚未运行，以上实测字段不虚构。'}`,
      ``,
      `## 07 · 商业价值与可复用资产`,
      `- **少踩坑**：把合规审查前置到内容生产链，每一条宣称都有规则依据，驳回原因可追溯、可复用。`,
      `- **算清账**：首单报价从“拍脑袋”变成可复算的账：计费重、贸易术语、税费、平台/支付费与净利率一表可查。`,
      `- **留下资产**：一次运行沉淀市场雷达、落地页、营销包、报价单与记忆复盘；下一轮先读经验再决策。`,
      `- **一个人跑完整条链**：不用分别买市场报告、建站、合规咨询与翻译工具，先拿到一份能对焦的首单底稿。`,
      ``,
      `## 08 · 30 秒路演稿`,
      `> ${short}`,
      ``,
      `## 09 · 答辩速记`,
      `- **和普通 AI 写文案、算价格有什么区别？** 这里不是一次问答，而是带工具、规则库、独立合规官与持久记忆的流程；v1 被真实扫描打回，v2 复检通过后才报价。`,
      `- **v1 被驳回是不是失败？** 驳回是设计的一部分：它把问题、依据与修改要求显式暴露，并留下可核对的修订对照；通过后才允许进入报价与记忆。`,
      `- **没有真实 API Key 还能演示吗？** 可以。双模共用同一流程与产物契约；沙箱模式保留真实工具计算、合规扫描与持久化记忆。`,
      `- **记忆是不是摆设？** 不是。它会写回真实 memory_db.json，记录合规教训、报价策略与履约提醒；下一轮先读记忆并展示写入回执。`
    ].join('\n');
    return { full, short, scenarioId: scenario.id, hasResult };
  }

  function trapFocusIn(event, container) {
    if (event.key !== 'Tab' || !container) return;
    const focusables = $$('button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])', container)
      .filter((el) => el.offsetParent !== null || el === document.activeElement);
    if (!focusables.length) return;
    const first = focusables[0];
    const last = focusables[focusables.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }

  function openPitch() {
    if (state.pitchOpen) return;
    state.pitchOpen = true;
    state.pitchBrief = buildPitchBrief();
    els.pitchBody.innerHTML = renderMarkdown(state.pitchBrief.full);
    $$('table', els.pitchBody).forEach((table) => {
      if (table.parentElement && table.parentElement.classList.contains('table-wrap')) return;
      const wrapper = document.createElement('div');
      wrapper.className = 'table-wrap';
      table.parentNode.insertBefore(wrapper, table);
      wrapper.appendChild(table);
    });
    els.pitchBackdrop.hidden = false;
    els.pitchModal.hidden = false;
    els.pitchBackdrop.setAttribute('aria-hidden', 'false');
    els.pitchModal.setAttribute('aria-hidden', 'false');
    setInert(els.app, true);
    setInert(els.pitchModal, false);
    document.body.classList.add('pitch-open');
    window.setTimeout(() => {
      if (els.pitchClose) els.pitchClose.focus();
    }, 80);
  }

  function closePitch() {
    if (!state.pitchOpen) return;
    state.pitchOpen = false;
    els.pitchBackdrop.hidden = true;
    els.pitchModal.hidden = true;
    els.pitchBackdrop.setAttribute('aria-hidden', 'true');
    els.pitchModal.setAttribute('aria-hidden', 'true');
    setInert(els.app, false);
    setInert(els.pitchModal, true);
    document.body.classList.remove('pitch-open');
    if (els.pitchBtn) els.pitchBtn.focus({ preventScroll: true });
  }

  async function copyPitch(kind, button) {
    const source = state.pitchBrief || buildPitchBrief();
    const content = kind === 'short' ? source.short : source.full;
    if (!content) {
      showToast('暂无可复制的亮点速览', 'error');
      return;
    }
    const ok = await copyToClipboard(content);
    if (!ok) {
      showToast('复制失败：浏览器未授权剪贴板访问，请手动选择文本复制', 'error', { duration: 3200 });
      return;
    }
    showToast(kind === 'short' ? '已复制 30 秒路演稿' : '已复制亮点速览全文', 'success', { duration: 2200 });
    if (button) {
      const label = button.querySelector('span');
      const oldText = label ? label.textContent : '';
      button.classList.add('is-copied');
      if (label) label.textContent = '已复制';
      window.setTimeout(() => {
        button.classList.remove('is-copied');
        if (label) label.textContent = oldText;
      }, 1700);
    }
  }

  function buildExportFilename(artifact, ext, tabId = state.activeTab) {
    const country = text(state.outcome?.targetCountry, getScenario(state.lastRunScenarioId || state.activeScenario).payload.target_country);
    const product = text(state.lastRunInput?.product_name, '');
    const stem = `${WORK_FILE_PREFIX}_${TAB_META[tabId]?.label || artifact.id || '产物'}_${country}_${product || artifact.title || 'export'}_${artifact.version || 'v1'}`;
    const safeStem = stem
      .replace(/[\\/:*?"<>|\u0000-\u001f]/g, '-')
      .replace(/\s+/g, ' ')
      .replace(/[. ]+$/g, '')
      .slice(0, 110);
    return `${safeStem || `rongjing_${artifact.id || tabId || 'artifact'}_${artifact.version || 'v1'}`}.${ext}`;
  }

  /* ------------------------------------------------------------------------
     SSE event builders
     ------------------------------------------------------------------------ */
  function eventMetaHtml(data, { timeLabel, actionLabel, actionClass = '', agentOverride = null } = {}) {
    const meta = agentOverride || AGENT_META[data.agent_id] || { name: data.agent_name || 'Agent', icon: 'i-terminal', color: '#f4c474' };
    const agentName = data.agent_name || meta.name;
    const phaseLabel = PHASE_LABELS[data.phase] || data.phase || '系统';
    const actionName = actionLabel || ACTION_LABELS[data.action_type] || data.action_type || '事件';
    const avatarColor = meta.color || '#f4c474';
    const avatarIcon = meta.icon || 'i-terminal';
    return `
      <div class="event-meta">
        <span class="event-avatar" style="--agent-color:${escapeHtml(avatarColor)}">${iconSvg(avatarIcon)}</span>
        <span class="event-agent">${escapeHtml(agentName)}</span>
        <span class="event-phase">${escapeHtml(phaseLabel)}</span>
        <span class="event-action ${escapeHtml(actionClass)}">${escapeHtml(actionName)}</span>
        <span class="event-time">${escapeHtml(timeLabel || formatElapsedLabel())}</span>
      </div>`;
  }

  function eventActionLabel(data) {
    if (data.agent_id === 'supervisor' && data.action_type === 'thinking') return '调度';
    return ACTION_LABELS[data.action_type] || data.action_type || '事件';
  }

  function eventActionClass(actionType) {
    if (actionType === 'tool_call') return 'is-tool';
    if (actionType === 'debate_reject') return 'is-reject';
    if (actionType === 'debate_pass') return 'is-pass';
    return '';
  }

  function isNearTimelineBottom() {
    if (!els.timeline) return true;
    return els.timeline.scrollHeight - els.timeline.scrollTop - els.timeline.clientHeight < 140;
  }

  function appendTimelineNode(node, { anchorTop = false } = {}) {
    if (!node) return;
    const stick = !state.anchorLocked && isNearTimelineBottom();
    if (els.timelineEmpty) els.timelineEmpty.hidden = true;
    els.timelineList.appendChild(node);
    if (anchorTop) {
      // The reject / pass cards are taller than the timeline viewport. Keep the headline
      // (not just the bottom of the card) in view when they arrive. Use an immediate
      // scroll so the following SSE events do not immediately yank us back to the bottom.
      const timelineRect = els.timeline.getBoundingClientRect();
      const nodeRect = node.getBoundingClientRect();
      const target = els.timeline.scrollTop + (nodeRect.top - timelineRect.top) - 4;
      els.timeline.scrollTop = Math.max(0, target);
      // Hold the debate record in view while the remaining events stream in. The user can
      // always scroll for the later events; this keeps the v1 -> v2 evidence readable.
      state.anchorLocked = true;
    } else if (stick) {
      window.requestAnimationFrame(() => {
        els.timeline.scrollTop = els.timeline.scrollHeight;
      });
    }
  }

  function buildThinkingText(message, { clamp = true } = {}) {
    const wrapper = document.createElement('div');
    wrapper.className = 'event-text';
    const body = document.createElement('span');
    body.className = 'event-text-body';
    body.textContent = message || '';
    wrapper.appendChild(body);
    const shouldClamp = clamp && (String(message || '').length > 170 || String(message || '').split('\n').length > 2);
    if (shouldClamp) {
      body.classList.add('is-clamped');
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'event-expand';
      button.textContent = '展开全文';
      button.setAttribute('aria-expanded', 'false');
      button.addEventListener('click', () => {
        const expanded = body.classList.toggle('is-clamped') === false;
        button.textContent = expanded ? '收起' : '展开全文';
        button.setAttribute('aria-expanded', String(expanded));
      });
      wrapper.appendChild(button);
    }
    return wrapper;
  }

  function createEventItem(data, extraClass = '') {
    const meta = AGENT_META[data.agent_id] || { color: '#f4c474' };
    const item = document.createElement('article');
    item.className = `event-item ${extraClass}`.trim();
    item.dataset.agent = data.agent_id || '';
    item.dataset.action = data.action_type || '';
    item.style.setProperty('--agent-color', meta.color || '#f4c474');
    return item;
  }

  function appendThinkingEvent(data, options = {}) {
    const item = createEventItem(data, data.agent_id === 'supervisor' ? 'is-system' : '');
    const metaHtml = eventMetaHtml(data, {
      timeLabel: formatElapsedLabel(),
      actionLabel: eventActionLabel(data),
      actionClass: eventActionClass(data.action_type)
    });
    item.innerHTML = metaHtml;
    item.appendChild(buildThinkingText(data.message || '', { clamp: true }));
    appendTimelineNode(item, options);
  }

  function appendArtifactReadyEvent(data) {
    const item = createEventItem(data, 'is-artifact');
    const metaHtml = eventMetaHtml(data, {
      timeLabel: formatElapsedLabel(),
      actionLabel: eventActionLabel(data),
      actionClass: eventActionClass(data.action_type)
    });
    item.innerHTML = metaHtml;
    const textWrapper = document.createElement('div');
    textWrapper.className = 'event-text';
    const body = document.createElement('span');
    body.className = 'event-text-body';
    body.textContent = data.message || '';
    textWrapper.appendChild(body);
    item.appendChild(textWrapper);
    appendTimelineNode(item);
  }

  function buildToolSummary(detail) {
    if (!detail) return '';
    const name = detail.tool_name;
    const args = asObject(detail.arguments);
    const result = asObject(detail.result);
    if (name === 'lookup_compliance_rules') {
      const requirements = asArray(result.requirements);
      const disclosures = asArray(result.required_disclosures);
      return [
        `<span class="summary-kv"><em>市场</em><b>${escapeHtml(text(result.target_country, text(args.target_country, '—')))}</b></span>`,
        `<span class="summary-kv"><em>要求</em><b>${requirements.length} 项</b></span>`,
        `<span class="summary-kv"><em>必填披露</em><b>${disclosures.length} 项</b></span>`
      ].join('');
    }
    if (name === 'calculate_cross_border_quote') {
      const tiers = asArray(result.tiered_quotes);
      const pricing = asObject(result.pricing);
      const quotes = asObject(result.quotes);
      const currency = text(result.market?.currency || pricing.currency || quotes.currency || args.target_country, '');
      if (tiers.length) {
        const tierText = tiers.map((tier) => `${tier.quantity} 件 ${formatMoney(tier.cif_unit, currency)}`).join(' / ');
        return [
          `<span class="summary-kv"><em>阶梯 CIF</em><b>${escapeHtml(tierText)}</b></span>`,
          `<span class="summary-kv"><em>目标净利率</em><b>${escapeHtml(formatPercent(pricing.target_margin_rate, 0))}</b></span>`
        ].join('');
      }
      return [
        `<span class="summary-kv"><em>目标价</em><b>${escapeHtml(formatMoney(pricing.unit_price_foreign, currency))}</b></span>`,
        `<span class="summary-kv"><em>FOB / CIF</em><b>${escapeHtml(formatMoney(quotes.fob_unit, currency))} / ${escapeHtml(formatMoney(quotes.cif_unit, currency))}</b></span>`,
        `<span class="summary-kv"><em>目标净利率</em><b>${escapeHtml(formatPercent(pricing.target_margin_rate, 0))}</b></span>`
      ].join('');
    }
    if (name === 'scan_marketing_text') {
      const violations = asArray(result.violations);
      const missing = asArray(result.missing_disclosures);
      const risk = text(result.risk_level, '—');
      return [
        `<span class="summary-kv"><em>风险</em><b>${escapeHtml(risk)}</b></span>`,
        `<span class="summary-kv"><em>违规</em><b>${violations.length} 项</b></span>`,
        `<span class="summary-kv"><em>缺失披露</em><b>${missing.length} 项</b></span>`,
        `<span class="summary-kv"><em>扫描字符</em><b>${escapeHtml(String((args.text || '').length))}</b></span>`
      ].join('');
    }
    return `<span class="summary-kv"><em>工具</em><b>${escapeHtml(text(detail.tool_name, '—'))}</b></span>`;
  }

  function appendToolEvent(data) {
    const detail = data.tool_detail;
    const item = createEventItem(data, 'is-tool');
    const metaHtml = eventMetaHtml(data, {
      timeLabel: formatElapsedLabel(),
      actionLabel: eventActionLabel(data),
      actionClass: 'is-tool'
    });
    item.innerHTML = metaHtml;

    if (!detail) {
      const fallback = document.createElement('div');
      fallback.className = 'tool-card';
      fallback.innerHTML = `<div class="tool-summary">${escapeHtml(data.message || '工具调用缺少入参与出参明细')}</div>`;
      item.appendChild(fallback);
      appendTimelineNode(item);
      return;
    }

    const toolsMeta = TOOL_META[detail.tool_name] || {
      alias: detail.tool_name || 'tool',
      friendly: '确定性工具',
      icon: 'i-tool'
    };
    const success = detail.success !== false;
    const duration = Number.isFinite(Number(detail.duration_ms)) ? Number(detail.duration_ms).toFixed(2) : '—';
    const summaryHtml = buildToolSummary(detail);

    const card = document.createElement('div');
    card.className = 'tool-card';
    card.innerHTML = `
      <div class="tool-head">
        <span class="tool-badge" title="${escapeHtml(detail.tool_name || '')}">${iconSvg(toolsMeta.icon)}<span>${escapeHtml(toolsMeta.alias)}</span></span>
        <span class="tool-friendly">${escapeHtml(toolsMeta.friendly)}</span>
        <span class="tool-status ${success ? '' : 'is-failed'}">${iconSvg(success ? 'i-check' : 'i-alert')}${success ? 'OK' : 'FAILED'}</span>
        <span class="tool-duration">${escapeHtml(duration)} ms</span>
      </div>
      ${data.message ? `<div class="tool-note">${escapeHtml(data.message)}</div>` : ''}
      <div class="tool-summary">${summaryHtml || escapeHtml(success ? '工具已完成，入参与出参已留痕。' : (detail.error || '工具执行失败'))}</div>
      <button class="tool-toggle" type="button" aria-expanded="false">
        <span class="tool-toggle-label">查看入参 / 出参 JSON</span>
        ${iconSvg('i-chevron')}
      </button>
      <div class="tool-detail" hidden></div>
    `;

    const toggle = $('.tool-toggle', card);
    const detailPanel = $('.tool-detail', card);
    const toggleLabel = $('.tool-toggle-label', card);
    let detailBuilt = false;

    function buildToolDetail() {
      if (detailBuilt) return;
      detailBuilt = true;
      const argsBlock = document.createElement('div');
      argsBlock.className = 'tool-json-block';
      const argsLabel = document.createElement('div');
      argsLabel.className = 'tool-json-label';
      argsLabel.textContent = 'ARGUMENTS · 入参';
      const argsPre = document.createElement('pre');
      argsPre.className = 'tool-json';
      argsPre.textContent = safeJson(detail.arguments || {});
      argsBlock.append(argsLabel, argsPre);
      const resultBlock = document.createElement('div');
      resultBlock.className = 'tool-json-block';
      const resultLabel = document.createElement('div');
      resultLabel.className = 'tool-json-label';
      resultLabel.textContent = detail.success === false ? 'RESULT · 错误信息' : 'RESULT · 出参';
      const resultPre = document.createElement('pre');
      resultPre.className = 'tool-json';
      resultPre.textContent = detail.success === false
        ? safeJson({ error: detail.error || '工具执行失败', result: detail.result || {} })
        : safeJson(detail.result || {});
      resultBlock.append(resultLabel, resultPre);
      detailPanel.append(argsBlock, resultBlock);
    }

    if (toggle) {
      toggle.addEventListener('click', () => {
        buildToolDetail();
        const open = detailPanel.hidden;
        detailPanel.hidden = !open;
        toggle.setAttribute('aria-expanded', String(open));
        if (toggleLabel) toggleLabel.textContent = open ? '收起入参 / 出参 JSON' : '查看入参 / 出参 JSON';
      });
    }

    item.appendChild(card);
    appendTimelineNode(item);
  }

  function recordPendingScan(data) {
    const detail = data.tool_detail;
    if (!detail || !detail.result) return;
    const message = data.message || '';
    let label = '';
    if (/落地页/.test(message)) label = '落地页 HTML';
    else if (/营销包/.test(message)) label = '营销包';
    else if (state.pendingScans.length === 0) label = '落地页 HTML';
    else label = '营销包';
    state.pendingScans.push({ label, result: detail.result });
  }

  function mergePendingScans(scans) {
    const violations = [];
    const violationMap = new Map();
    const missing = [];
    const missingMap = new Map();
    scans.forEach((scan) => {
      const result = asObject(scan.result);
      asArray(result.violations).forEach((violation) => {
        const item = asObject(violation);
        const key = `${item.rule_id || ''}|${String(item.matched_text || '').toLowerCase()}`;
        let entry = violationMap.get(key);
        if (!entry) {
          entry = { ...item, sources: [] };
          violationMap.set(key, entry);
          violations.push(entry);
        }
        if (scan.label && !entry.sources.includes(scan.label)) entry.sources.push(scan.label);
      });
      asArray(result.missing_disclosures).forEach((itemMissing) => {
        const item = asObject(itemMissing);
        const key = String(item.code || item.label || '');
        let entry = missingMap.get(key);
        if (!entry) {
          entry = { ...item, sources: [] };
          missingMap.set(key, entry);
          missing.push(entry);
        }
        if (scan.label && !entry.sources.includes(scan.label)) entry.sources.push(scan.label);
      });
    });
    return { violations, missing };
  }

  function parseRejectMeta(message) {
    const versionMatch = message.match(/【合规驳回\s*·\s*(v\d+)】/);
    const roundMatch = message.match(/第\s*(\d+)\s*轮/);
    const countMatch = message.match(/合并发现\s*(\d+)\s*项宣称风险（其中阻断\s*(\d+)\s*项）与\s*(\d+)\s*项缺失披露（其中阻断\s*(\d+)\s*项）/);
    const platformMatch = message.match(/平台审核门禁命中\s*(\d+)\s*项（其中阻断\s*(\d+)\s*项）/);
    return {
      version: versionMatch ? versionMatch[1] : 'v1',
      round: roundMatch ? Number(roundMatch[1]) : 1,
      counts: countMatch
        ? {
            violations: Number(countMatch[1]),
            blockingViolations: Number(countMatch[2]),
            missing: Number(countMatch[3]),
            blockingMissing: Number(countMatch[4])
          }
        : { violations: 0, blockingViolations: 0, missing: 0, blockingMissing: 0 },
      platform: platformMatch
        ? { total: Number(platformMatch[1]), blocking: Number(platformMatch[2]) }
        : { total: 0, blocking: 0 }
    };
  }

  function parsePassMeta(message) {
    const versionMatch = message.match(/【合规通过\s*·\s*(v\d+)】/);
    const roundMatch = message.match(/第\s*(\d+)\s*轮/);
    const requiredMatch = message.match(/(\d+)\s*项必填披露/);
    const previousMatch = message.match(/上一轮\s*(\d+)\s*项驳回问题已全部修复/);
    return {
      version: versionMatch ? versionMatch[1] : 'v1',
      round: roundMatch ? Number(roundMatch[1]) : 1,
      requiredCount: requiredMatch ? Number(requiredMatch[1]) : null,
      fixedCount: previousMatch ? Number(previousMatch[1]) : null
    };
  }

  function extractBulletSection(message, needle) {
    const lines = String(message || '').split('\n');
    const start = lines.findIndex((line) => line.includes(needle));
    if (start < 0) return [];
    const out = [];
    for (let i = start + 1; i < lines.length; i += 1) {
      const trimmed = lines[i].trim();
      if (!trimmed) {
        if (out.length) break;
        continue;
      }
      if (trimmed.startsWith('- ')) out.push(trimmed.slice(2).trim());
      else if (out.length) break;
    }
    return out;
  }

  function extractRawSection(message, needle) {
    const lines = String(message || '').split('\n');
    const start = lines.findIndex((line) => line.includes(needle));
    if (start < 0) return [];
    const out = [];
    for (let i = start + 1; i < lines.length; i += 1) {
      const trimmed = lines[i].trim();
      if (!trimmed) {
        if (out.length) break;
        continue;
      }
      if (out.length && /^[一二三四五六七八九十]+、/.test(trimmed)) break;
      out.push(trimmed);
    }
    return out;
  }

  function bulletSectionHtml(lines, label, className = '') {
    if (!lines.length) return '';
    return `
      <div class="issue-section ${escapeHtml(className)}">
        <div class="issue-section-label">${escapeHtml(label)}</div>
        <ul class="focus-list">${lines.map((line) => `<li>${escapeHtml(line)}</li>`).join('')}</ul>
      </div>`;
  }

  function severityChip(severity) {
    const label = SEVERITY_LABELS[severity] || severity || '—';
    return `<span class="severity-chip ${severity === 'critical' ? 'sev-critical' : ''}">${escapeHtml(label)}</span>`;
  }

  function issueDetailRows(rows) {
    return rows
      .filter((row) => row && row[1])
      .map(([term, value]) => `<dt>${escapeHtml(term)}</dt><dd>${value}</dd>`)
      .join('');
  }

  function buildRejectCard(reject, timeLabel) {
    const violations = reject.violations || [];
    const missing = reject.missing || [];
    const violationCount = violations.length || reject.counts?.violations || 0;
    const missingCount = missing.length || reject.counts?.missing || 0;
    const blockingCount = (reject.counts?.blockingViolations || 0) + (reject.counts?.blockingMissing || 0)
      || [...violations, ...missing].filter((item) => ['high', 'critical'].includes(item.severity)).length;
    const version = reject.version || 'v1';
    const round = reject.round || 1;
    const focusHtml = bulletSectionHtml(
      extractBulletSection(reject.message || '', '产品 × 国家专项审查'),
      'PRODUCT × MARKET · 产品专项审查',
      'focus-section'
    );
    const platformLines = extractRawSection(reject.message || '', '平台广告 / 内容审核门禁');
    const platformCounts = reject.platformCounts || { total: 0, blocking: 0 };
    const platformHtml = platformLines.length
      ? `<div class="issue-section platform-gate-section">
          <div class="issue-section-label">PLATFORM GATE · 平台广告 / 内容审核门禁</div>
          <div class="platform-gate-summary">平台审核门禁命中 ${escapeHtml(platformCounts.total)} 项（其中阻断 ${escapeHtml(platformCounts.blocking)} 项）</div>
          <ul class="focus-list">${platformLines.map((line) => `<li>${escapeHtml(line)}</li>`).join('')}</ul>
        </div>`
      : '';

    const violationCards = violations.map((item, index) => {
      const sources = asArray(item.sources).length ? item.sources.join(' / ') : '落地页 HTML / 营销包';
      const rows = [
        ['规则', escapeHtml(text(item.label, '—'))],
        ['依据', escapeHtml(text(item.regulation, '目标市场广告真实性与消费者保护规则'))],
        ['问题', escapeHtml(text(item.reason, '—'))],
        ['修复', `<span class="issue-fix">${escapeHtml(text(item.suggestion, '—'))}</span>`]
      ];
      return `
        <div class="issue-card issue-violation">
          <div class="issue-head">
            <span class="issue-id">${String(index + 1).padStart(2, '0')}</span>
            <span class="issue-type">违规片段</span>
            ${severityChip(item.severity)}
            <span class="source-chip">出现于 ${escapeHtml(sources)}</span>
          </div>
          <div class="issue-snippet">“${escapeHtml(text(item.matched_text, '—'))}”</div>
          ${text(item.context, '') ? `<div class="issue-context">定位上下文：…${escapeHtml(text(item.context, ''))}…</div>` : ''}
          <dl class="issue-detail">${issueDetailRows(rows)}</dl>
        </div>`;
    }).join('');

    const missingCards = missing.map((item, index) => {
      const sources = asArray(item.sources).length ? item.sources.join(' / ') : '落地页 HTML / 营销包';
      const rows = [
        ['说明', escapeHtml(text(item.description, '—'))],
        ['依据', escapeHtml(text(item.source, '目标市场强制披露规则'))],
        ['修复', `<span class="issue-fix">${escapeHtml(text(item.suggestion, '—'))}</span>`]
      ];
      return `
        <div class="issue-card issue-missing">
          <div class="issue-head">
            <span class="issue-id">${String(index + 1).padStart(2, '0')}</span>
            <span class="issue-type">缺失披露</span>
            ${severityChip(item.severity)}
            <span class="source-chip">缺失于 ${escapeHtml(sources)}</span>
          </div>
          <div class="issue-snippet">${escapeHtml(text(item.label, '—'))}</div>
          <dl class="issue-detail">${issueDetailRows(rows)}</dl>
        </div>`;
    }).join('');

    const issueSections = [
      violationCount ? `<div class="issue-section"><div class="issue-section-label">RISK · 违规片段</div>${violationCards || '<div class="issue-card"><div class="issue-snippet">原始驳回意见中列出违规片段，请展开下方原始记录查看。</div></div>'}</div>` : '',
      missingCount ? `<div class="issue-section"><div class="issue-section-label">MISSING · 缺失披露</div>${missingCards || '<div class="issue-card"><div class="issue-snippet">原始驳回意见中列出缺失披露，请展开下方原始记录查看。</div></div>'}</div>` : ''
    ].join('');

    return `
      <div class="alert-card">
        <div class="alert-seal" aria-hidden="true"><span class="seal-main">打回</span><span class="seal-sub">BLOCKED</span></div>
        <div class="alert-meta">
          ${iconSvg('i-shield')}
          <strong>合规批判官</strong>
          <span>·</span>
          <span>COMPLIANCE CRITIC</span>
          <span>·</span>
          <span>第 ${escapeHtml(round)} 轮复核</span>
          <span class="alert-time">${escapeHtml(timeLabel)}</span>
        </div>
        <div class="alert-head">
          <div class="alert-kicker">RISK BLOCK · ${escapeHtml(version)} 初稿</div>
          <h3 class="alert-title">合规官拦截打回</h3>
          <p class="alert-sub">发现 <strong>${escapeHtml(violationCount)}</strong> 项违规宣称、<strong>${escapeHtml(missingCount)}</strong> 项缺失披露；${escapeHtml(version)} 已阻断发布，退回 LocalizationStudio 逐条修复后重新提交复核。</p>
          <div class="alert-summary-chips">
            <span class="alert-summary-chip is-bad">违规 <strong>${escapeHtml(violationCount)}</strong></span>
            <span class="alert-summary-chip is-bad">缺失披露 <strong>${escapeHtml(missingCount)}</strong></span>
            <span class="alert-summary-chip">阻断项 <strong>${escapeHtml(blockingCount)}</strong></span>
            <span class="alert-summary-chip">下一步 <strong>v2 修复</strong></span>
            ${platformCounts.total ? `<span class="alert-summary-chip is-bad">平台红线 <strong>${escapeHtml(platformCounts.total)}</strong></span>` : ''}
          </div>
        </div>
        ${issueSections}
        ${platformHtml}
        ${focusHtml}
        <details class="raw-details">
          <summary>查看合规官原始驳回意见</summary>
          <pre class="raw-pre">${escapeHtml(reject.message || '')}</pre>
        </details>
        <div class="alert-footer">
          ${iconSvg('i-arrow')}
          <strong>拦截要求</strong>
          <span>逐条修复并同时更新 landing_page 与 marketing_pack</span>
          <span class="alert-arrow">→</span>
          <span>等待 LocalizationStudio 生成 v2</span>
        </div>
      </div>`;
  }

  function buildPassCard(pass, reject, timeLabel) {
    const version = pass.version || 'v2';
    const round = pass.round || 2;
    const requiredCount = pass.requiredCount ?? null;
    const previousCount = pass.fixedCount ?? (reject ? reject.violations.length + reject.missing.length : 0);
    const fixItems = [];
    const focusHtml = bulletSectionHtml(
      extractBulletSection(pass.message || '', '产品 × 国家专项审查'),
      'PRODUCT × MARKET · 产品专项审查',
      'focus-section'
    );
    const strengthHtml = bulletSectionHtml(
      extractBulletSection(pass.message || '', '保留并强化'),
      'HIGHLIGHTS KEPT · 保留并强化',
      'strength-section'
    );
    const platformFixLines = extractBulletSection(pass.message || '', '平台审核红线修复确认：');
    const platformPassed = (pass.message || '').includes('平台审核门禁通过');
    const platformHtml = platformPassed
      ? `<div class="issue-section platform-gate-section">
          <div class="issue-section-label">PLATFORM GATE · 平台审核门禁</div>
          <ul class="focus-list">
            <li>平台审核门禁通过：本轮 0 项平台红线${platformFixLines.length ? '；上一轮平台红线已全部消除' : '；未触发阻断'}。</li>
            ${platformFixLines.map((line) => `<li>${escapeHtml(line)}</li>`).join('')}
          </ul>
        </div>`
      : '';

    if (reject) {
      reject.violations.forEach((item) => {
        fixItems.push(`<div class="fix-item">${iconSvg('i-check')}<span><strong>违规片段已修复：</strong>“${escapeHtml(text(item.matched_text, '—'))}” · ${escapeHtml(text(item.label, '宣称'))}</span></div>`);
      });
      reject.missing.forEach((item) => {
        fixItems.push(`<div class="fix-item">${iconSvg('i-check')}<span><strong>缺失披露已补齐：</strong>${escapeHtml(text(item.label, '—'))}</span></div>`);
      });
    } else {
      const resolvedLines = (pass.message || '').split('\n').filter((line) => /^- (已修复|已补齐)/.test(line.trim()));
      resolvedLines.forEach((line) => {
        fixItems.push(`<div class="fix-item">${iconSvg('i-check')}<span>${escapeHtml(line.replace(/^- /, ''))}</span></div>`);
      });
    }
    if (!fixItems.length) {
      fixItems.push(`<div class="fix-item is-zero">${iconSvg('i-check')}<span>本轮为首次复核，无上一轮驳回项需要修复。</span></div>`);
    }
    fixItems.push(`<div class="fix-item is-zero">${iconSvg('i-check')}<span>复核确认：无新增高/关键违规片段，所有必填披露在落地页与营销包中均已出现。</span></div>`);

    return `
      <div class="alert-card">
        <div class="alert-seal" aria-hidden="true"><span class="seal-main">通过</span><span class="seal-sub">APPROVED</span></div>
        <div class="alert-meta">
          ${iconSvg('i-shield')}
          <strong>合规批判官</strong>
          <span>·</span>
          <span>COMPLIANCE CRITIC</span>
          <span>·</span>
          <span>第 ${escapeHtml(round)} 轮复核</span>
          <span class="alert-time">${escapeHtml(timeLabel)}</span>
        </div>
        <div class="alert-head">
          <div class="alert-kicker">APPROVED · ${escapeHtml(version)} 修订版</div>
          <h3 class="alert-title">复审通过 · 纠错闭环完成</h3>
          <p class="alert-sub">无高/关键违规片段${requiredCount != null ? `，${requiredCount} 项必填披露在落地页与营销包中均已出现` : ''}；上一轮 <strong>${escapeHtml(previousCount)}</strong> 项驳回问题已全部修复，放行至 B2B 询盘报价与长期记忆沉淀。</p>
          <div class="alert-summary-chips">
            <span class="alert-summary-chip is-good">违规 <strong>0</strong></span>
            <span class="alert-summary-chip is-good">缺失披露 <strong>0</strong></span>
            <span class="alert-summary-chip is-good">已修复 <strong>${escapeHtml(previousCount)}</strong></span>
            ${requiredCount != null ? `<span class="alert-summary-chip is-good">披露 <strong>${escapeHtml(requiredCount)} / ${escapeHtml(requiredCount)}</strong></span>` : ''}
            ${platformPassed ? '<span class="alert-summary-chip is-good">平台门禁 <strong>通过</strong></span>' : ''}
          </div>
        </div>
        <div class="issue-section">
          <div class="issue-section-label">FIX CONFIRMATION · 修复确认</div>
          <div class="fix-list">${fixItems.join('')}</div>
        </div>
        ${focusHtml}
        ${platformHtml}
        ${strengthHtml}
        <details class="raw-details">
          <summary>查看合规官原始通过意见</summary>
          <pre class="raw-pre">${escapeHtml(pass.message || '')}</pre>
        </details>
        <div class="alert-footer">
          ${iconSvg('i-check')}
          <strong>纠错闭环完成</strong>
          <span>v1 初稿 → 合规官拦截 → v2 带反馈修复 → 复审通过</span>
          <span class="alert-arrow">→</span>
          <span>放行进入询盘报价</span>
          <button type="button" class="link-btn" data-jump-reject>回看 v1 驳回记录</button>
        </div>
      </div>`;
  }

  function appendRejectEvent(data) {
    const scans = state.pendingScans.slice();
    const merged = mergePendingScans(scans);
    const meta = parseRejectMeta(data.message || '');
    const version = meta.version || 'v1';
    const round = meta.round || 1;
    const violations = merged.violations;
    const missing = merged.missing;
    const counts = meta.counts || { violations: violations.length, missing: missing.length, blockingViolations: 0, blockingMissing: 0 };
    if (!counts.violations) counts.violations = violations.length;
    if (!counts.missing) counts.missing = missing.length;
    if (!counts.blockingViolations && !counts.blockingMissing) {
      counts.blockingViolations = violations.filter((item) => ['high', 'critical'].includes(item.severity)).length;
      counts.blockingMissing = missing.filter((item) => ['high', 'critical'].includes(item.severity)).length;
    }

    state.lastReject = {
      version,
      round,
      violations,
      missing,
      counts,
      platformCounts: meta.platform || { total: 0, blocking: 0 },
      message: data.message || '',
      timestamp: data.timestamp || null
    };
    state.debate.rejected = true;
    state.debate.passed = false;
    state.debate.phase = 'rejected';
    state.pendingScans = [];

    setAgentState('localization_studio', 'rejected');
    setAgentState('compliance_critic', 'rejected');
    markStageDone(2);
    setStage(3);

    const item = createEventItem(data, 'is-reject event-reject');
    const cardHtml = buildRejectCard(state.lastReject, formatElapsedLabel());
    item.innerHTML = cardHtml;
    appendTimelineNode(item, { anchorTop: true });
    state.rejectNode = item;

    updateDebateBar();
    if (state.activeTab === 'landing_page') renderActiveArtifact();
  }

  function appendPassEvent(data) {
    const meta = parsePassMeta(data.message || '');
    const reject = state.lastReject;
    const fixedCount = meta.fixedCount ?? (reject ? reject.violations.length + reject.missing.length : 0);
    state.lastPass = {
      version: meta.version || 'v2',
      round: meta.round || 2,
      requiredCount: meta.requiredCount,
      fixedCount,
      message: data.message || '',
      timestamp: data.timestamp || null
    };
    state.debate.rejected = false;
    state.debate.passed = true;
    state.debate.phase = 'passed';
    state.pendingScans = [];

    setAgentState('compliance_critic', 'done');
    setAgentState('localization_studio', 'done');
    markStageDone(2);
    markStageDone(3);
    setStage(4);

    const item = createEventItem(data, 'is-pass event-pass');
    item.innerHTML = buildPassCard(state.lastPass, reject, formatElapsedLabel());
    appendTimelineNode(item, { anchorTop: true });
    state.passNode = item;

    updateDebateBar();
    if (state.activeTab === 'landing_page') renderActiveArtifact();
  }

  function appendErrorMessage(message, { actionLabel = 'ERROR', phaseLabel = '错误' } = {}) {
    const item = document.createElement('article');
    item.className = 'event-item is-error';
    item.innerHTML = `
      <div class="event-meta">
        <span class="event-avatar" style="--agent-color:#ef7a5f">${iconSvg('i-alert')}</span>
        <span class="event-agent">系统</span>
        <span class="event-phase">${escapeHtml(phaseLabel)}</span>
        <span class="event-action is-reject">${escapeHtml(actionLabel)}</span>
        <span class="event-time">${escapeHtml(formatElapsedLabel())}</span>
      </div>`;
    const wrapper = document.createElement('div');
    wrapper.className = 'error-card';
    wrapper.textContent = message;
    item.appendChild(wrapper);
    appendTimelineNode(item, { anchorTop: true });
  }

  /* ------------------------------------------------------------------------
     SSE progress / event dispatch
     ------------------------------------------------------------------------ */
  function complianceLabelsForResult(result) {
    const data = asObject(result);
    const requirements = asArray(data.requirements);
    const reqCodes = new Set(requirements.map((item) => String(asObject(item).code || '')));
    let labels = asArray(data.required_disclosures)
      .map((item) => {
        const row = asObject(item);
        const code = String(row.code || '');
        return COMPLIANCE_SHORT_LABELS[code] || text(row.label, '');
      })
      .filter(Boolean);
    const hasCE = reqCodes.has('EU_CE_EMC_LVD_ROHS')
      || requirements.some((item) => /CE\s*合规|CE\s*conformity|CE\s*marking/i.test(text(asObject(item).title, '')));
    if (hasCE) {
      labels = labels.filter((label) => label !== 'EU 授权代表');
      if (!labels.includes('CE')) labels.unshift('CE');
    }
    if (!labels.length) {
      labels = requirements
        .map((item) => {
          const row = asObject(item);
          return COMPLIANCE_SHORT_LABELS[String(row.code || '')] || text(row.title, '');
        })
        .filter(Boolean)
        .slice(0, 4);
    }
    return labels.slice(0, 5);
  }

  function captureOutcomeFromTool(data) {
    if (!state.outcome || !data || data.action_type !== 'tool_call') return;
    const detail = asObject(data.tool_detail);
    if (detail.success === false) return;
    const name = detail.tool_name;
    const result = asObject(detail.result);
    const args = asObject(detail.arguments);
    if (!name) return;

    if (name === 'lookup_compliance_rules') {
      if (!state.outcome.complianceCaptured) {
        const labels = complianceLabelsForResult(result);
        if (labels.length) {
          state.outcome.compliance = labels;
          state.outcome.complianceCaptured = true;
        }
      }
      return;
    }
    if (name !== 'calculate_cross_border_quote') return;

    const tiers = asArray(result.tiered_quotes);
    if (args.target_channel === 'B2B询盘' && tiers.length && asArray(args.quantity_tiers).length && !state.outcome.b2b) {
      const tier = asObject(tiers[0]);
      state.outcome.b2b = {
        price: Number(tier.cif_unit ?? tier.quoted_unit_price_foreign ?? tier.fob_unit),
        currency: text(tier.currency) || text(result.currency) || 'USD',
        margin: Number(tier.net_margin_rate),
        targetMargin: Number(args.target_margin_rate ?? result.target_margin_rate),
        incoterm: text(tier.incoterm) || text(args.quote_term) || 'CIF',
        quantity: Number(tier.quantity ?? args.quantity) || 100,
        tierCount: tiers.length
      };
      return;
    }

    const pricing = asObject(result.pricing);
    if (text(pricing.price_basis) !== 'retail_consumer_price') return;
    const fees = asObject(result.revenue_and_fees);
    const candidate = {
      price: Number(pricing.unit_price_foreign),
      currency: text(pricing.currency) || text(result.currency) || 'USD',
      margin: Number(fees.net_margin_rate),
      targetMargin: Number(pricing.target_margin_rate ?? args.target_margin_rate),
      priceBasis: text(pricing.price_basis)
    };
    if (!Number.isFinite(candidate.price)) return;
    const existing = asObject(state.outcome.retail);
    if (!state.outcome.retail || candidate.targetMargin > Number(existing.targetMargin || 0)) {
      state.outcome.retail = candidate;
    }
  }

  function captureOutcomeFromCompletion(completion) {
    if (!completion || !state.outcome || state.outcome.b2b) return;
    const summary = asObject(completion.quote_summary);
    const tiers = asArray(summary.tiers);
    if (!tiers.length) return;
    const tier = asObject(tiers[0]);
    state.outcome.b2b = {
      price: Number(tier.cif_unit ?? tier.quoted_unit_price_foreign ?? tier.fob_unit),
      currency: text(tier.currency) || text(summary.currency) || 'USD',
      margin: Number(tier.net_margin_rate),
      targetMargin: Number(summary.target_margin_rate),
      incoterm: text(summary.incoterm) || 'CIF',
      quantity: Number(tier.quantity) || 100,
      tierCount: tiers.length
    };
  }

  function beginOutcomeRun(payload) {
    const scenario = getScenario();
    const matches = scenario.payload.target_country === payload.target_country;
    state.outcome = {
      lifecycle: 'running',
      targetCountry: payload.target_country,
      compliance: matches ? scenario.compliancePreview.slice() : [],
      complianceCaptured: false,
      retail: null,
      b2b: null,
      runStatus: null
    };
    renderOutcomeSummary();
  }

  function renderOutcomeSummary() {
    if (!els.sumMarket || !state.outcome) return;
    const outcome = state.outcome;
    const life = outcome.lifecycle || 'preview';
    const runStatus = outcome.runStatus || state.completion?.status || '';
    const scenario = getScenario();

    let statusLabel = '待运行';
    let statusTone = '';
    if (state.running) {
      statusLabel = '运行中';
      statusTone = 'live';
    } else if (life === 'result') {
      if (runStatus === 'completed' || runStatus === 'completed_with_warnings') {
        statusLabel = runStatus === 'completed' ? '已完成' : '完成（有提示）';
        statusTone = 'done';
      } else if (runStatus === 'needs_human_review') {
        statusLabel = '待人工';
        statusTone = 'warn';
      } else if (runStatus === 'stopped') {
        statusLabel = '已停止';
      } else {
        statusLabel = '已中断';
        statusTone = 'warn';
      }
    }

    const targetCountry = text(outcome.targetCountry, scenario.payload.target_country || '—');
    const complianceLabels = asArray(outcome.compliance).filter(Boolean);
    const complianceText = complianceLabels.length ? complianceLabels.join(' · ') : '待合规规则库判定';

    let debateText = '待运行';
    let debateSub = 'v1 → 合规官审查 → v2';
    const passed = Boolean(state.debate.passed && state.lastPass);
    const rejected = Boolean(state.lastReject);
    const rejectRound = Number(state.lastReject?.round) || 1;
    if (life !== 'preview') {
      if (passed) {
        const version = state.lastPass?.version || 'v2';
        if (rejected) {
          debateText = `${rejectRound} 轮打回 → ${version} 合规通过`;
          const bits = [];
          if (Number.isFinite(Number(state.lastPass?.fixedCount))) bits.push(`已修复 ${Number(state.lastPass.fixedCount)} 项`);
          if (Number.isFinite(Number(state.lastPass?.requiredCount))) bits.push(`必填披露 ${Number(state.lastPass.requiredCount)} 项`);
          debateSub = bits.length ? bits.join(' · ') : 'v1 被拦截 · 修订后复审通过';
        } else {
          debateText = `首轮通过 · ${version} 合规通过`;
          debateSub = '未触发驳回';
        }
      } else if (rejected && (state.running || state.debate.rejected)) {
        if (state.running) {
          const counts = asObject(state.lastReject?.counts);
          const issueCount = (Number(counts.violations) || 0) + (Number(counts.missing) || 0);
          debateText = `${rejectRound} 轮打回 · v2 修订中`;
          debateSub = issueCount ? `合规官拦截 ${issueCount} 项问题` : '合规官已打回，修订中';
        } else {
          debateText = `${rejectRound} 轮打回 · ${runStatus === 'stopped' ? '已停止' : '待人工'}`;
          debateSub = runStatus === 'stopped' ? '请查看驳回记录后重新运行' : '请查看驳回记录';
        }
      } else if (state.running) {
        const phase = state.debate.phase;
        if (phase === 'watching' || phase === 'rereview') {
          debateText = phase === 'rereview' ? 'v2 复审中' : '合规审查中';
          debateSub = phase === 'rereview' ? '已收到修订稿' : 'v1 → 合规官判定 → v2';
        } else if (phase === 'revising' || phase === 'v2ready') {
          debateText = 'v2 修订中';
          debateSub = '正在补齐披露与证据';
        } else {
          debateText = '协同运行中';
          debateSub = 'v1 → 合规官审查 → v2';
        }
      } else if (life === 'result') {
        if (runStatus === 'needs_human_review') {
          debateText = '需人工介入';
          debateSub = '多轮复核未通过';
        } else if (runStatus === 'stopped') {
          debateText = '已停止 · 未完成复核';
          debateSub = '已保留当前事件与产物';
        } else {
          debateText = '合规辩论中断';
          debateSub = '未收到合规通过结论';
        }
      }
    }

    const retail = asObject(outcome.retail);
    const b2b = asObject(outcome.b2b);
    const retailPrice = Number(retail.price);
    const b2bPrice = Number(b2b.price);
    let quoteText = '—';
    let quoteSub = '独立站锚点 / B2B 阶梯';
    if (Number.isFinite(retailPrice)) {
      quoteText = formatSummaryMoney(retailPrice, retail.currency);
      if (Number.isFinite(b2bPrice)) {
        quoteSub = `独立站锚点 · B2B ${b2b.quantity || 100} 件 ${b2b.incoterm || 'CIF'} ${formatSummaryMoney(b2bPrice, b2b.currency || retail.currency)}`;
      } else {
        quoteSub = '独立站锚点 · 待 B2B 阶梯';
      }
    } else if (Number.isFinite(b2bPrice)) {
      quoteText = formatSummaryMoney(b2bPrice, b2b.currency);
      quoteSub = `B2B ${b2b.quantity || 100} 件 · ${b2b.incoterm || 'CIF'}`;
    } else if (life === 'result') {
      quoteSub = '未收到报价工具结果';
    }

    const hasRetail = Number.isFinite(retailPrice);
    const hasB2B = Number.isFinite(b2bPrice);
    const marginValue = hasB2B ? Number(b2b.margin) : (hasRetail ? Number(retail.margin) : NaN);
    let marginText = '—';
    let marginSub = '目标净利';
    if (Number.isFinite(marginValue)) {
      marginText = formatPercent(marginValue, 2);
      const target = hasB2B ? Number(b2b.targetMargin) : Number(retail.targetMargin);
      const targetBits = Number.isFinite(target) ? `目标净利 ${formatPercent(target, 2)}` : '目标净利';
      marginSub = hasB2B
        ? `${targetBits} · B2B ${b2b.quantity || 100} 件`
        : `${targetBits} · 独立站锚点`;
    } else if (life === 'result') {
      marginSub = '未收到利润率结果';
    }

    let memoryText = '—';
    let memorySub = '踩坑 — · 策略 —';
    if (state.memory) {
      memoryText = String(asArray(state.memory.interaction_history).length);
      memorySub = `踩坑 ${asArray(state.memory.pitfalls).length} · 策略 ${asArray(state.memory.winning_strategies).length}`;
    } else if (state.health?.memory && Number.isFinite(Number(state.health.memory.interaction_history))) {
      memoryText = String(state.health.memory.interaction_history);
      memorySub = `踩坑 ${state.health.memory.pitfalls ?? '—'} · 策略 ${state.health.memory.winning_strategies ?? '—'}`;
    }

    els.sumMarket.textContent = targetCountry;
    els.sumCompliance.textContent = complianceText;
    els.sumCompliance.title = complianceText;
    els.sumDebate.textContent = debateText;
    els.sumDebate.title = debateText;
    els.sumDebateSub.textContent = debateSub;
    els.sumDebateSub.title = debateSub;
    els.sumQuote.textContent = quoteText;
    els.sumQuoteSub.textContent = quoteSub;
    els.sumQuoteSub.title = quoteSub;
    els.sumMargin.textContent = marginText;
    els.sumMarginSub.textContent = marginSub;
    els.sumMarginSub.title = marginSub;
    els.sumMemory.textContent = memoryText;
    els.sumMemorySub.textContent = memorySub;
    els.sumMemorySub.title = memorySub;
    if (els.outcomeStatus) {
      els.outcomeStatus.textContent = statusLabel;
      els.outcomeStatus.dataset.tone = statusTone;
    }
    if (els.outcomeRibbon) {
      els.outcomeRibbon.dataset.lifecycle = life;
      els.outcomeRibbon.dataset.runStatus = runStatus;
    }
    updateWorkbenchOverview();
    updateDealsKpis();
  }

  function progressForAgentEvent(data) {
    const action = data.action_type;
    const agentId = data.agent_id;
    const artifactId = data.artifact_id;
    const message = data.message || '';

    if (action === 'thinking') {
      if (agentId === 'supervisor') return;
      if (TEAM_AGENT_IDS.includes(agentId)) setAgentState(agentId, 'thinking');
      if (agentId === 'market_radar') {
        setStage(0);
      } else if (agentId === 'localization_studio') {
        if (state.lastReject && !state.debate.passed) {
          setStage(3);
          state.debate.phase = 'revising';
          updateDebateBar();
        } else {
          setStage(1);
        }
      } else if (agentId === 'compliance_critic') {
        state.pendingScans = [];
        if (state.lastReject && !state.debate.passed) {
          setStage(3);
          state.debate.phase = 'rereview';
          updateDebateBar();
        } else {
          setStage(2);
          state.debate.phase = 'watching';
          updateDebateBar();
        }
      } else if (agentId === 'inquiry_closer') {
        setStage(4);
      } else if (agentId === 'memory_strategist') {
        setStage(5);
      }
      return;
    }

    if (action === 'tool_call') {
      if (agentId === 'compliance_critic' && data.tool_detail?.tool_name === 'scan_marketing_text') {
        recordPendingScan(data);
      }
      return;
    }

    if (action === 'artifact_ready') {
      if (TEAM_AGENT_IDS.includes(agentId)) setAgentState(agentId, 'done');
      if (artifactId === 'market_radar') {
        markStageDone(0);
        setStage(1);
      } else if (artifactId === 'landing_page') {
        const version = /v\d+/.exec(message)?.[0] || 'v1';
        if (version === 'v2') {
          setStage(3);
          state.debate.phase = 'v2ready';
          updateDebateBar();
        } else {
          markStageDone(1);
          setStage(2);
        }
      } else if (artifactId === 'quotation_sheet') {
        markStageDone(4);
        setStage(5);
      } else if (artifactId === 'memory_insight') {
        markStageDone(5);
        setStage(6);
      }
      return;
    }

    if (action === 'hitl_pause') {
      setRunState('warning', '需人工介入');
    }
  }

  function handleAgentEvent(data) {
    if (!data) return;
    captureOutcomeFromTool(data);
    state.eventCount += 1;
    if (els.eventCount) els.eventCount.textContent = `${state.eventCount} 条事件`;

    if (data.action_type === 'debate_reject') {
      progressForAgentEvent(data);
      appendRejectEvent(data);
      renderOutcomeSummary();
      return;
    }
    if (data.action_type === 'debate_pass') {
      progressForAgentEvent(data);
      appendPassEvent(data);
      renderOutcomeSummary();
      return;
    }

    progressForAgentEvent(data);

    if (data.action_type === 'tool_call') {
      appendToolEvent(data);
    } else if (data.action_type === 'artifact_ready') {
      appendArtifactReadyEvent(data);
    } else if (data.action_type === 'hitl_pause') {
      appendThinkingEvent(data, { anchorTop: true });
    } else {
      appendThinkingEvent(data);
    }
    renderOutcomeSummary();
  }

  function handleArtifact(data) {
    if (!data || !data.id) return;
    const artifact = {
      id: data.id,
      type: data.type,
      title: data.title,
      format: data.format,
      content: String(data.content == null ? '' : data.content),
      version: data.version || 'v1',
      created_at: data.created_at,
      updated_at: data.updated_at
    };
    const entry = state.artifacts[artifact.id] || { versions: {}, order: [], latest: artifact.version };
    entry.versions[artifact.version] = artifact;
    if (!entry.order.includes(artifact.version)) entry.order.push(artifact.version);
    entry.order.sort(compareVersions);
    entry.latest = entry.order[entry.order.length - 1];
    state.artifacts[artifact.id] = entry;

    if (artifact.id === 'landing_page') {
      state.selectedLandingVersion = artifact.version;
      if (state.running && !state.manualTabThisRun) {
        state.activeTab = 'landing_page';
        state.tabNew.landing_page = false;
      } else if (state.activeTab !== 'landing_page') {
        state.tabNew.landing_page = true;
      }
    } else if (state.activeTab !== artifact.id) {
      state.tabNew[artifact.id] = true;
    } else {
      state.tabNew[artifact.id] = false;
    }
    if (state.activeTab === artifact.id) state.tabNew[artifact.id] = false;

    renderTabs();
    updateStudioHint();
    if (state.activeTab === artifact.id) renderActiveArtifact();
    if (artifact.id === 'market_radar') renderWorkbenchRadar();
    else if (artifact.id === 'quotation_sheet') renderDealsQuote();
    else if (artifact.id === 'memory_insight') renderMemoryInsight();
    updateWorkbenchOverview();
    updateStudioReleaseState();
  }

  /* ------------------------------------------------------------------------
     SSE transport / run lifecycle
     ------------------------------------------------------------------------ */
  function parseSSEBlock(block) {
    let eventName = 'message';
    const dataLines = [];
    block.split('\n').forEach((rawLine) => {
      if (!rawLine || rawLine.startsWith(':')) return;
      const colonIndex = rawLine.indexOf(':');
      const field = colonIndex === -1 ? rawLine : rawLine.slice(0, colonIndex);
      let value = colonIndex === -1 ? '' : rawLine.slice(colonIndex + 1);
      if (value.startsWith(' ')) value = value.slice(1);
      if (field === 'event') eventName = value;
      else if (field === 'data') dataLines.push(value);
    });
    if (!dataLines.length) return null;
    const rawData = dataLines.join('\n');
    let data = rawData;
    try {
      data = JSON.parse(rawData);
    } catch (error) {
      /* non-JSON data: keep as text */
    }
    return { event: eventName, data };
  }

  function dispatchSSE(eventName, data, token) {
    if (token !== state.runToken) return;
    if (!data || typeof data !== 'object' || Array.isArray(data)) return;
    if (eventName === 'agent_event') {
      state.agentEvents.push({ ...data });
      if (state.agentEvents.length > 240) state.agentEvents.splice(0, state.agentEvents.length - 240);
      if (state.running) handleAgentEvent(data);
    } else if (eventName === 'artifact') {
      if (state.running) handleArtifact(data);
    } else if (eventName === 'error') {
      if (state.running) {
        const detail = data && data.detail ? `：${data.detail}` : '';
        const message = data && data.message ? `${data.message}${detail}` : '工作流执行失败';
        appendErrorMessage(message, { actionLabel: 'ERROR' });
      }
    }
    try {
      window.dispatchEvent(new CustomEvent('ofo:sse', { detail: { eventName, data } }));
    } catch (error) { /* ignore */ }
  }

  function apiErrorText(data) {
    if (!data) return '';
    if (typeof data === 'string') return data;
    if (Array.isArray(data.detail)) {
      const labels = {
        product_name: '产品名称',
        product_desc: '产品描述',
        cost_cny: '出厂成本',
        weight_kg: '单件重量',
        target_country: '目标市场',
        target_channel: '目标渠道',
        buyer_inquiry: '买家询盘',
        demo_mode: '演示模式'
      };
      return data.detail.map((item) => {
        const detail = asObject(item);
        const loc = Array.isArray(detail.loc) ? detail.loc : [];
        const field = loc.length ? String(loc[loc.length - 1]) : '';
        const label = labels[field] || field || '参数';
        return `${label}：${detail.msg || '校验失败'}`;
      }).join('；');
    }
    if (data.detail) return typeof data.detail === 'string' ? data.detail : safeJson(data.detail);
    if (data.message) return data.message;
    return safeJson(data);
  }

  function errorMessage(error) {
    if (!error) return '未知错误';
    if (error.userMessage) return error.userMessage;
    if (error.name === 'AbortError') return '请求已取消';
    if (error.message === 'Failed to fetch' || error.message === 'Load failed') {
      return '无法连接后端服务，请确认 uvicorn 正在运行并刷新重试';
    }
    return error.message || '未知错误';
  }

  /* ------------------------------------------------------------------------
     Step 9 · pause / continue / reconnect helpers
     Pause buffers event consumption on the client (the server-side run is
     deterministic and cheap); the final completion is held until resume.
     ------------------------------------------------------------------------ */
  function resolvePauseWaiters() {
    const waiters = state.pauseWaiters.splice(0);
    waiters.forEach((resolve) => {
      try { resolve(); } catch (error) { /* ignore */ }
    });
  }

  function waitIfPaused(token) {
    if (!state.paused || !state.running || token !== state.runToken) return Promise.resolve();
    return new Promise((resolve) => state.pauseWaiters.push(resolve));
  }

  function pauseCurrentRun() {
    if (!state.running || state.paused) return false;
    state.paused = true;
    state.pausedAt = Date.now();
    window.dispatchEvent(new CustomEvent('ofo:paused', { detail: { at: state.pausedAt } }));
    return true;
  }

  function continueCurrentRun() {
    if (!state.paused) return false;
    state.paused = false;
    resolvePauseWaiters();
    window.dispatchEvent(new CustomEvent('ofo:resumed', { detail: { at: Date.now() } }));
    return true;
  }

  async function runStream(token, controller, payload, retryOptions = {}) {
    let sawCompletion = false;
    let completionData = null;
    let lastErrorData = null;
    let stalled = false;
    let stallTimer = null;
    const clearStallTimer = () => {
      if (stallTimer) {
        window.clearTimeout(stallTimer);
        stallTimer = null;
      }
    };
    const armStallTimer = () => {
      clearStallTimer();
      stallTimer = window.setTimeout(() => {
        stalled = true;
        try {
          controller.abort();
        } catch (abortError) {
          /* ignore */
        }
      }, STREAM_STALL_MS);
    };
    try {
      armStallTimer();
      const response = await fetch(API.stream, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
        body: JSON.stringify(payload),
        signal: controller.signal,
        cache: 'no-store'
      });

      if (!response.ok) {
        let detail = '';
        try {
          detail = apiErrorText(await response.json());
        } catch (parseError) {
          detail = `HTTP ${response.status}`;
        }
        const error = new Error(detail || `HTTP ${response.status}`);
        error.userMessage = `请求被拒绝：${detail || `HTTP ${response.status}`}`;
        throw error;
      }
      if (!response.body) {
        throw new Error('浏览器不支持流式响应，请使用现代 Chrome / Edge / Safari');
      }
      armStallTimer();

      const reader = response.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buffer = '';

      while (!sawCompletion) {
        const { done, value } = await reader.read();
        if (controller.signal.aborted) {
          try { await reader.cancel(); } catch (cancelError) { /* ignore */ }
          break;
        }
        if (done) break;
        armStallTimer();
        buffer += decoder.decode(value, { stream: true });
        buffer = buffer.replace(/\r\n/g, '\n');
        let boundary;
        while ((boundary = buffer.indexOf('\n\n')) !== -1) {
          const block = buffer.slice(0, boundary);
          buffer = buffer.slice(boundary + 2);
          const parsed = parseSSEBlock(block);
          if (!parsed) continue;
          await waitIfPaused(token);
          if (parsed.event === 'workflow_complete') {
            completionData = parsed.data;
            sawCompletion = true;
            break;
          }
          if (parsed.event === 'error') lastErrorData = parsed.data || {};
          dispatchSSE(parsed.event, parsed.data, token);
        }
      }
      clearStallTimer();
      try { await reader.cancel(); } catch (cancelError) { /* ignore */ }
      if (sawCompletion) {
        finalizeRun(token, { status: 'completed', completion: completionData });
      } else if (!controller.signal.aborted) {
        if (lastErrorData) {
          finalizeRun(token, { status: 'api_error', error: lastErrorData });
        } else {
          finalizeRun(token, { status: 'incomplete' });
        }
      }
    } catch (error) {
      const canRetry = !retryOptions.retried
        && !stalled
        && !state.userAborted
        && token === state.runToken
        && state.eventCount === 0
        && error && error.name !== 'AbortError';
      if (canRetry) {
        state.reconnectCount += 1;
        appendErrorMessage(
          '与后端的流式连接在首个事件前中断，已自动重新连接（第 1 次重连）；本轮尚未产生事件或写入记忆。',
          { actionLabel: 'RECONNECT' }
        );
        await new Promise((resolve) => window.setTimeout(resolve, 450));
        return runStream(token, controller, payload, { retried: true });
      }
      if (error && error.name === 'AbortError') {
        if (stalled) {
          const message = `连接超过 ${Math.round(STREAM_STALL_MS / 1000)} 秒未返回新事件，已终止本次协同；已保留已完成的事件与产物。`;
          appendErrorMessage(message, { actionLabel: 'TIMEOUT' });
          finalizeRun(token, { status: 'timeout', error: { message } });
        } else {
          finalizeRun(token, { status: 'stopped' });
        }
        return;
      }
      const message = errorMessage(error);
      appendErrorMessage(message, { actionLabel: 'ERROR' });
      finalizeRun(token, { status: 'error', error: { message } });
    } finally {
      clearStallTimer();
    }
  }

  function formatCompletionToast(completion) {
    const seconds = Number(completion.duration_ms) ? (Number(completion.duration_ms) / 1000).toFixed(2) : '—';
    return `协同完成 · ${completion.artifacts?.length ?? 0} 类产物 · ${completion.tool_call_count ?? 0} 次工具调用 · ${completion.rejection_count ?? 0} 次合规打回 · ${completion.compliance_rounds ?? 0} 轮复核 · ${seconds}s`;
  }

  function finalizeRun(token, options = {}) {
    if (token !== state.runToken) return;
    if (state.finalizedToken === token) return;
    state.finalizedToken = token;
    state.paused = false;
    resolvePauseWaiters();

    const completion = options.completion || null;
    let status = options.status || 'incomplete';
    if (completion && completion.status) status = completion.status;
    if (state.userAborted && status === 'completed' && !completion) status = 'stopped';
    if (state.userAborted && !completion) status = 'stopped';

    state.running = false;
    state.abortController = null;
    state.completion = completion || null;
    state.inputAdjustments = asArray(completion?.input_adjustments);
    if (completion && completion.engine_mode) state.lastEngineMode = completion.engine_mode;
    if (state.outcome) {
      state.outcome.lifecycle = 'result';
      state.outcome.runStatus = status;
    }

    setStartLoading(false);
    setFormDisabled(false);
    if (els.liveDot) els.liveDot.classList.remove('is-live');

    let runKind = 'warning';
    let runLabel = '已结束';
    let toast = null;
    let toastTone = 'info';

    if (status === 'completed' || status === 'completed_with_warnings') {
      markAllAgentsDone();
      state.stagesDone = [true, true, true, true, true, true];
      setStage(6);
      runKind = status === 'completed' ? 'complete' : 'warning';
      runLabel = status === 'completed' ? '已完成' : '完成（有提示）';
      if (completion) {
        toast = formatCompletionToast(completion);
        toastTone = status === 'completed' ? 'success' : 'warning';
        if (status === 'completed_with_warnings') toast = `已完成，但有提示：${toast}`;
      } else {
        toast = '多 Agent 协同完成';
        toastTone = 'success';
      }
    } else if (status === 'needs_human_review') {
      relaxThinkingAgents();
      runKind = 'warning';
      runLabel = '需人工介入';
      toast = '工作流在合规复核处暂停：需要人工介入，请查看驳回记录';
      toastTone = 'warning';
    } else if (status === 'failed') {
      relaxThinkingAgents();
      runKind = 'error';
      runLabel = '执行失败';
      toast = '工作流执行失败，请查看事件流中的错误信息';
      toastTone = 'error';
    } else if (status === 'stopped') {
      relaxThinkingAgents();
      runKind = 'stopped';
      runLabel = '已停止';
      toast = '已停止本次协同，已保留已完成的事件与产物';
      toastTone = 'info';
      if (state.eventCount === 0 && els.timelineEmpty) els.timelineEmpty.hidden = false;
    } else if (status === 'incomplete') {
      relaxThinkingAgents();
      runKind = 'warning';
      runLabel = '连接结束';
      toast = '连接提前结束，未收到 workflow_complete；已保留现有事件与产物';
      toastTone = 'warning';
    } else if (status === 'error' || status === 'api_error') {
      relaxThinkingAgents();
      runKind = 'error';
      runLabel = '执行失败';
      const errMessage = options.error?.message || lastErrorMessage(options.error) || '工作流执行失败';
      toast = errMessage;
      toastTone = 'error';
    } else if (status === 'timeout') {
      relaxThinkingAgents();
      runKind = 'warning';
      runLabel = '连接超时';
      toast = options.error?.message || '连接超时，已终止本次协同；已保留已完成的事件与产物';
      toastTone = 'warning';
    } else {
      relaxThinkingAgents();
      runKind = 'warning';
      runLabel = '已结束';
      toast = '协同已结束';
      toastTone = 'info';
    }

    setRunState(runKind, runLabel);
    updateDebateBar();
    renderPipeline();
    updateTabsForRunEnd();
    updateStudioHint();

    if (toast) showToast(toast, toastTone, { duration: toastTone === 'success' ? 4600 : 3600 });
    if (state.inputAdjustments.length) {
      showToast(`参数已自动校正：${state.inputAdjustments.join('；')}`, 'warning', {
        duration: 5600,
        icon: 'i-alert'
      });
    }
    captureOutcomeFromCompletion(completion);
    renderOutcomeSummary();
    updateStaleNotice();

    if (status !== 'stopped') {
      loadHealth({ silent: true }).then(() => {
        if (state.memoryOpen) loadMemory({ silent: true, render: true });
        else loadMemory({ silent: true });
      });
    } else {
      loadHealth({ silent: true });
    }
  }

  function lastErrorMessage(error) {
    if (!error) return '';
    if (typeof error === 'string') return error;
    if (error.message) return error.message;
    return '';
  }

  function updateTabsForRunEnd() {
    renderTabs();
    if (state.activeTab === 'landing_page') {
      const artifact = getDisplayArtifact('landing_page');
      if (artifact) renderLanding();
    }
  }

  function handleStart() {
    if (state.running || state.pitchOpen || state.resettingMemory) return;
    const payload = collectFormPayload();
    if (!payload) return;
    startRun(payload);
  }

  function startRun(payload) {
    const token = ++state.runToken;
    state.finalizedToken = null;
    state.userAborted = false;
    state.paused = false;
    resolvePauseWaiters();
    state.reconnectCount = 0;
    state.agentEvents = [];
    if (state.abortController) {
      try { state.abortController.abort(); } catch (error) { /* ignore */ }
    }
    const controller = new AbortController();
    state.abortController = controller;
    state.running = true;
    state.runStartedAt = performance.now();
    state.inputAdjustments = [];

    resetWorkspace({ showEmpty: false });
    state.lastRunInput = snapshotFromPayload(payload);
    state.lastRunScenarioId = state.activeScenario;
    state.lastRunAt = Date.now();
    state.pitchBrief = null;
    beginOutcomeRun(payload);
    setRunState('running', '协同运行中');
    if (els.liveDot) els.liveDot.classList.add('is-live');
    setStartLoading(true);
    setFormDisabled(true);
    updateStudioHint();

    runStream(token, controller, payload);
  }

  function handleStop() {
    if (!state.running) return;
    state.userAborted = true;
    state.paused = false;
    resolvePauseWaiters();
    const token = state.runToken;
    if (state.abortController) {
      try { state.abortController.abort(); } catch (error) { /* ignore */ }
    }
    finalizeRun(token, { status: 'stopped' });
  }

  function resetCurrentTask() {
    if (state.running || state.pitchOpen || state.resettingMemory) return;
    const scenario = getScenario(state.activeScenario);
    // 恢复当前场景预设输入与摘要预览；只清空当前任务，不触碰长期记忆。
    applyScenario(scenario.id, { reveal: false, silent: true });
    resetWorkspace({ showEmpty: true });
    setRunState('idle', '待命');
    setContextOpen(true);
    showToast(
      `当前任务已重置：时间线、产物与输入已恢复为「${scenario.short}」预设；长期记忆未受影响，可在记忆库中单独重置。`,
      'success',
      { duration: 3800 }
    );
    if (state.currentPage === 'setup' && els.productName) els.productName.focus({ preventScroll: true });
    else if (els.startBtn && state.currentPage === 'workbench') els.startBtn.focus({ preventScroll: true });
  }

  function resetWorkspace({ showEmpty = true } = {}) {
    state.paused = false;
    resolvePauseWaiters();
    state.agentEvents = [];
    state.reconnectCount = 0;
    state.artifacts = {};
    state.activeTab = 'landing_page';
    state.selectedLandingVersion = null;
    state.tabNew = {};
    state.manualTabThisRun = false;
    state.pendingScans = [];
    state.lastReject = null;
    state.lastPass = null;
    state.debate = { phase: 'idle', rejected: false, passed: false };
    state.stagesDone = [false, false, false, false, false, false];
    state.stage = 0;
    state.eventCount = 0;
    state.rejectNode = null;
    state.passNode = null;
    state.landingRenderedKey = null;
    state.completion = null;
    state.anchorLocked = false;
    state.lastRunInput = null;
    state.lastRunScenarioId = null;
    state.lastRunAt = 0;
    state.pitchBrief = null;

    if (els.timelineList) els.timelineList.innerHTML = '';
    if (els.timelineEmpty) els.timelineEmpty.hidden = !showEmpty;
    if (els.eventCount) els.eventCount.textContent = '0 条事件';
    if (els.timeline) els.timeline.scrollTop = 0;
    if (els.landingFrame) els.landingFrame.removeAttribute('srcdoc');
    if (els.landingView) els.landingView.classList.remove('is-mobile');
    if (els.debateJump) els.debateJump.hidden = true;
    if (els.staleNotice) els.staleNotice.hidden = true;
    if (els.outcomeRibbon) els.outcomeRibbon.classList.remove('is-stale');

    resetAgents();
    renderPipeline();
    updateDebateBar();
    renderTabs();
    renderActiveArtifact();
    renderWorkbenchRadar();
    renderDealsQuote();
    renderMemoryInsight();
    updateWorkbenchOverview();
    updateStudioReleaseState();
    if (els.markdownBody) els.markdownBody.innerHTML = '';
    updateStudioHint();
  }

  /* ------------------------------------------------------------------------
     Event binding
     ------------------------------------------------------------------------ */
  function bindEvents() {
    els.startBtn.addEventListener('click', handleStart);
    els.stopBtn.addEventListener('click', handleStop);
    if (els.resetTaskBtn) els.resetTaskBtn.addEventListener('click', resetCurrentTask);
    els.demoBtn.addEventListener('click', handleDemoClick);
    if (els.pitchBtn) els.pitchBtn.addEventListener('click', openPitch);
    if (els.pitchClose) els.pitchClose.addEventListener('click', closePitch);
    if (els.pitchBackdrop) els.pitchBackdrop.addEventListener('click', closePitch);
    if (els.pitchCopyAll) els.pitchCopyAll.addEventListener('click', () => copyPitch('full', els.pitchCopyAll));
    if (els.pitchCopyShort) els.pitchCopyShort.addEventListener('click', () => copyPitch('short', els.pitchCopyShort));
    if (els.pitchModal) els.pitchModal.addEventListener('keydown', (event) => trapFocusIn(event, els.pitchModal));
    if (els.staleRerunBtn) els.staleRerunBtn.addEventListener('click', handleStaleRerun);
    if (els.staleRestoreBtn) els.staleRestoreBtn.addEventListener('click', restoreLastRunInput);
    els.missionForm.addEventListener('submit', (event) => {
      event.preventDefault();
      handleStart();
    });
    if (els.startRunButtons) els.startRunButtons.forEach((button) => button.addEventListener('click', handleStart));
    if (els.memoryBtn) els.memoryBtn.addEventListener('click', openMemory);
    if (els.memoryClose) els.memoryClose.addEventListener('click', closeMemory);
    if (els.drawerBackdrop) els.drawerBackdrop.addEventListener('click', closeMemory);
    els.memoryRefresh.addEventListener('click', refreshMemory);
    if (els.memoryResetBtn) els.memoryResetBtn.addEventListener('click', showResetConfirm);
    if (els.resetConfirmBtn) els.resetConfirmBtn.addEventListener('click', confirmResetMemory);
    if (els.resetCancelBtn) els.resetCancelBtn.addEventListener('click', () => hideResetConfirm({ restoreFocus: true }));
    if (els.sumMemoryBtn) els.sumMemoryBtn.addEventListener('click', openMemory);
    if (els.leadsBtn) els.leadsBtn.addEventListener('click', openLeads);
    if (els.leadsClose) els.leadsClose.addEventListener('click', closeLeads);
    if (els.leadsBackdrop) els.leadsBackdrop.addEventListener('click', closeLeads);
    if (els.leadsRefresh) els.leadsRefresh.addEventListener('click', refreshLeads);
    if (els.leadsExportCsv) els.leadsExportCsv.addEventListener('click', () => exportLeads('csv'));
    if (els.leadsExportJson) els.leadsExportJson.addEventListener('click', () => exportLeads('json'));
    if (els.leadsBody) {
      els.leadsBody.addEventListener('click', (event) => {
        if (event.target.closest('[data-leads-retry]')) {
          renderLeadsLoading();
          loadLeads({ silent: false, render: true });
        }
      });
    }
    if (els.logoUpload) els.logoUpload.addEventListener('change', () => handleAssetUpload('logo', els.logoUpload));
    if (els.productUpload) els.productUpload.addEventListener('change', () => handleAssetUpload('product', els.productUpload));
    if (els.logoAssetSelect) {
      els.logoAssetSelect.addEventListener('change', () => {
        state.selectedLogoId = els.logoAssetSelect.value;
        renderAssetPicker('logo');
        updateStaleNotice();
      });
    }
    if (els.productAssetSelect) {
      els.productAssetSelect.addEventListener('change', () => {
        state.selectedProductId = els.productAssetSelect.value;
        renderAssetPicker('product');
        updateStaleNotice();
      });
    }
    if (els.logoClear) els.logoClear.addEventListener('click', () => clearAssetSelection('logo'));
    if (els.productClear) els.productClear.addEventListener('click', () => clearAssetSelection('product'));
    if (els.quickScenarioSwitch) {
      els.quickScenarioSwitch.addEventListener('click', (event) => {
        const button = event.target.closest('.wb-scenario-btn');
        if (!button || button.disabled || state.running) return;
        applyScenario(button.dataset.scenario, { reveal: true, silent: false });
      });
    }
    window.addEventListener('hashchange', handleRouteChange);
    window.addEventListener('message', handleLandingMessage);
    if (els.scenarioSwitch) {
      els.scenarioSwitch.addEventListener('click', (event) => {
        const button = event.target.closest('.scenario-btn');
        if (!button || button.disabled || state.running) return;
        applyScenario(button.dataset.scenario, { reveal: true, silent: false });
      });
    }
    els.modeBadge.addEventListener('click', handleModeBadgeClick);
    els.contextToggle.addEventListener('click', () => setContextOpen(els.contextPanel.hidden));
    els.clearInquiryBtn.addEventListener('click', () => {
      clearInquiry();
      renderSetupReadiness();
    });
    els.buyerInquiry.addEventListener('input', () => {
      updateContextBadge();
      renderSetupReadiness();
    });
    els.demoMode.addEventListener('change', updateModeBadge);

    els.missionForm.addEventListener('input', (event) => {
      const field = event.target.closest('.field');
      if (field) field.classList.remove('is-invalid');
      renderSetupReadiness();
      updateStaleNotice();
    });
    els.missionForm.addEventListener('change', (event) => {
      const field = event.target.closest('.field');
      if (field) field.classList.remove('is-invalid');
      renderSetupReadiness();
      if (event.target === els.targetCountry) renderSetupMarketHints();
      if (event.target === els.targetCountry && !state.running && state.outcome?.lifecycle === 'preview') {
        const matching = Object.values(SCENARIOS).find((item) => item.payload.target_country === els.targetCountry.value);
        state.outcome.targetCountry = els.targetCountry.value;
        state.outcome.compliance = matching ? matching.compliancePreview.slice() : [];
        renderOutcomeSummary();
      }
      updateStaleNotice();
    });

    els.studioTabs.addEventListener('click', (event) => {
      const button = event.target.closest('.studio-tab');
      if (!button) return;
      selectTab(button.dataset.tab, { manual: true });
    });
    els.studioTabs.addEventListener('keydown', (event) => {
      if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
      const tabs = els.tabButtons;
      const currentIndex = tabs.indexOf(document.activeElement);
      if (currentIndex < 0) return;
      event.preventDefault();
      let nextIndex = currentIndex;
      if (event.key === 'ArrowRight') nextIndex = (currentIndex + 1) % tabs.length;
      if (event.key === 'ArrowLeft') nextIndex = (currentIndex - 1 + tabs.length) % tabs.length;
      if (event.key === 'Home') nextIndex = 0;
      if (event.key === 'End') nextIndex = tabs.length - 1;
      const next = tabs[nextIndex];
      next.focus();
      selectTab(next.dataset.tab, { manual: true });
    });

    els.versionButtons.forEach((button) => {
      button.addEventListener('click', () => selectLandingVersion(button.dataset.version));
    });
    els.deviceButtons.forEach((button) => {
      button.addEventListener('click', () => selectDevice(button.dataset.device));
    });
    els.copyBtn.addEventListener('click', copyCurrentArtifact);
    els.downloadBtn.addEventListener('click', downloadCurrentArtifact);
    if (els.radarCopyBtn) els.radarCopyBtn.addEventListener('click', () => copyArtifactById('market_radar', { button: els.radarCopyBtn }));
    if (els.radarDownloadBtn) els.radarDownloadBtn.addEventListener('click', () => downloadArtifactById('market_radar'));
    if (els.quoteCopyBtn) els.quoteCopyBtn.addEventListener('click', () => copyArtifactById('quotation_sheet', { button: els.quoteCopyBtn }));
    if (els.quoteDownloadBtn) els.quoteDownloadBtn.addEventListener('click', () => downloadArtifactById('quotation_sheet'));
    if (els.memoryInsightCopyBtn) els.memoryInsightCopyBtn.addEventListener('click', () => copyArtifactById('memory_insight', { button: els.memoryInsightCopyBtn }));
    if (els.memoryInsightDownloadBtn) els.memoryInsightDownloadBtn.addEventListener('click', () => downloadArtifactById('memory_insight'));
    els.openLandingBtn.addEventListener('click', openLandingInNewTab);
    els.debateJump.addEventListener('click', jumpToDebate);
    els.timelineList.addEventListener('click', (event) => {
      if (event.target.closest('[data-jump-reject]')) {
        focusTimelineNode(state.rejectNode);
      }
    });

    els.memoryContent.addEventListener('click', (event) => {
      const retry = event.target.closest('[data-memory-retry]');
      if (retry) {
        renderMemoryLoading();
        loadMemory({ silent: false, render: true });
      }
    });

    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && state.pitchOpen) {
        event.preventDefault();
        closePitch();
        return;
      }
      if (event.key === 'Escape' && state.resetConfirmOpen) {
        event.preventDefault();
        hideResetConfirm({ restoreFocus: true });
        return;
      }
      if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
        if (state.pitchOpen) return;
        event.preventDefault();
        handleStart();
      }
    });

    window.addEventListener('pagehide', () => {
      if (state.abortController) {
        try {
          state.abortController.abort();
        } catch (error) {
          /* ignore */
        }
      }
    });
  }

  /* ------------------------------------------------------------------------
     Boot
     ------------------------------------------------------------------------ */
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }

  /* Step 9 extension bridge (step9.js uses the same live state; no duplicate runtime). */
  window.OFO_STEP9 = {
    state,
    els,
    API,
    $,
    $$,
    showToast,
    escapeHtml,
    text,
    formatMoney,
    formatPercent,
    formatDateTime,
    handleStart,
    handleStop,
    resetCurrentTask,
    startRun,
    pauseCurrentRun,
    continueCurrentRun,
    collectFormPayload,
    snapshotFormInput,
    snapshotFromPayload,
    applyScenario,
    applyFormSnapshot,
    restoreLastRunInput,
    navigateTo,
    loadMemory,
    refreshMemory,
    loadAssets,
    renderAssetPickers,
    refreshLeads,
    renderTabs,
    renderActiveArtifact,
    updateStudioHint,
    updateWorkbenchOverview,
    renderDealsQuote,
    renderMemoryInsight,
    renderSetupReadiness,
    updateWorkflowFromCurrent: () => {
      renderTabs();
      renderActiveArtifact();
      updateStudioHint();
      updateWorkbenchOverview();
    }
  };
})();
