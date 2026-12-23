/* ==========================================================================
   ｜融境智航｜Step 9 · Global Intelligence & Execution Platform — UI layer
   Additive module. It reads the live app state through window.OFO_STEP9 and
   talks to the Step-9 governance APIs (evidence / approvals / runs / tasks).
   It does not fake agent runs: every panel is derived from real state or API.
   ========================================================================== */
(function () {
  'use strict';

  const OFO = window.OFO_STEP9;
  if (!OFO) return;
  const { state, $, $$, escapeHtml: esc, showToast } = OFO;

  const S9 = {
    evidence: null,
    approvals: null,
    runs: null,
    tasks: null,
    currentRun: null,
    docs: [],
    lastRunId: null,
    activeGovTab: 'risk',
    evFilter: 'all',
    selectedAgent: null,
    mktTab: 'seo',
    memoryFilter: 'all',
    memoryQuery: '',
    memoryCategory: 'all',
    editingKey: null,
    docBusy: false,
    releaseBusy: false,
    approvalBusy: false,
    keys: {},
    polls: 0,
  };

  const AGENT_META = {
    market_radar: { name: '市场雷达', role: '目标市场、合规与价格带研究员', icon: '#i-radar', code: 'RADAR' },
    localization_studio: { name: '本地化工作室', role: '跨文化本地化与落地页设计', icon: '#i-pen', code: 'LOCALIZE' },
    compliance_critic: { name: '合规批判官', role: '目标国合规与广告宣称审查', icon: '#i-shield', code: 'COMPLIANCE' },
    inquiry_closer: { name: '询盘成交官', role: '跨时区 B2B 询盘、阶梯报价与商务条款', icon: '#i-mail', code: 'INQUIRY' },
    memory_strategist: { name: '记忆复盘官', role: '长期记忆、合规教训与报价策略沉淀', icon: '#i-book', code: 'MEMORY' },
  };
  const KIND_LABEL = { market: '市场情报', compliance: '合规规则', trade: '报价假设', platform: '平台审核' };
  const DOC_KINDS = {
    manual: '产品说明书', test_report: '检测报告', certificate: '认证文件', brand: '品牌资料', quotation: '报价文件', other: '其他附件',
  };
  const FIELD_LABELS = {
    product_name: '产品名称', product_desc: '产品描述', cost_cny: '出厂成本', weight_kg: '单件重量',
    target_country: '目标市场', target_channel: '目标渠道', buyer_inquiry: '买家询盘', demo_mode: '运行方式',
    product_category: '产品类别', sku: 'SKU', material: '材质', dimensions: '尺寸', packaging: '包装方式',
    moq: 'MOQ', capacity: '生产能力', target_customer: '目标客户', target_language: '目标语言',
    destination_port: '目的港', incoterm: '贸易术语', brand_tone: '品牌语气', price_position: '价格定位', brand_style: '品牌风格',
  };
  const STATUS_LABEL = { completed: '已完成', completed_with_warnings: '完成（有提示）', needs_human_review: '需人工介入', failed: '执行失败' };

  function pct(value, digits = 2) {
    const n = Number(value);
    if (!Number.isFinite(n)) return '—';
    return `${(Math.abs(n) <= 1 ? n * 100 : n).toFixed(digits).replace(/\.?0+$/, '')}%`;
  }
  function num(value, digits = 2) {
    const n = Number(value);
    if (!Number.isFinite(n)) return '—';
    let s = n.toFixed(digits);
    if (s.includes('.')) s = s.replace(/\.?0+$/, '');
    return s;
  }
  function money(value, currency = '') {
    const n = Number(value);
    if (!Number.isFinite(n)) return '—';
    return `${currency === 'USD' ? '$' : currency === 'EUR' ? '€' : currency === 'CNY' || currency === '¥' ? '¥' : (currency ? currency + ' ' : '')}${n.toFixed(2)}`;
  }
  function when(value) {
    if (!value) return '—';
    const d = new Date(value);
    if (Number.isNaN(d.getTime())) return String(value);
    return d.toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' });
  }
  function brief(value, max = 100) {
    const s = String(value == null ? '' : value).replace(/\s+/g, ' ').trim();
    return s.length > max ? s.slice(0, max - 1) + '…' : s;
  }
  async function apiJson(url, options = {}) {
    const res = await fetch(url, { cache: 'no-store', headers: { Accept: 'application/json', ...(options.body ? { 'Content-Type': 'application/json' } : {}) }, ...options });
    let data = null;
    try { data = await res.json(); } catch (e) { data = null; }
    if (!res.ok) {
      const detail = data && data.detail;
      const message = typeof detail === 'string' ? detail : (detail && (detail.message || detail.msg)) || `HTTP ${res.status}`;
      const err = new Error(message);
      err.status = res.status;
      err.payload = data;
      throw err;
    }
    return data;
  }
  function pushToast(message, tone = 'info') { try { showToast(message, tone, { duration: 3000 }); } catch (e) { /* ignore */ } }

  // ---------------------------------------------------------------------------
  // Static injections
  // ---------------------------------------------------------------------------
  function injectWorkbench() {
    const page = document.getElementById('page-workbench');
    if (!page || page.querySelector('#s9CommandBar')) return;
    const head = page.querySelector('.page-head');
    const outcome = document.getElementById('outcomeRibbon');
    const pipeline = document.getElementById('pipeline');
    const grid = page.querySelector('.workbench-grid');
    if (head) {
      head.insertAdjacentHTML('afterend', `
        <section class="s9-card s9-command" id="s9CommandBar" aria-label="全球跨境智能体指挥中心">
          <div class="s9-command-grid">
            <div class="s9-command-main">
              <div class="s9-kicker">GLOBAL COMMAND CENTER · 全球跨境智能体指挥中心</div>
              <div class="s9-command-product" id="s9CmdProduct">尚未选择产品</div>
              <div class="s9-command-meta">
                <span id="s9CmdMarket">市场 —</span><span id="s9CmdChannel">渠道 —</span>
                <span id="s9CmdMode">模式检测中</span><span id="s9CmdProgressMeta">0 / 6 阶段</span>
                <span id="s9CmdReconnect" hidden></span>
              </div>
            </div>
            <div class="s9-command-status">
              <span class="s9-tag is-amber" id="s9CmdStatus">待命</span>
              <span class="s9-tag is-blue" id="s9CmdPausedTag" hidden>已暂停 · 事件缓冲</span>
              <span class="s9-tag" id="s9CmdRunId">RUN —</span>
            </div>
            <div class="s9-command-actions" role="group" aria-label="全局运行控制">
              <button id="s9StartBtn" class="s9-btn is-primary" type="button">启动</button>
              <button id="s9PauseBtn" class="s9-btn" type="button" disabled>暂停</button>
              <button id="s9ContinueBtn" class="s9-btn" type="button" disabled>继续</button>
              <button id="s9StopBtn" class="s9-btn" type="button" disabled>停止</button>
              <button id="s9RetryBtn" class="s9-btn is-amber" type="button" disabled>重试</button>
            </div>
          </div>
          <div class="s9-progress" aria-label="当前项目完成度">
            <div class="s9-progress-track"><span class="s9-progress-fill" id="s9ProgressFill"></span></div>
            <span class="s9-progress-text" id="s9ProgressText">0%</span>
          </div>
        </section>`);
    }
    if (outcome) outcome.insertAdjacentHTML('afterend', '<div class="s9-metrics" id="s9Metrics" aria-label="核心经营数据"></div>');
    if (pipeline) pipeline.insertAdjacentHTML('afterend', '<section class="s9-card s9-agent-detail" id="s9AgentDetail" aria-live="polite" hidden></section>');
    if (grid) grid.insertAdjacentHTML('afterend', `
      <section class="s9-card s9-governance" id="s9Governance" aria-label="证据、风险、调度与审批中心">
        <div class="s9-head">
          <div>
            <div class="s9-kicker">GOVERNANCE &amp; EVIDENCE · 证据 · 风险 · 调度 · 审批</div>
            <h2 class="s9-title">每一次判断，都有出处</h2>
            <p class="s9-sub">市场情报、合规规则、报价假设与人工审批在同一条证据链上；所有评分与建议只基于可追溯事实。未运行的维度明确显示「尚无数据」。</p>
          </div>
        </div>
        <div id="s9GovBody"></div>
      </section>`);
  }

  function injectSetup() {
    const page = document.getElementById('page-setup');
    if (!page || page.querySelector('#s9BriefAdvanced')) return;
    const context = document.getElementById('contextPanel');
    if (context) {
      context.insertAdjacentHTML('afterend', `
        <div class="s9-brief" id="s9BriefAdvanced">
          <details>
            <summary>专业任务简报 <small>可选 · 产品 / 市场 / 品牌 · 进入任务版本</small></summary>
            <div class="s9-brief-grid">
              <div class="s9-field"><label for="s9ProductCategory">产品类别</label><input id="s9ProductCategory" type="text" maxlength="80" placeholder="pet / electronics / beauty …"></div>
              <div class="s9-field"><label for="s9Sku">SKU</label><input id="s9Sku" type="text" maxlength="80" placeholder="品牌内部编码"></div>
              <div class="s9-field"><label for="s9Material">材质</label><input id="s9Material" type="text" maxlength="300" placeholder="如 304 不锈钢食盆 / ABS 机身"></div>
              <div class="s9-field"><label for="s9Dimensions">产品尺寸</label><input id="s9Dimensions" type="text" maxlength="200" placeholder="长 × 宽 × 高 / cm"></div>
              <div class="s9-field"><label for="s9Packaging">包装方式</label><input id="s9Packaging" type="text" maxlength="300" placeholder="彩盒 + 泡沫内托 + 外箱"></div>
              <div class="s9-field"><label for="s9Moq">MOQ</label><input id="s9Moq" type="text" maxlength="80" placeholder="如 100 件 / 混批"></div>
              <div class="s9-field"><label for="s9Capacity">生产能力</label><input id="s9Capacity" type="text" maxlength="160" placeholder="如 3,000 件 / 月"></div>
              <div class="s9-field"><label for="s9TargetCustomer">目标客户</label><input id="s9TargetCustomer" type="text" maxlength="200" placeholder="宠物用品零售商 / 专业买手"></div>
              <div class="s9-field"><label for="s9TargetLanguage">目标语言</label><input id="s9TargetLanguage" type="text" maxlength="40" placeholder="自动 / de / en / fr / ja / ar"></div>
              <div class="s9-field"><label for="s9DestinationPort">目的港</label><input id="s9DestinationPort" type="text" maxlength="80" placeholder="如 Los Angeles / Hamburg"></div>
              <div class="s9-field"><label for="s9Incoterm">希望贸易术语</label>
                <select id="s9Incoterm"><option value="">自动（由报价工具确认）</option><option>EXW</option><option>FOB</option><option>CIF</option><option>DDP</option><option>到门参考</option></select>
              </div>
              <div class="s9-field"><label for="s9BrandTone">品牌语气</label><input id="s9BrandTone" type="text" maxlength="120" placeholder="克制 / 专业 / 有温度"></div>
              <div class="s9-field"><label for="s9PricePosition">价格定位</label><input id="s9PricePosition" type="text" maxlength="120" placeholder="中高端 / 性价比 / 专业级"></div>
              <div class="s9-field"><label for="s9BrandStyle">品牌风格</label><input id="s9BrandStyle" type="text" maxlength="120" placeholder="现代自然 / 工业专业"></div>
            </div>
          </details>
        </div>
        <div class="s9-docs" id="s9DocsPanel">
          <div class="field-label-row">
            <span class="field-label">证据资料上传 <em>DOCUMENTS</em></span>
            <span class="field-hint">PDF / TXT / Markdown / 图片 · 文档 ≤ 6 MB · 仅本地保存</span>
          </div>
          <div class="s9-docs-controls">
            <label class="s9-field" style="min-width:150px;margin:0;">
              <select id="s9DocKind" aria-label="资料类型">
                <option value="manual">产品说明书</option><option value="test_report">检测报告</option><option value="certificate">认证文件</option>
                <option value="brand">品牌资料</option><option value="quotation">报价文件</option><option value="other">其他附件</option>
              </select>
            </label>
            <label class="s9-file-label" for="s9DocInput"><svg class="icon" aria-hidden="true"><use href="#i-upload"></use></svg><span>选择资料并上传</span><input id="s9DocInput" type="file" accept=".png,.jpg,.jpeg,.webp,.pdf,.txt,.md,image/png,image/jpeg,image/webp,application/pdf,text/plain,text/markdown"></label>
            <span class="s9-tag" id="s9DocStatus" role="status" aria-live="polite">未上传资料</span>
          </div>
          <p class="field-hint" style="margin-top:7px;">上传成功 ≠ 认证通过。资料进入「待人工核验」，只作为证据候选；系统不会自动生成、补录或宣称任何认证编号。</p>
          <div class="s9-doc-list" id="s9DocList"></div>
        </div>`);
    }
    const side = page.querySelector('.setup-side');
    if (side) {
      side.insertAdjacentHTML('afterbegin', `
        <section class="panel-card glass-card" id="s9TaskVersionsCard" aria-labelledby="s9TaskVersionsTitle">
          <div class="mini-label">MISSION VERSIONS</div>
          <h2 class="side-title" id="s9TaskVersionsTitle">任务版本管理</h2>
          <p class="side-copy">保存当前任务底稿；同一名称自动递增版本。可对比字段差异、恢复历史版本；不会改动运行中的任务。</p>
          <div class="s9-field" style="margin-bottom:8px;"><label for="s9TaskName">任务名称</label><input id="s9TaskName" type="text" maxlength="120" placeholder="例如：美国宠物喂食器 · 首单 V1"></div>
          <div class="s9-row"><button id="s9SaveTaskBtn" class="s9-btn is-primary" type="button">保存当前任务版本</button><button id="s9RefreshTasksBtn" class="s9-btn" type="button">刷新</button></div>
          <div class="s9-version-list" id="s9TaskList"><div class="s9-empty">正在读取任务版本…</div></div>
          <div id="s9TaskDiff"></div>
        </section>`);
    }
  }

  function injectStudio() {
    const page = document.getElementById('page-studio');
    if (!page || page.querySelector('#s9StudioInsights')) return;
    const layout = page.querySelector('.studio-layout');
    if (!layout) return;
    layout.insertAdjacentHTML('beforebegin', `
      <section class="s9-card s9-loc-config" id="s9StudioConfig" aria-label="本地化配置">
        <div class="s9-head" style="margin-bottom:9px;">
          <div>
            <div class="s9-kicker">LOCALIZATION CONFIG · 本地化配置</div>
            <h2 class="s9-title" style="font-size:19px;">先定语境，再写本土表达</h2>
            <p class="s9-sub">目标国家、目标语言、目标人群、渠道、品牌语气、价格定位与品牌风格与「任务与素材」共享同一任务底稿；修改后重新运行即可看到本地化与营销变化，运行中的结果不会被静默改写。</p>
          </div>
          <span class="s9-tag is-blue">同步至任务底稿</span>
        </div>
        <div class="s9-config-grid">
          <label class="s9-field"><span>目标国家 / 市场</span><select id="s9CfgCountry" data-s9-cfg="targetCountry"><option>美国</option><option>德国</option><option>法国</option><option>英国</option><option>日本</option><option>澳大利亚</option><option>加拿大</option><option>新加坡</option><option>阿联酋</option></select></label>
          <label class="s9-field"><span>目标语言</span><input id="s9CfgLanguage" data-s9-cfg="s9TargetLanguage" type="text" maxlength="40" placeholder="自动 / de / en / fr / ja / ar"></label>
          <label class="s9-field"><span>目标人群</span><input id="s9CfgAudience" data-s9-cfg="s9TargetCustomer" type="text" maxlength="200" placeholder="如 宠物用品零售商 / 专业买手"></label>
          <label class="s9-field"><span>目标渠道</span><select id="s9CfgChannel" data-s9-cfg="targetChannel"><option>独立站</option><option>TikTok</option><option>B2B询盘</option></select></label>
          <label class="s9-field"><span>品牌语气</span><input id="s9CfgTone" data-s9-cfg="s9BrandTone" type="text" maxlength="120" placeholder="克制 / 专业 / 有温度"></label>
          <label class="s9-field"><span>价格定位</span><input id="s9CfgPrice" data-s9-cfg="s9PricePosition" type="text" maxlength="120" placeholder="中高端 / 性价比 / 专业级"></label>
          <label class="s9-field"><span>品牌风格</span><input id="s9CfgStyle" data-s9-cfg="s9BrandStyle" type="text" maxlength="120" placeholder="现代自然 / 工业专业"></label>
        </div>
      </section>`);
    layout.insertAdjacentHTML('afterend', `
      <section class="s9-card s9-paper s9-studio" id="s9StudioInsights" aria-label="跨文化本地化与全球营销中心">
        <div class="s9-head">
          <div>
            <div class="s9-kicker">GLOBAL LOCALIZATION &amp; GROWTH STUDIO</div>
            <h2 class="s9-title">同一套事实，不同的文化写法</h2>
            <p class="s9-sub">逐项对照「原始中文 → 直译参考 → 本地化版本 → 修改原因」，再看 SEO、Google 广告、社媒、短视频、邮件与发布日历。直译参考为演示对照，未调用外部机器翻译。</p>
          </div>
        </div>
        <div id="s9LocalizationBody"></div>
        <div class="s9-editor" id="s9SiteEditor">
          <div class="s9-head" style="margin-bottom:7px;">
            <div><div class="s9-kicker">HUMAN REVISION · v3 DRAFT</div><h3 class="s9-title" style="font-size:18px;">人工修订 → v3 草稿</h3></div>
            <span class="s9-tag is-amber">本地草稿 · 未重新合规扫描</span>
          </div>
          <div class="s9-editor-grid">
            <div class="s9-field"><label for="s9HeroEdit">首屏主标题（Hero）</label><textarea id="s9HeroEdit" maxlength="220" placeholder="运行后载入 v2 主标题"></textarea></div>
            <div class="s9-field"><label for="s9CtaEdit">行动号召（CTA）</label><textarea id="s9CtaEdit" maxlength="120" placeholder="运行后载入 v2 CTA"></textarea></div>
          </div>
          <div class="s9-row" style="margin-top:9px;"><button id="s9ApplyV3Btn" class="s9-btn is-primary" type="button" disabled>生成 v3 人工修订草稿</button><span class="s9-sub" style="margin:0;" id="s9V3Note">v3 只影响当前会话中的独立站预览；不会自动通过合规复检，也不会自动发布。</span></div>
        </div>
        <div id="s9MarketingBody" style="margin-top:16px;"></div>
      </section>`);
  }

  function injectDeals() {
    const page = document.getElementById('page-deals');
    if (!page || page.querySelector('#s9DealInsights')) return;
    const kpis = page.querySelector('.deal-kpis');
    if (!kpis) return;
    kpis.insertAdjacentHTML('afterend', `
      <div class="s9-section s9-deal" id="s9DealInsights">
        <div class="s9-grid-2">
          <section class="s9-card s9-paper" aria-labelledby="s9InquiryTitle">
            <div class="s9-head"><div><div class="s9-kicker">INQUIRY MANAGEMENT</div><h2 class="s9-title" id="s9InquiryTitle">询盘管理</h2><p class="s9-sub">客户、采购数量、目标价、付款条件、认证需求、当前状态与下一步跟进时间，放在同一张桌上。</p></div></div>
            <div id="s9InquiryBody"></div>
          </section>
          <section class="s9-card s9-paper" aria-labelledby="s9SensitivityTitle">
            <div class="s9-head"><div><div class="s9-kicker">SCENARIO ANALYSIS · NOT A FORECAST</div><h2 class="s9-title" id="s9SensitivityTitle">敏感性 / 情景分析</h2><p class="s9-sub">汇率、运费、原料、数量与账期对利润的影响；所有结果明确标记为情景分析，不改变正式报价。</p></div></div>
            <div id="s9SensitivityBody"></div>
          </section>
        </div>
        <div class="s9-card s9-paper" style="margin-top:12px;" aria-labelledby="s9GateTitle">
          <div class="s9-head"><div><div class="s9-kicker">HUMAN APPROVAL GATE</div><h2 class="s9-title" id="s9GateTitle">人工审批与本地放行</h2><p class="s9-sub">低利润报价、高风险合规、未核实税费、付款条件、发布与邮件发送都必须人工确认；本系统不连接外部发布 / 广告 / 邮件平台。</p></div></div>
          <div id="s9DealGate"></div>
        </div>
      </div>`);
  }

  function injectMemory() {
    const page = document.getElementById('page-memory');
    if (!page || page.querySelector('#s9MemoryIntel')) return;
    const head = page.querySelector('.page-head');
    if (!head) return;
    head.insertAdjacentHTML('afterend', `
      <section class="s9-card s9-paper s9-memory" id="s9MemoryIntel" aria-label="商业记忆智能中心">
        <div class="s9-head">
          <div>
            <div class="s9-kicker">BUSINESS MEMORY INTELLIGENCE</div>
            <h2 class="s9-title">记忆不是仓库，是下一次的先手</h2>
            <p class="s9-sub">按市场 / 产品 / 客户 / 合规 / 报价 / 物流 / 营销 / 策略检索；每条记忆可追溯来源、可信状态与有效期，并说明「本轮为什么引用了它」。模型推断不会自动变成已验证事实。</p>
          </div>
          <span class="s9-tag is-amber" id="s9MemoryCount">读取中…</span>
        </div>
        <div class="s9-memory-toolbar">
          <input id="s9MemorySearch" class="s9-search" type="search" placeholder="搜索记忆、标签、reuse_advice…" aria-label="搜索记忆">
          <select id="s9MemoryCategory" class="s9-search" style="flex:0 1 170px;border-radius:999px;" aria-label="按分类筛选"><option value="all">全部分类</option></select>
          <div class="s9-row" id="s9MemoryFilters" role="group" aria-label="记忆筛选">
            <button class="s9-filter is-active" type="button" data-s9-memfilter="all">全部</button>
            <button class="s9-filter" type="button" data-s9-memfilter="used">本轮引用</button>
            <button class="s9-filter" type="button" data-s9-memfilter="verified">已验证</button>
            <button class="s9-filter" type="button" data-s9-memfilter="pending">待复核</button>
            <button class="s9-filter" type="button" data-s9-memfilter="archived">已归档</button>
            <button class="s9-filter" type="button" data-s9-memfilter="expired">已过期</button>
          </div>
        </div>
        <div class="s9-grid-2" id="s9MemoryList"><div class="s9-empty">正在读取记忆…</div></div>
        <p class="s9-sub" style="margin-top:10px;">删除属于重要操作：提交后进入「人工审批中心」，审批通过才会真正删除；归档可恢复；普通编辑会保留 edited_at 与人工修改标记。</p>
      </section>`);
  }

  // ---------------------------------------------------------------------------
  // Loaders
  // ---------------------------------------------------------------------------
  async function loadEvidence() {
    try { S9.evidence = await apiJson('/api/evidence?include_expired=true&limit=100'); } catch (e) { S9.evidence = { items: [], count: 0, expired_count: 0, notice: '证据库暂时不可用' }; }
    renderGovernance();
  }
  async function loadApprovalsAndRun() {
    try { S9.approvals = await apiJson('/api/approvals?limit=200'); } catch (e) { /* keep previous */ }
    const rid = state.completion && state.completion.run_id;
    if (rid) {
      try { S9.currentRun = await apiJson(`/api/runs/${rid}`); } catch (e) { S9.currentRun = null; }
    }
    renderGovernance();
    renderMetrics();
  }
  async function loadRuns() {
    try { S9.runs = await apiJson('/api/runs?limit=10'); } catch (e) { S9.runs = { runs: [] }; }
  }
  async function loadTasks() {
    try { S9.tasks = await apiJson('/api/tasks?limit=80'); } catch (e) { S9.tasks = { tasks: [] }; }
    renderTaskList();
  }
  async function loadDocs() {
    try {
      const data = await apiJson('/api/assets');
      S9.docs = ((data && data.assets) || []).filter((a) => a && !['logo', 'product'].includes(a.kind));
    } catch (e) { S9.docs = []; }
    renderDocs();
  }
  async function loadMemoryIntel() {
    try { await OFO.loadMemory({ silent: true, render: true }); } catch (e) { /* ignore */ }
    renderMemoryList(true);
  }
  async function refreshAfterRun() {
    const rid = state.completion && state.completion.run_id;
    if (!rid) return;
    S9.lastRunId = rid;
    await Promise.all([loadApprovalsAndRun(), loadRuns().then(() => renderGovernance(true))]);
    try { S9.currentRun = await apiJson(`/api/runs/${rid}`); } catch (e) { /* ignore */ }
    renderGovernance(true);
    renderStudioInsights(true);
    renderDealsInsights(true);
    renderMemoryList(true);
    renderMetrics();
  }

  // ---------------------------------------------------------------------------
  // Command bar + metrics
  // ---------------------------------------------------------------------------
  function computeProgress() {
    if (state.completion && ['completed', 'completed_with_warnings'].includes(state.completion.status)) return 100;
    if (!state.running && !state.paused) return 0;
    const stage = Math.max(0, Math.min(6, Number(state.stage) || 0));
    let value = (stage / 6) * 100;
    if (state.running) value += Math.min(10, ((Number(state.eventCount) || 0) / 33) * 10);
    if (state.completion && state.completion.status === 'needs_human_review') return Math.min(95, Math.max(42, Math.round(value)));
    return Math.max(0, Math.min(99, Math.round(value)));
  }
  function runStatusLabel() {
    if (state.running && state.paused) return '已暂停 · 事件缓冲';
    if (state.running) return '协同运行中';
    if (state.completion) return STATUS_LABEL[state.completion.status] || '已结束';
    if (state.userAborted) return '已停止';
    return '待命';
  }
  function pendingApprovalsForCurrent() {
    const list = (S9.approvals && S9.approvals.approvals) || [];
    const rid = state.completion && state.completion.run_id;
    return list.filter((a) => a.status === 'pending' && (rid ? a.run_id === rid : true));
  }
  function currentRunApprovals() {
    const list = (S9.approvals && S9.approvals.approvals) || [];
    const rid = state.completion && state.completion.run_id;
    if (rid) return list.filter((a) => a.run_id === rid);
    return [];
  }
  function globalPendingApprovals() {
    return ((S9.approvals && S9.approvals.approvals) || []).filter((a) => a.run_id == null && a.status === 'pending');
  }

  function renderCommand() {
    if (!document.getElementById('s9CommandBar')) return;
    const product = (state.lastRunInput && state.lastRunInput.product_name) || (OFO.els.productName && OFO.els.productName.value.trim()) || '尚未选择产品';
    const country = (state.lastRunInput && state.lastRunInput.target_country) || (OFO.els.targetCountry && OFO.els.targetCountry.value) || '—';
    const channel = (state.lastRunInput && state.lastRunInput.target_channel) || (OFO.els.targetChannel && OFO.els.targetChannel.value) || '—';
    const modeRaw = state.lastEngineMode || (state.health && state.health.engine_mode) || '';
    const mode = modeRaw === 'real' ? '真实 LLM' : modeRaw === 'sandbox' ? '高保真沙箱' : modeRaw === 'sandbox_fallback' ? '沙箱降级' : '模式检测中';
    const progress = computeProgress();
    const set = (id, value) => { const n = document.getElementById(id); if (n) n.textContent = value; };
    set('s9CmdProduct', product);
    set('s9CmdMarket', `市场 ${country}`);
    set('s9CmdChannel', `渠道 ${channel}`);
    set('s9CmdMode', `运行模式 ${mode}`);
    set('s9CmdProgressMeta', `${Math.min(6, Number(state.stage) || 0)} / 6 阶段 · ${Number(state.eventCount) || 0} 事件`);
    set('s9CmdStatus', runStatusLabel());
    set('s9CmdRunId', `RUN ${state.completion && state.completion.run_id ? state.completion.run_id : (state.running ? '进行中' : '—')}`);
    const pausedTag = document.getElementById('s9CmdPausedTag'); if (pausedTag) pausedTag.hidden = !state.paused;
    const reconnect = document.getElementById('s9CmdReconnect'); if (reconnect) { reconnect.hidden = !state.reconnectCount; reconnect.textContent = `重连 ${state.reconnectCount} 次`; }
    const fill = document.getElementById('s9ProgressFill'); if (fill) fill.style.width = `${progress}%`;
    set('s9ProgressText', state.paused ? `已暂停 · ${progress}%` : `${progress}%${progress >= 100 ? ' · 完成' : ''}`);
    const pause = document.getElementById('s9PauseBtn'), cont = document.getElementById('s9ContinueBtn'), start = document.getElementById('s9StartBtn'), stop = document.getElementById('s9StopBtn'), retry = document.getElementById('s9RetryBtn');
    if (pause) pause.disabled = !state.running || state.paused;
    if (cont) cont.disabled = !state.paused;
    if (start) start.disabled = Boolean(state.running);
    if (stop) stop.disabled = !state.running;
    if (retry) retry.disabled = Boolean(state.running);
  }

  function renderMetrics() {
    const host = document.getElementById('s9Metrics');
    if (!host) return;
    const c = state.completion || {};
    const ms = c.market_score || null;
    const risk = c.risk_center || null;
    const bm = c.business_metrics || null;
    const q = c.quote_summary || {};
    const leads = state.leads || {};
    const leadCount = Number.isFinite(Number(leads.count)) ? Number(leads.count) : ((leads.leads || []).length);
    const pending = pendingApprovalsForCurrent().length;
    const progress = computeProgress();
    const cards = [];
    cards.push({
      label: '市场机会评分', value: ms ? `${num(ms.score, 1)}<small>/100 · ${esc(ms.grade || '')}</small>` : '尚无数据',
      sub: ms ? brief(ms.label || '', 26) : '运行市场雷达后生成', cls: ms ? (ms.score >= 85 ? 'is-green' : ms.score >= 70 ? 'is-amber' : 'is-red') : '',
    });
    cards.push({
      label: '合规风险等级', value: risk ? esc(risk.overall_label || '—') : '尚无数据',
      sub: risk ? `高风险 ${risk.high_count ?? 0} 项 · 待审批 ${pending} 项` : '规则扫描后生成', cls: risk ? (['high', 'critical'].includes(risk.overall) ? 'is-red' : risk.overall === 'medium' ? 'is-amber' : 'is-green') : '',
    });
    cards.push({
      label: '报价毛利率', value: bm && bm.gross_margin_rate != null ? pct(bm.gross_margin_rate, 1) : '—',
      sub: bm ? '工具口径 · 未扣物流税费' : '尚无报价数据', cls: '',
    });
    cards.push({
      label: '净利润率', value: bm && bm.net_margin_rate != null ? pct(bm.net_margin_rate, 2) : '—',
      sub: bm ? '100 件档 · 来自报价工具' : '尚无报价数据', cls: bm ? 'is-green' : '',
    });
    cards.push({
      label: '有效询盘数量', value: `${leadCount}<small>条</small>`,
      sub: '独立站真实留资（本地）', cls: leadCount ? 'is-green' : '',
    });
    cards.push({
      label: '待审批任务', value: `${pending}<small>项</small>`,
      sub: pending ? '人工确认前不放行' : '无待处理阻断项', cls: pending ? 'is-amber' : '',
    });
    cards.push({
      label: '当前项目完成度', value: `${progress}<small>%</small>`,
      sub: c.status ? (STATUS_LABEL[c.status] || c.status) : '尚无运行结果', cls: progress >= 100 ? 'is-green' : '',
    });
    host.innerHTML = cards.map((x) => `<div class="s9-metric ${x.cls}"><div class="s9-metric-label">${esc(x.label)}</div><div class="s9-metric-value">${x.value}</div><div class="s9-metric-sub">${esc(x.sub)}</div></div>`).join('');
  }

  // ---------------------------------------------------------------------------
  // Agent collaboration detail
  // ---------------------------------------------------------------------------
  function makeAgentCardsInteractive() {
    $$('#teamStrip .agent-card').forEach((card) => {
      const id = card.dataset.agent || '';
      if (!id) return;
      card.setAttribute('role', 'button');
      card.setAttribute('tabindex', '0');
      card.setAttribute('aria-label', `查看 ${AGENT_META[id] ? AGENT_META[id].name : id} 的任务、输入、输出、工具与日志`);
      card.title = '点击查看该 Agent 的输入 / 输出 / 工具调用 / 执行日志';
    });
  }
  function selectAgent(agentId) {
    if (!agentId) return;
    S9.selectedAgent = S9.selectedAgent === agentId ? agentId : agentId;
    $$('#teamStrip .agent-card').forEach((card) => card.classList.toggle('is-selected', card.dataset.agent === agentId));
    renderAgentDetail(true);
  }
  function renderAgentDetail(force = false) {
    const host = document.getElementById('s9AgentDetail');
    if (!host) return;
    const id = S9.selectedAgent;
    if (!id) { host.hidden = true; return; }
    host.hidden = false;
    const meta = AGENT_META[id] || { name: id, role: '', icon: '#i-terminal', code: 'AGENT' };
    const scheduler = (state.completion && state.completion.scheduler) || null;
    const tasks = (scheduler && Array.isArray(scheduler.tasks) ? scheduler.tasks : []).filter((t) => t.agent_id === id);
    const events = (state.agentEvents || []).filter((e) => e.agent_id === id);
    const lastTask = tasks[tasks.length - 1] || null;
    const lastEvent = events[events.length - 1] || null;
    const card = $(`#teamStrip .agent-card[data-agent="${id}"]`);
    const cardStatus = card ? (card.querySelector('.agent-status-text') || {}).textContent || '' : '';
    const status = lastTask ? lastTask.status : (state.running && events.length ? 'running' : (events.length ? 'completed' : 'idle'));
    const statusLabel = { completed: '已完成', failed: '失败', running: '执行中', idle: '等待执行' }[status] || status || '等待执行';
    const inputRefs = lastTask ? (lastTask.input_refs || []) : [];
    const outputRefs = lastTask ? (lastTask.output_refs || []) : [];
    const tools = lastTask ? (lastTask.tool_calls || []) : [];
    const errors = tasks.filter((t) => t.status === 'failed' || t.error_code);
    const logs = events.slice(-10).reverse();
    const current = lastEvent ? brief(lastEvent.message || '', 280) : (state.running ? '等待该 Agent 的第一个事件…' : '尚未执行。点击启动后，Agent 会真实运行并记录输入、输出与工具调用。');
    const history = tasks.length ? tasks.map((t) => `<div class="s9-agent-log-item"><b>#${esc(t.attempt)} · ${esc(t.status || '')}</b>${esc(when(t.started_at))} → ${esc(when(t.ended_at))} · ${num(t.duration_ms, 0)}ms</div>`).join('') : '<p class="s9-muted">本轮尚未产生调度记录。</p>';
    const logHtml = logs.length ? logs.map((e) => `<div class="s9-agent-log-item"><b>${esc(e.action_type || 'event')}</b>${esc(when(e.timestamp))}<br>${esc(brief(e.message || '', 200))}</div>`).join('') : '<p class="s9-muted">尚无执行日志。</p>';
    host.innerHTML = `
      <div class="s9-agent-detail-head">
        <div class="s9-agent-detail-title">
          <span class="s9-agent-detail-icon"><svg class="icon" aria-hidden="true"><use href="${meta.icon}"></use></svg></span>
          <div><h3>${esc(meta.name)} <span class="s9-tag ${status === 'completed' ? 'is-green' : status === 'failed' ? 'is-red' : status === 'running' ? 'is-amber' : ''}">${esc(statusLabel)}</span></h3><div class="s9-agent-detail-role">${esc(meta.role)} · ${esc(meta.code)} · ${esc(cardStatus || '')}</div></div>
        </div>
        <button class="s9-btn is-small" type="button" data-s9-agent-close>关闭详情</button>
      </div>
      <div class="s9-agent-detail-grid">
        <div class="s9-agent-box">
          <h4>当前任务 · 执行状态</h4>
          <div class="s9-agent-current">${esc(current)}</div>
          <dl class="s9-kv">
            <dt>执行次数</dt><dd>${tasks.length || (events.length ? 1 : 0)} 次任务执行（含重试 ${tasks.length ? Math.max(0, tasks.length - 1) : 0}）</dd>
            <dt>最近开始</dt><dd>${lastTask ? esc(when(lastTask.started_at)) : '—'}</dd>
            <dt>最近结束</dt><dd>${lastTask ? esc(when(lastTask.ended_at)) : '—'}</dd>
            <dt>错误 / 重试</dt><dd>${errors.length ? errors.map((t) => `${esc(t.error_code || 'ERROR')} → ${esc(t.retry_state || '')}`).join('；') : '无错误'}</dd>
            <dt>人工接管</dt><dd>${lastTask && lastTask.human_takeover ? '是' : '否（可在审批中心接管）'}</dd>
          </dl>
        </div>
        <div class="s9-agent-box">
          <h4>输入数据 / 依赖</h4>
          ${inputRefs.length ? `<div class="s9-chips">${inputRefs.map((x) => `<span class="s9-chip">${esc(x)}</span>`).join('')}</div>` : '<p class="s9-muted">运行结束后显示输入引用。</p>'}
          <h4 style="margin-top:11px;">输出引用</h4>
          ${outputRefs.length ? `<div class="s9-chips">${outputRefs.map((x) => `<span class="s9-chip">${esc(x)}</span>`).join('')}</div>` : '<p class="s9-muted">尚无输出引用。</p>'}
        </div>
        <div class="s9-agent-box">
          <h4>工具调用（真实入参 / 出参已留痕）</h4>
          ${tools.length ? tools.map((x) => `<div class="s9-agent-log-item"><b>${x.success ? 'OK' : 'ERR'}</b>${esc(x.tool_name)} · ${num(x.duration_ms, 2)} ms</div>`).join('') : '<p class="s9-muted">本轮该 Agent 没有工具调用。</p>'}
        </div>
        <div class="s9-agent-box" style="grid-column: span 2;">
          <h4>执行日志 · 本轮真实事件</h4>
          <div class="s9-agent-log">${logHtml}</div>
        </div>
        <div class="s9-agent-box">
          <h4>历史任务记录</h4>
          ${history}
        </div>
      </div>`;
  }

  // ---------------------------------------------------------------------------
  // Governance: evidence / risk / scheduler / approvals
  // ---------------------------------------------------------------------------
  function govKey() {
    return JSON.stringify([
      S9.activeGovTab, S9.evFilter,
      S9.evidence && S9.evidence.updated_at, S9.evidence && (S9.evidence.items || []).length,
      state.completion && state.completion.run_id,
      S9.approvals && S9.approvals.counts,
      S9.currentRun && S9.currentRun.release_status,
      S9.runs && (S9.runs.runs || []).length,
      state.memory && state.memory.updated_at,
    ]);
  }
  function renderGovernance(force = false) {
    const host = document.getElementById('s9GovBody');
    if (!host) return;
    const key = govKey();
    if (!force && S9.keys.gov === key) return;
    S9.keys.gov = key;
    const c = state.completion || {};
    const riskCount = c.risk_center ? (c.risk_center.items || []).length : 0;
    const evidenceCount = S9.evidence ? S9.evidence.count : 0;
    const sched = c.scheduler || (S9.currentRun && S9.currentRun.scheduler) || null;
    const taskCount = sched ? (sched.tasks || []).length : 0;
    const pending = pendingApprovalsForCurrent().length;
    const tabs = [
      ['risk', '风险中心', riskCount || ''],
      ['evidence', '市场情报 / 证据库', evidenceCount || ''],
      ['scheduler', 'Agent 调度中心', taskCount || ''],
      ['approvals', '人工审批中心', pending || ''],
    ];
    host.innerHTML = `
      <div class="s9-tabs" role="tablist" aria-label="治理与证据中心">
        ${tabs.map(([keyName, label, count]) => `<button class="s9-tab ${S9.activeGovTab === keyName ? 'is-active' : ''}" type="button" role="tab" aria-selected="${S9.activeGovTab === keyName}" data-s9-tab="${keyName}">${esc(label)}${count !== '' ? `<span class="count">${count}</span>` : ''}</button>`).join('')}
      </div>
      <div class="s9-tab-panel" id="s9GovPanel">${govPanelHtml()}</div>`;
  }
  function govPanelHtml() {
    if (S9.activeGovTab === 'evidence') return evidencePanelHtml();
    if (S9.activeGovTab === 'scheduler') return schedulerPanelHtml();
    if (S9.activeGovTab === 'approvals') return approvalsPanelHtml();
    return riskPanelHtml();
  }
  function riskPanelHtml() {
    const c = state.completion || null;
    const risk = c && c.risk_center;
    if (!risk) return `<div class="s9-empty">尚无运行结果。完成一次协同后，这里会列出市场、合规、价格、付款、物流与证据缺失风险，并为每一项提供处理入口。<br><span class="s9-muted">运行可真实触发 v1 合规驳回、v2 复检通过、过期证据提醒与人工审批阻断。</span></div>`;
    const items = risk.items || [];
    return `
      <div class="s9-row" style="margin-bottom:10px;">
        <span class="s9-tag ${['high', 'critical'].includes(risk.overall) ? 'is-red' : risk.overall === 'medium' ? 'is-amber' : 'is-green'}">整体风险 ${esc(risk.overall_label || '—')}</span>
        <span class="s9-tag">高风险 ${risk.high_count || 0} 项</span>
        <span class="s9-tag is-amber">待审批 ${risk.pending_approval_count || 0} 项</span>
        <button class="s9-btn is-small is-amber" type="button" data-s9-target="approvals">前往审批</button>
      </div>
      <div class="s9-grid-2">
        ${items.length ? items.map((it) => `
          <div class="s9-item s9-risk is-${esc(it.severity || 'info')}">
            <div class="s9-item-top"><span class="s9-tag ${['high', 'critical'].includes(it.severity) ? 'is-red' : it.severity === 'medium' ? 'is-amber' : 'is-blue'}">${esc(it.severity || 'info')}</span><span class="s9-tag">${esc(it.category || '风险')}</span></div>
            <h4>${esc(it.title || '')}</h4>
            <p>${esc(it.detail || '')}</p>
            <div class="s9-item-actions"><button class="s9-btn is-small" type="button" data-s9-target="${esc((it.action && it.action.target) || 'evidence')}">${esc((it.action && it.action.label) || '查看处理入口')} →</button></div>
          </div>`).join('') : '<div class="s9-empty">本轮未识别到需处理的显式风险；仍请人工复核证据与条款。</div>'}
      </div>
      <p class="s9-sub" style="margin-top:10px;">${esc(risk.note || '')}</p>`;
  }

  function scoreFactorHtml(ms) {
    return (ms.factors || []).map((f) => {
      const width = f.max ? Math.max(0, Math.min(100, (Number(f.score) / Number(f.max)) * 100)) : 0;
      return `<div class="s9-factor"><div class="s9-factor-head"><b>${esc(f.label)}</b><span class="s9-mono">${num(f.score, 1)} / ${num(f.max, 0)}</span></div><div class="s9-factor-track"><span style="width:${width}%"></span></div><div class="s9-factor-desc">${esc(f.rationale || '')}</div></div>`;
    }).join('');
  }

  function evidencePanelHtml() {
    const ev = S9.evidence;
    const c = state.completion || null;
    const ms = c && c.market_score;
    const evItems = (ev && ev.items) || [];
    const filtered = S9.evFilter === 'all' ? evItems : evItems.filter((i) => i.kind === S9.evFilter);
    const filters = [['all', '全部'], ['market', '市场情报'], ['compliance', '合规规则'], ['trade', '报价假设'], ['platform', '平台审核']];
    const chain = c && (c.compliance_chain || null);
    const rules = chain && chain.rules ? chain.rules : [];
    const alerts = (ev && (ev.expired_count || ev.expiring_count)) ? `${ev.expired_count || 0} 条已过期 · ${ev.expiring_count || 0} 条即将到期` : '全部在有效期内';
    return `
      ${ms ? `<div class="s9-item" style="margin-bottom:11px;">
        <div class="s9-item-top"><span class="s9-tag is-amber">市场机会评分</span><span class="s9-tag">${esc(ms.grade)} · ${esc(ms.label)}</span><span class="s9-tag">演示启发式</span></div>
        <div class="s9-row" style="align-items:baseline;gap:12px;"><strong style="font-family:var(--display);font-size:34px;color:#f0cc88;">${num(ms.score, 1)}<small style="font-family:var(--ui);font-size:12px;color:rgba(244,236,221,.5);"> / 100</small></strong><span class="s9-sub" style="margin:0;max-width:700px;">${esc(ms.method || '')}</span></div>
        <div class="s9-grid-2" style="margin-top:10px;">${scoreFactorHtml(ms)}</div>
        <p class="s9-sub" style="margin-top:9px;"><b>不确定性：</b>${esc((ms.uncertainties || []).join(' '))}</p>
        <p class="s9-sub"><b>免责声明：</b>${esc(ms.disclaimer || '')}</p>
      </div>` : `<div class="s9-empty" style="margin-bottom:11px;">市场机会评分将在运行后生成，并逐项解释价格空间、合规可满足性、证据覆盖、市场匹配与平台就绪度。不会使用虚构的市场规模或实时竞品数据。</div>`}
      <div class="s9-row" style="justify-content:space-between;margin-bottom:9px;">
        <div class="s9-row" role="group" aria-label="证据类型筛选">${filters.map(([k, label]) => `<button class="s9-mkt-tab ${S9.evFilter === k ? 'is-active' : ''}" type="button" data-s9-evfilter="${k}">${esc(label)}</button>`).join('')}</div>
        <span class="s9-tag ${(ev && ev.expired_count) ? 'is-red' : 'is-green'}">${esc(alerts)}</span>
      </div>
      <p class="s9-sub" style="margin-bottom:9px;">${esc((ev && ev.notice) || '证据库是离线内置索引，不是实时抓取。')}</p>
      <div class="s9-grid-2">${filtered.map((it) => `
        <div class="s9-item">
          <div class="s9-item-top"><span class="s9-tag ${it.expired ? 'is-red' : it.freshness === 'expiring' ? 'is-amber' : 'is-green'}">${esc(it.freshness_label || '')}</span><span class="s9-tag">${esc(it.kind_label || KIND_LABEL[it.kind] || it.kind || '')}</span><span class="s9-tag ${it.is_live ? 'is-green' : 'is-blue'}">${it.is_live ? '实时' : '离线索引 / 快照'}</span></div>
          <h4>${esc(it.title || it.id || '')}</h4>
          <p>${esc(it.summary || '')}</p>
          <dl class="s9-kv">
            <dt>发布机构</dt><dd>${esc(it.publisher || '—')}</dd>
            <dt>原始来源</dt><dd>${it.url ? `<a class="s9-source-link" href="${esc(it.url)}" target="_blank" rel="noopener noreferrer">${esc(it.url)}</a>` : '内置快照（无外部链接）'}</dd>
            <dt>发布 / 生效</dt><dd>${esc(it.published_at || '—')} · 有效期至 ${esc(it.valid_until || '—')}</dd>
            <dt>获取时间</dt><dd>${esc(when(it.retrieved_at))}</dd>
            <dt>适用范围</dt><dd>${esc((it.countries || []).join(' / ') || '—')}</dd>
            <dt>可信状态</dt><dd>${esc(it.trust_label || '')}</dd>
            <dt>证据提示</dt><dd>${esc(it.caveat || '')}</dd>
          </dl>
          <div class="s9-item-meta">${esc(it.id || '')} · ${esc(it.access_method || '')}</div>
        </div>`).join('')}</div>
      ${chain ? `<div class="s9-item" id="s9ComplianceChain" style="margin-top:12px;">
        <div class="s9-item-top"><span class="s9-tag is-amber">合规证据链</span><span class="s9-tag ${chain.final_version ? 'is-green' : 'is-red'}">最终版本 ${esc(chain.final_version || '—')}</span><span class="s9-tag">${esc(chain.review_history ? chain.review_history.length : 0)} 轮复核</span><span class="s9-tag is-blue">待人工确认规则 ${esc((chain.pending_human_rules || []).length)} 条</span></div>
        <h4>v1 被驳回的原因 → v2 改了什么 → 为什么复检通过</h4>
        ${(chain.rejections || []).length ? chain.rejections.map((r) => `<p><b>v${esc(String(r.version || '').replace(/^v/, ''))} · 第 ${esc(r.round || '—')} 轮驳回：</b>违规 ${r.violations.length} 项、缺失披露 ${r.missing_disclosures.length} 项、平台红线 ${r.platform_risks.length} 项。${r.violations.concat(r.missing_disclosures).slice(0,3).map((x) => `${esc(x.label || '')}${x.regulated || ''}`).join('；')}</p>`).join('') : '<p class="s9-muted">本轮没有驳回记录。</p>'}
        ${(chain.resolved_previous || []).length ? `<p><b>复检确认：</b>${esc(chain.resolved_previous.slice(0, 4).join('；'))}</p>` : ''}
        <div class="s9-table-wrap" style="margin-top:9px;"><table class="s9-table" style="min-width:900px;"><thead><tr><th>规则 / 披露</th><th>级别</th><th>适用国家 / 范围</th><th>触发 / 要求</th><th>官方来源 / 证据</th><th>检查时间</th><th>人工审核状态</th></tr></thead><tbody>
          ${rules.map((r) => `<tr>
            <td><b>${esc(r.rule_name || r.rule_code || '')}</b><br><span class="s9-muted">${esc(r.rule_code || '')}</span></td>
            <td><span class="s9-tag ${['high', 'critical'].includes(r.risk_level) ? 'is-red' : r.risk_level === 'medium' ? 'is-amber' : 'is-blue'}">${esc(r.risk_label || r.risk_level || '')}</span></td>
            <td>${esc(r.country || '—')} · ${esc(r.scope || '')}</td>
            <td>${esc(brief(r.trigger || '', 130))}${r.suggestion && r.suggestion !== r.trigger ? `<br><span class="s9-muted">建议：${esc(brief(r.suggestion, 100))}</span>` : ''}</td>
            <td>${esc(r.official_source || '—')}${r.evidence_url ? `<br><a class="s9-source-link" href="${esc(r.evidence_url)}" target="_blank" rel="noopener noreferrer">${esc(r.evidence_id || '来源链接')}</a>` : (r.evidence_id ? `<br><span class="s9-code">${esc(r.evidence_id)}</span>` : '')}<br><span class="s9-muted">${esc(r.publisher || '')}</span></td>
            <td>${esc(when(r.checked_at))}</td>
            <td><span class="s9-tag ${r.human_review_status === 'pending_human' ? 'is-amber' : 'is-green'}">${esc(r.human_review_label || r.human_review_status || '')}</span></td>
          </tr>`).join('')}
        </tbody></table></div>
        <p class="s9-sub" style="margin-top:8px;">${esc(chain.claim || '')} ${esc(chain.disclaimer || '')}</p>
      </div>` : '<div class="s9-empty" style="margin-top:11px;">运行后，这里会逐条列出规则名称、适用范围、风险等级、触发原因、官方来源、检查时间、修改建议与人工审核状态，并展示 v1 驳回 → v2 修复 → 复检通过的证据链。</div>'}
    `;
  }

  function schedulerPanelHtml() {
    const sched = (state.completion && state.completion.scheduler) || (S9.currentRun && S9.currentRun.scheduler) || (S9.runs && S9.runs.runs && S9.runs.runs[0] && S9.runs.runs[0].scheduler) || null;
    if (!sched || !sched.tasks || !sched.tasks.length) return '<div class="s9-empty">尚无运行记录。启动多 Agent 协同后，这里会记录每次任务执行的 Run ID、Agent、尝试次数、输入 / 输出引用、工具调用、开始 / 结束时间、错误、重试与人工接管状态。</div>';
    const tasks = sched.tasks || [];
    const agents = sched.agents || [];
    return `
      <div class="s9-row" style="margin-bottom:9px;"><span class="s9-tag is-amber">RUN ${esc(sched.run_id || '—')}</span><span class="s9-tag">${tasks.length} 次真实执行</span><span class="s9-tag">${agents.length} 个 Agent</span><span class="s9-tag is-blue">输入引用 → 输出引用</span></div>
      <div class="s9-sched-agent">${agents.map((a) => `<span class="s9-sched-chip"><b>${esc(a.agent_name || a.agent_id)}</b>${esc(a.executions)} 次 · ${esc(a.status || '')}</span>`).join('')}</div>
      <div class="s9-table-wrap"><table class="s9-table s9-sched-table"><thead><tr><th>Agent / 角色</th><th>尝试</th><th>状态</th><th>开始 → 结束</th><th>耗时</th><th>输入引用 → 输出引用</th><th>工具调用</th><th>错误 / 重试</th></tr></thead><tbody>
        ${tasks.map((t) => `<tr>
          <td><b>${esc(t.agent_name || t.agent_id)}</b><br><span class="s9-muted">${esc(t.role || '')}</span><br><span class="s9-code">${esc(t.task_id || '')}</span></td>
          <td>#${esc(t.attempt || 1)}</td>
          <td><span class="s9-tag ${t.status === 'failed' ? 'is-red' : t.status === 'completed' ? 'is-green' : 'is-amber'}">${esc(t.status || '')}</span></td>
          <td>${esc(when(t.started_at))}<br>→ ${esc(when(t.ended_at))}</td>
          <td>${num(t.duration_ms, 0)} ms</td>
          <td>${(t.input_refs || []).map((x) => `<span class="s9-code">${esc(x)}</span>`).join(' ')}<br><span class="s9-muted">↓</span><br>${(t.output_refs || []).map((x) => `<span class="s9-code">${esc(x)}</span>`).join(' ')}</td>
          <td>${(t.tool_calls || []).length ? (t.tool_calls || []).map((x) => `<span class="s9-code">${esc(x.tool_name)}${x.success ? '' : ' (ERR)'}</span>`).join(' ') : '<span class="s9-muted">—</span>'}</td>
          <td>${t.error_code ? `<span class="s9-tag is-red">${esc(t.error_code)}</span><br>${esc(brief(t.error_message || '', 80))}` : '<span class="s9-muted">无</span>'}${t.retry_state && t.retry_state !== 'none' ? `<br><span class="s9-tag is-amber">${esc(t.retry_state)}</span>` : ''}${t.human_takeover ? '<br><span class="s9-tag is-blue">人工接管</span>' : ''}</td>
        </tr>`).join('')}
      </tbody></table></div>
      <p class="s9-sub" style="margin-top:9px;">任务记录是实际执行的审计账本，不是页面动画：本地化 / 合规官在 v1、v2 各执行一次，因此显示 7 次真实任务（含 2 轮合规复核）。QA 故障注入会额外记录失败尝试与重试，不影响正常运行的 33 事件口径。</p>`;
  }

  function approvalsPanelHtml() {
    const items = currentRunApprovals();
    const globals = globalPendingApprovals();
    const c = state.completion || null;
    const gate = c && c.release_gate;
    const runReleased = S9.currentRun && S9.currentRun.release_status === 'released_local';
    const pending = items.filter((a) => a.status === 'pending' && a.blocking);
    const rejected = items.filter((a) => a.status === 'rejected' && a.blocking);
    let gateCls = '', gateText = '';
    if (!c) { gateCls = ''; gateText = '尚无运行；审批会在协同完成后自动生成：合规、税费、数据时效、付款、发布与邮件发送。'; }
    else if (runReleased) { gateCls = 'is-ready'; gateText = '本轮已完成本地放行检查（本地记录）；本系统未连接外部建站、广告或邮件平台，不能视为已对外发布。'; }
    else if (rejected.length) { gateCls = 'is-rejected'; gateText = `存在 ${rejected.length} 项被驳回的阻断审批，不能放行。`; }
    else if (pending.length) { gateCls = ''; gateText = `还有 ${pending.length} 项阻断性审批待处理；对外发布与邮件发送均被阻断。`; }
    else if (items.length) { gateCls = 'is-ready'; gateText = '所有阻断性审批已通过；可以执行本地放行检查（不连接外部平台）。'; }
    else { gateText = '本轮没有审批记录。'; }
    const card = (a) => {
      const status = a.status || 'pending';
      return `<div class="s9-item s9-approval is-${esc(status)}">
        <div class="s9-item-top"><span class="s9-tag ${status === 'approved' ? 'is-green' : status === 'rejected' ? 'is-red' : 'is-amber'}">${status === 'approved' ? '已通过' : status === 'rejected' ? '已驳回' : '待审批'}</span><span class="s9-tag ${['high', 'critical'].includes(a.risk_level) ? 'is-red' : 'is-amber'}">${esc(a.risk_level || '')}</span>${a.blocking ? '<span class="s9-tag is-blue">阻断性</span>' : ''}${a.run_id ? '' : '<span class="s9-tag">记忆管理</span>'}</div>
        <h4>${esc(a.title || a.action || '')}</h4>
        <p>${esc(a.reason || '')}</p>
        <div class="s9-item-meta">${esc(a.action || '')}${a.target_country ? ` · ${esc(a.target_country)}` : ''}${a.product_name ? ` · ${esc(a.product_name)}` : ''} · 创建 ${esc(when(a.created_at))}${a.decided_at ? ` · 处理 ${esc(when(a.decided_at))}` : ''}</div>
        ${(a.evidence_refs || []).length ? `<div class="s9-chips" style="margin-top:6px;">${a.evidence_refs.slice(0, 6).map((id) => `<span class="s9-chip">${esc(id)}</span>`).join('')}</div>` : ''}
        ${status === 'pending' ? `<textarea id="s9Note-${esc(a.id)}" placeholder="审批备注（可选）：记录人工判断、补充条件或驳回原因…" aria-label="审批备注"></textarea>
          <div class="s9-item-actions"><button class="s9-btn is-small is-primary" type="button" data-s9-approve="${esc(a.id)}">通过</button><button class="s9-btn is-small is-danger" type="button" data-s9-reject="${esc(a.id)}">驳回</button></div>` : `<div class="s9-item-meta">审批人：${esc(a.reviewer || '—')}${a.note ? ` · 备注：${esc(a.note)}` : ''}</div>`}
      </div>`;
    };
    return `
      <div class="s9-gate ${gateCls}" id="s9GateBox">${esc(gateText)}</div>
      <div class="s9-row" style="margin-bottom:10px;">
        <span class="s9-tag is-amber">待审批 ${pending.length} 项</span><span class="s9-tag">本轮共 ${items.length} 项</span>
        <button class="s9-btn is-small is-amber" type="button" data-s9-release ${(!c || pending.length || rejected.length || runReleased) ? 'disabled' : ''}>执行本地放行检查</button>
        <span class="s9-muted" style="font-size:10.5px;">本地放行 ≠ 外部发布；不会发送邮件或上线页面。</span>
      </div>
      ${items.length ? `<div class="s9-grid-2">${items.map(card).join('')}</div>` : '<div class="s9-empty">运行完成后自动生成审批清单。运行期间不会自动向外发布或发送任何邮件。</div>'}
      ${globals.length ? `<div class="s9-item" style="margin-top:11px;"><div class="s9-item-top"><span class="s9-tag is-amber">全局 · 记忆删除审批</span></div><div class="s9-grid-2">${globals.map(card).join('')}</div></div>` : ''}
      <p class="s9-sub" style="margin-top:10px;">审批只在本机留存：通过 / 驳回、审批人、备注与时间都会写入本地 approvals.json；不上传到外部平台。当前未连接任何真实发布、广告或 SMTP 服务。</p>`;
  }

  async function refreshGovernanceState() {
    try { S9.approvals = await apiJson('/api/approvals?limit=200'); } catch (e) { /* ignore */ }
    const rid = state.completion && state.completion.run_id;
    if (rid) { try { S9.currentRun = await apiJson(`/api/runs/${rid}`); } catch (e) { /* ignore */ } }
    renderGovernance(true);
    renderMetrics();
    renderDealsInsights(true);
  }
  async function decideApproval(id, decision) {
    if (S9.approvalBusy) return;
    S9.approvalBusy = true;
    try {
      const noteEl = document.getElementById(`s9Note-${id}`);
      const note = noteEl ? noteEl.value.trim() : '';
      const data = await apiJson(`/api/approvals/${id}/decision`, { method: 'POST', body: JSON.stringify({ decision, reviewer: '人类审批员', note }) });
      if (data.memory_action === 'deleted') {
        await loadMemoryIntel();
        pushToast('审批通过：该记忆已删除；来源与审批记录已留存。', 'success');
      } else if (data.memory_action === 'not_found') pushToast('审批通过，但记忆条目已不存在。', 'warning');
      else pushToast(decision === 'approved' ? '审批已通过，记录已留存。' : '审批已驳回，记录已留存。', decision === 'approved' ? 'success' : 'warning');
    } catch (error) { pushToast(`审批失败：${error.message}`, 'error'); }
    S9.approvalBusy = false;
    await refreshGovernanceState();
  }
  async function releaseCurrentRun() {
    const rid = state.completion && state.completion.run_id;
    if (!rid || S9.releaseBusy) return;
    S9.releaseBusy = true;
    try {
      const res = await fetch(`/api/runs/${rid}/release`, { method: 'POST', cache: 'no-store' });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        const detail = data.detail || data;
        pushToast(`本地放行被阻断：${detail.message || detail.status || res.status}`, 'warning');
      } else {
        pushToast(data.message || '本地放行检查完成（未连接外部平台）。', 'success');
      }
    } catch (error) { pushToast(`放行检查失败：${error.message}`, 'error'); }
    S9.releaseBusy = false;
    await refreshGovernanceState();
  }
  function handleRiskTarget(target) {
    if (target === 'approvals') { S9.activeGovTab = 'approvals'; renderGovernance(true); scrollToEl('s9Governance'); return; }
    if (target === 'evidence' || target === 'compliance') { S9.activeGovTab = 'evidence'; renderGovernance(true); scrollToEl(target === 'compliance' ? 's9ComplianceChain' : 's9Governance'); return; }
    if (target === 'quote') { OFO.navigateTo('deals'); window.setTimeout(() => scrollToEl('dealsQuotationBody'), 350); return; }
    if (target === 'setup') { OFO.navigateTo('setup'); window.setTimeout(() => scrollToEl('s9DocsPanel'), 350); return; }
    scrollToEl('s9Governance');
  }
  function scrollToEl(id) { const el = document.getElementById(id); if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' }); }

  // ---------------------------------------------------------------------------
  // Setup: docs upload + task versions
  // ---------------------------------------------------------------------------
  function renderDocs() {
    const host = document.getElementById('s9DocList');
    if (!host) return;
    const docs = S9.docs || [];
    if (!docs.length) { host.innerHTML = '<div class="s9-empty" style="grid-column:1/-1;">尚未上传资料。上传成功不会自动等同于认证通过；证据候选仍需人工核验。</div>'; return; }
    host.innerHTML = docs.map((a) => `<div class="s9-doc-item"><strong>${esc(DOC_KINDS[a.kind] || a.kind || '资料')}</strong><span>${esc(a.filename || '')}</span><span class="s9-tag">${esc(a.mime || '')}</span><span class="s9-tag ${a.kind === 'certificate' || a.kind === 'test_report' ? 'is-amber' : 'is-blue'}">${esc(a.verification_label || '待人工核验')}</span><span class="s9-muted">${esc(Math.round((Number(a.size) || 0) / 1024))} KB · ${esc(when(a.created_at))}</span></div>`).join('');
  }
  async function handleDocUpload(file) {
    if (!file || S9.docBusy) return;
    S9.docBusy = true;
    const status = document.getElementById('s9DocStatus');
    if (status) status.textContent = '上传校验中…';
    try {
      const buf = await file.arrayBuffer();
      const bytes = new Uint8Array(buf);
      let binary = '';
      for (let i = 0; i < bytes.length; i += 0x8000) binary += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
      const b64 = btoa(binary);
      const ext = (file.name.split('.').pop() || '').toLowerCase();
      const mime = file.type || (ext === 'pdf' ? 'application/pdf' : ext === 'md' || ext === 'markdown' ? 'text/markdown' : ext === 'txt' ? 'text/plain' : ext === 'png' ? 'image/png' : ext === 'jpg' || ext === 'jpeg' ? 'image/jpeg' : ext === 'webp' ? 'image/webp' : '');
      const kind = (document.getElementById('s9DocKind') || {}).value || 'other';
      const record = await apiJson('/api/assets', { method: 'POST', body: JSON.stringify({ kind, filename: file.name, mime, data_base64: b64 }) });
      if (status) status.textContent = `已上传：${record.filename || file.name} · ${record.verification_label || '待人工核验'}`;
      await loadDocs();
      pushToast(`资料已保存（${DOC_KINDS[kind] || kind}）；上传 ≠ 认证通过，已标记为待人工核验。`, 'success');
    } catch (error) {
      if (status) status.textContent = `上传失败：${error.message}`;
      pushToast(`上传失败：${error.message}`, 'error');
    }
    S9.docBusy = false;
    const input = document.getElementById('s9DocInput'); if (input) input.value = '';
  }

  function renderTaskList() {
    const host = document.getElementById('s9TaskList');
    if (!host) return;
    const tasks = (S9.tasks && S9.tasks.tasks) || [];
    if (!tasks.length) { host.innerHTML = '<div class="s9-empty">还没有保存的任务版本。点击「保存当前任务版本」创建第一份可恢复的底稿。</div>'; return; }
    host.innerHTML = tasks.slice(0, 24).map((t) => `<div class="s9-version-item"><strong>${esc(t.version || 'v1')}</strong><span>${esc(t.name || '未命名任务')}</span><div class="s9-version-actions"><button class="s9-btn is-small" type="button" data-s9-task-diff="${esc(t.id)}">差异</button><button class="s9-btn is-small is-amber" type="button" data-s9-task-restore="${esc(t.id)}">恢复</button><button class="s9-btn is-small is-danger" type="button" data-s9-task-delete="${esc(t.id)}" aria-label="删除任务版本 ${esc(t.name || '')} ${esc(t.version || '')}">删除</button></div><small>${esc(when(t.created_at))}${t.note ? ' · ' + esc(t.note) : ''}</small></div>`).join('');
  }
  async function saveTaskVersion() {
    const nameInput = document.getElementById('s9TaskName');
    const name = (nameInput && nameInput.value.trim()) || (OFO.els.productName && OFO.els.productName.value.trim()) || '未命名任务';
    const snapshot = OFO.snapshotFormInput();
    snapshot._doc_assets = (S9.docs || []).map((a) => ({ id: a.id, kind: a.kind, filename: a.filename, verification_label: a.verification_label }));
    try {
      const data = await apiJson('/api/tasks', { method: 'POST', body: JSON.stringify({ name, snapshot, note: '来自任务与素材页' }) });
      pushToast(data.message || '任务版本已保存', 'success');
      await loadTasks();
    } catch (error) { pushToast(`保存失败：${error.message}`, 'error'); }
  }
  function taskDiffHtml(task) {
    if (!task) return '';
    const all = ((S9.tasks && S9.tasks.tasks) || []).filter((t) => t.name === task.name).sort((a, b) => String(a.created_at).localeCompare(String(b.created_at)));
    const idx = all.findIndex((t) => t.id === task.id);
    const baseline = idx > 0 ? all[idx - 1] : null;
    const current = baseline ? baseline.snapshot : OFO.snapshotFormInput();
    const rows = [];
    Object.keys(FIELD_LABELS).forEach((key) => {
      const a = String((task.snapshot || {})[key] ?? '');
      const b = String(current[key] ?? '');
      if (a !== b) rows.push(`<div class="s9-diff-row"><b>${esc(FIELD_LABELS[key])}</b>：${esc(brief(b || '（空）', 70))} → <b>${esc(brief(a || '（空）', 70))}</b></div>`);
    });
    const label = baseline ? `对比 ${esc(baseline.version || '上一版')} → ${esc(task.version || '')}` : `当前表单 → ${esc(task.version || '')}`;
    return `<div class="s9-diff"><div style="margin-bottom:4px;"><b>${label}</b> · ${esc(task.name || '')}</div>${rows.length ? rows.join('') : '<span class="s9-muted">所选字段没有差异。</span>'}</div>`;
  }
  async function handleTaskAction(action, id) {
    const task = ((S9.tasks && S9.tasks.tasks) || []).find((t) => t.id === id);
    if (!task) return;
    if (action === 'diff') {
      const host = document.getElementById('s9TaskDiff');
      if (host) host.innerHTML = taskDiffHtml(task);
    } else if (action === 'restore') {
      if (OFO.applyFormSnapshot(task.snapshot || {})) {
        pushToast(`已恢复任务版本 ${task.version || ''}（${task.name || ''}）到当前表单；运行结果未改变。`, 'success');
        renderSetupDerived();
      }
    } else if (action === 'delete') {
      if (!window.confirm(`删除任务版本 ${task.version || ''}（${task.name || ''}）？此操作只删除任务底稿快照，不影响运行、记忆或线索。`)) return;
      try { await apiJson(`/api/tasks/${id}`, { method: 'DELETE' }); pushToast('任务版本已删除', 'success'); await loadTasks(); } catch (error) { pushToast(`删除失败：${error.message}`, 'error'); }
    }
  }
  function renderSetupDerived() { try { OFO.renderSetupReadiness(); } catch (e) { /* ignore */ } }

  // ---------------------------------------------------------------------------
  // Studio: localization + marketing + v3 draft
  // ---------------------------------------------------------------------------
  const STUDIO_CONFIG_MAP = [
    ['s9CfgCountry', 'targetCountry'],
    ['s9CfgLanguage', 's9TargetLanguage'],
    ['s9CfgAudience', 's9TargetCustomer'],
    ['s9CfgChannel', 'targetChannel'],
    ['s9CfgTone', 's9BrandTone'],
    ['s9CfgPrice', 's9PricePosition'],
    ['s9CfgStyle', 's9BrandStyle'],
  ];
  function syncStudioConfigFromForm() {
    const cfg = document.getElementById('s9StudioConfig');
    if (!cfg) return;
    if (cfg.contains(document.activeElement)) return;
    STUDIO_CONFIG_MAP.forEach(([cfgId, srcId]) => {
      const c = document.getElementById(cfgId);
      const s = document.getElementById(srcId);
      if (c && s && c.value !== s.value) c.value = s.value || '';
    });
  }
  function syncFormFromStudioConfig() {
    STUDIO_CONFIG_MAP.forEach(([cfgId, srcId]) => {
      const c = document.getElementById(cfgId);
      const s = document.getElementById(srcId);
      if (c && s && s.value !== c.value) {
        s.value = c.value;
        s.dispatchEvent(new Event('input', { bubbles: true }));
        s.dispatchEvent(new Event('change', { bubbles: true }));
      }
    });
  }
  function renderStudioInsights(force = false) {
    const c = state.completion || null;
    const host = document.getElementById('s9LocalizationBody');
    if (!host) return;
    const runKey = c ? c.run_id : 'none';
    if (!force && S9.keys.studio === runKey) { return; }
    S9.keys.studio = runKey;
    const analysis = (c && c.localization_analysis) || [];
    if (!analysis.length) {
      host.innerHTML = '<div class="s9-empty">运行完成后生成逐项跨文化对照：原始中文、目标语言、直译参考、本地化版本、修改原因、文化适配、语言风险与数据来源。直译参考为演示对照，不调用外部机器翻译。</div>';
    } else {
      host.innerHTML = `<div class="s9-table-wrap"><table class="s9-table s9-loc-table"><thead><tr><th>字段</th><th>原始中文</th><th>直译参考</th><th>本地化版本（目标语言）</th><th>修改原因</th><th>文化适配 / 语言风险 / 来源</th></tr></thead><tbody>
        ${analysis.map((r) => `<tr>
          <td><b>${esc(r.field_label || r.field || '')}</b><br><span class="s9-muted">${esc(r.field || '')}</span></td>
          <td>${esc(r.original || '')}</td>
          <td><span class="s9-loc-literal">${esc(r.literal || '—')}</span><br><span class="s9-muted">${esc(r.literal_source || '')}</span></td>
          <td>${esc(r.localized || '')}</td>
          <td>${esc(r.reason || '')}</td>
          <td>${esc(r.culture || '')}<br><span class="s9-tag is-amber">语言风险</span> ${esc(r.risk || '')}<br><span class="s9-muted">${esc(r.source || '')}</span></td>
        </tr>`).join('')}
      </tbody></table></div>`;
    }
    const heroRow = analysis.find((r) => r.field === 'hero_title');
    const ctaRow = analysis.find((r) => r.field === 'cta');
    const heroEl = document.getElementById('s9HeroEdit'), ctaEl = document.getElementById('s9CtaEdit'), applyBtn = document.getElementById('s9ApplyV3Btn');
    if (heroEl) heroEl.value = heroRow ? heroRow.localized || '' : '';
    if (ctaEl) ctaEl.value = ctaRow ? ctaRow.localized || '' : '';
    const hasV2 = Boolean(state.artifacts.landing_page && state.artifacts.landing_page.versions && state.artifacts.landing_page.versions.v2);
    if (applyBtn) applyBtn.disabled = !hasV2;
    const note = document.getElementById('s9V3Note');
    if (note && hasV2 && (S9.keys.v3run !== runKey)) { S9.keys.v3run = runKey; }
    renderMarketing(force);
  }

  function renderMarketing(force = false) {
    const host = document.getElementById('s9MarketingBody');
    if (!host) return;
    const c = state.completion || null;
    const m = c && c.marketing_center;
    const key = JSON.stringify([c && c.run_id, S9.mktTab, m ? Object.keys(m).length : 0]);
    if (!force && S9.keys.mkt === key) return;
    S9.keys.mkt = key;
    if (!m) { host.innerHTML = '<div class="s9-empty">运行完成后生成 SEO 关键词、Google 广告草稿、社媒文案、短视频脚本、邮件营销与 14 天内容发布日历。全部为本地草稿，需人工审批与平台审核后才可对外使用。</div>'; return; }
    const tabs = [['seo', 'SEO 关键词'], ['ads', 'Google 广告'], ['social', '社媒帖子'], ['video', '短视频脚本'], ['email', '邮件营销'], ['calendar', '发布日历']];
    let body = '';
    if (S9.mktTab === 'seo') {
      const s = m.seo || {};
      body = ['core', 'long_tail', 'modifiers', 'negative'].map((k) => `<div class="s9-keyword-group"><h4>${k === 'core' ? '核心词' : k === 'long_tail' ? '长尾词' : k === 'modifiers' ? '修饰词' : '否定词 / 风险词'}</h4><div class="s9-chips">${(s[k] || []).map((x) => `<span class="s9-chip">${esc(x)}</span>`).join('') || '<span class="s9-muted">—</span>'}</div></div>`).join('') + `<p class="s9-sub">${esc(s.note || '')}</p>`;
    } else if (S9.mktTab === 'ads') {
      body = (m.google_ads || []).map((a) => `<div class="s9-ad"><strong>${esc(a.headline || '')}</strong><p>${esc(a.description || '')}</p><span class="s9-tag is-amber">${esc(a.cta || '')}</span> <span class="s9-tag">${esc(a.channel || '')}</span> <span class="s9-tag is-blue">${esc(a.status || 'draft')}</span></div>`).join('') + '<p class="s9-sub">广告文案为本地草稿，不构成绩效承诺；投放前须核对平台政策与落地页一致性。</p>';
    } else if (S9.mktTab === 'social') {
      body = (m.social_posts || []).map((p) => `<div class="s9-ad"><strong>${esc(p.platform || '')} <span style="font-weight:400;color:rgba(244,236,221,.45);font-size:10px;">${esc(p.length || '')}</span></strong><p>${esc(p.body || '')}</p><span class="s9-chip">${esc(p.hashtags || '')}</span></div>`).join('') || '<div class="s9-empty">本轮暂无社媒帖子。</div>';
    } else if (S9.mktTab === 'video') {
      body = (m.short_videos || []).map((v) => `<div class="s9-ad"><strong>${esc(v.channel || '')} <span style="font-weight:400;color:rgba(244,236,221,.45);font-size:10px;">${esc(v.length || '')}</span></strong><p>${esc(v.goal || '')}</p>${(v.rows || []).map((row) => `<p style="font-size:10.4px;"><span class="s9-code">${esc(row[0] || '')}</span> ${esc(row[1] || '')}<br><span class="s9-muted">VO：${esc(row[2] || '')}</span></p>`).join('')}</div>`).join('') || '<div class="s9-empty">本轮暂无短视频脚本。</div>';
    } else if (S9.mktTab === 'email') {
      const e = m.email_marketing || {};
      body = `<div class="s9-ad"><strong>主题：${esc(e.subject || '—')}</strong><p style="white-space:pre-wrap;">${esc(e.body || '')}</p></div><div class="s9-ad"><strong>跟进话术</strong><p style="white-space:pre-wrap;">${esc(e.followup || '—')}</p></div><p class="s9-sub">${esc(e.note || '')}</p>`;
    } else {
      body = `<div class="s9-calendar">${(m.content_calendar || []).map((d) => `<div class="s9-cal-day"><b>${esc(d.day || '')}</b><span>${esc(d.channel || '')} · ${esc(d.theme || '')}</span><small>${esc(d.asset || '')}</small></div>`).join('')}</div><p class="s9-sub">发布日历是计划草案，不含自动发布或外部调度；所有内容须经人工审批与平台审核。</p>`;
    }
    host.innerHTML = `<div class="s9-head" style="margin-bottom:7px;"><div><div class="s9-kicker">GLOBAL MARKETING CENTER</div><h3 class="s9-title" style="font-size:18px;">全球营销中心</h3></div><span class="s9-tag is-amber">本地草稿 · 待审批 / 平台审核</span></div><div class="s9-mkt-tabs" role="tablist">${tabs.map(([k, label]) => `<button class="s9-mkt-tab ${S9.mktTab === k ? 'is-active' : ''}" type="button" data-s9-mkt="${k}">${esc(label)}</button>`).join('')}</div><div class="s9-mkt-panel">${body}</div>`;
  }

  function applyV3Draft() {
    const entry = state.artifacts.landing_page;
    const v2 = entry && entry.versions && entry.versions.v2;
    const analysis = (state.completion && state.completion.localization_analysis) || [];
    if (!v2) { pushToast('请先运行生成独立站 v2，再创建 v3 人工修订草稿。', 'warning'); return; }
    const heroRow = analysis.find((r) => r.field === 'hero_title') || {};
    const ctaRow = analysis.find((r) => r.field === 'cta') || {};
    const heroNew = (document.getElementById('s9HeroEdit') || {}).value;
    const ctaNew = (document.getElementById('s9CtaEdit') || {}).value;
    if (heroNew == null || ctaNew == null) return;
    let html = String(v2.content || '');
    html = replaceLandingText(html, heroRow.localized, heroNew.trim());
    html = replaceLandingText(html, ctaRow.localized, ctaNew.trim());
    if (html === v2.content) { pushToast('主标题与 CTA 没有变化；未生成新的 v3。', 'info'); return; }
    const v3 = { ...v2, version: 'v3', content: html, updated_at: new Date().toISOString(), title: `${v2.title || '独立站落地页'} · 人工修订` };
    entry.versions.v3 = v3;
    if (!entry.order.includes('v3')) entry.order.push('v3');
    entry.order.sort((a, b) => (Number(String(a).replace(/\D/g, '')) || 0) - (Number(String(b).replace(/\D/g, '')) || 0));
    entry.latest = 'v3';
    state.selectedLandingVersion = 'v3';
    state.activeTab = 'landing_page';
    state.landingRenderedKey = null;
    try { OFO.renderTabs(); OFO.renderActiveArtifact(); OFO.updateStudioHint(); } catch (e) { /* ignore */ }
    pushToast('已生成 v3 人工修订草稿（仅本地预览；未重新合规扫描，也未发布）。', 'success');
    const note = document.getElementById('s9V3Note'); if (note) note.textContent = 'v3 已生成：仅本地预览；未经合规复检与人工审批前不得对外发布。';
  }

  function replaceLandingText(html, oldText, newText) {
    if (!oldText || !newText || oldText === newText) return html;
    const variants = [
      String(oldText),
      esc(oldText),
      String(oldText).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#x27;'),
    ];
    for (const v of Array.from(new Set(variants))) {
      if (html.includes(v)) return html.split(v).join(esc(newText));
    }
    return html;
  }

  // ---------------------------------------------------------------------------
  // Deals: inquiry board / sensitivity / gate
  // ---------------------------------------------------------------------------
  function valueText(value) {
    if (value == null || value === '') return '—';
    if (Array.isArray(value)) return value.length ? value.map(valueText).join(' / ') : '—';
    if (typeof value === 'object') {
      if (value.amount != null) return `${value.currency || ''} ${value.amount}`.trim();
      if (value.name) return String(value.name);
      return brief(JSON.stringify(value), 80);
    }
    return String(value);
  }
  function followUpText(c) {
    const plan = c && c.quote_summary && c.quote_summary.follow_up_plan;
    if (Array.isArray(plan) && plan.length) {
      const first = plan[0];
      if (typeof first === 'string') return first;
      return `${first.when || first.timing || first.time || 'T+1'} · ${first.action || first.task || first.title || brief(JSON.stringify(first), 60)}`;
    }
    return 'T+1 内首次回复 · 见 14 天跟进表';
  }
  function renderDealsInsights(force = false) {
    if (!document.getElementById('s9DealInsights')) return;
    const c = state.completion || null;
    const leads = (state.leads && state.leads.leads) || [];
    const key = JSON.stringify([c && c.run_id, leads.length, state.leads && state.leads.updated_at, c && c.release_gate && c.release_gate.status, S9.currentRun && S9.currentRun.release_status]);
    if (!force && S9.keys.deals === key) return;
    S9.keys.deals = key;
    const summary = c && c.quote_summary || {};
    const req = summary.buyer_requirements || {};
    const requests = summary.buyer_requests || {};
    const contact = req.contact || {};
    const inquiryHost = document.getElementById('s9InquiryBody');
    if (inquiryHost) {
      if (!c && !leads.length) inquiryHost.innerHTML = '<div class="s9-empty">尚无询盘。运行一次协同，或在独立站 07 节提交表单；真实线索会写入本地，并出现在这里。</div>';
      else {
        const rows = [];
        if (leads.length) {
          leads.forEach((l) => {
            rows.push({
              customer: l.name || '—', company: l.email || '—', country: l.target_country || '—', product: l.product_name || '—', quantity: l.quantity || '—',
              target: valueText(req.target_price), payment: valueText(req.payment_terms_mentioned || req.asks_payment_terms), delivery: valueText(req.incoterm && (req.incoterm.quoted || req.incoterm.requested)) + ' · ' + valueText(req.port && req.port.quoted),
              certs: valueText(req.certifications || req.asks_docs), status: '线索已保存 · 待跟进', next: followUpText(c),
              message: brief(l.message || '', 80),
            });
          });
        } else if (c) {
          rows.push({
            customer: contact.name || contact.contact || '模拟买家（自动生成询盘）', company: contact.company || contact.email || '演示买家', country: c.target_country || '—', product: c.product_name || '—', quantity: valueText(requests.requested_quantities || req.requested_quantities), target: valueText(req.target_price), payment: valueText(req.payment_terms_mentioned || req.asks_payment_terms), delivery: valueText(req.incoterm && (req.incoterm.quoted || req.incoterm.requested)) + ' · ' + valueText(req.port && req.port.quoted), certs: valueText(req.certifications || req.asks_docs), status: summary.risk_level ? `模拟询盘 · 风险 ${summary.risk_level}` : '模拟询盘 · 待回复', next: followUpText(c), message: '未提交独立站线索；当前为自动生成 / 输入的 B2B 演示询盘。',
          });
        }
        inquiryHost.innerHTML = `<div class="s9-table-wrap"><table class="s9-table" style="min-width:920px;"><thead><tr><th>客户</th><th>国家</th><th>产品 / 数量</th><th>目标价格</th><th>付款方式</th><th>交货要求</th><th>认证需求</th><th>当前状态</th><th>下一步跟进</th></tr></thead><tbody>
          ${rows.map((r) => `<tr><td><b>${esc(r.customer)}</b><br><span class="s9-muted">${esc(r.company)}</span>${r.message ? `<br><span class="s9-muted">${esc(r.message)}</span>` : ''}</td><td>${esc(r.country)}</td><td>${esc(r.product)}<br><span class="s9-muted">${esc(r.quantity)}</span></td><td>${esc(r.target)}</td><td>${esc(r.payment)}</td><td>${esc(r.delivery)}</td><td>${esc(r.certs)}</td><td><span class="s9-tag ${String(r.status).includes('风险') ? 'is-amber' : 'is-green'}">${esc(r.status)}</span></td><td>${esc(r.next)}</td></tr>`).join('')}
        </tbody></table></div>`;
      }
    }
    const sensHost = document.getElementById('s9SensitivityBody');
    if (sensHost) {
      if (!c || !summary.sensitivity) sensHost.innerHTML = '<div class="s9-empty">尚无报价情景。运行一次协同后，这里展示 FX ±3%、运费 ±10%、组合压力，以及原料成本、数量与账期情景；所有结果都标记为情景分析。</div>';
      else {
        const base = Number(summary.sensitivity.base_net_margin_rate);
        const scenarios = summary.sensitivity.scenarios || [];
        let rows = scenarios.map((s) => {
          const delta = Number(s.delta_margin_pp);
          return `<div class="s9-sens-row"><div class="s9-sens-label">${esc(s.driver || '')} ${esc(s.shock || '')}</div><div class="s9-sens-desc">${esc(s.description || '')}</div><div class="s9-sens-value ${delta < 0 ? 'is-negative' : delta > 0 ? 'is-positive' : ''}">${delta > 0 ? '+' : ''}${num(delta, 2)} pp<br><span class="s9-muted" style="font-weight:400;">${pct(s.net_margin_rate, 2)}</span></div></div>`;
        }).join('');
        const extra = c.extra_sensitivity;
        if (extra) {
          const raw = extra.raw_material || {}, pay = extra.payment_cycle || {};
          rows += `<div class="s9-sens-row"><div class="s9-sens-label">${esc(raw.label || '原料成本')}</div><div class="s9-sens-desc">${esc(raw.description || '')} ${esc(raw.assumption || '')}</div><div class="s9-sens-value ${Number(raw.delta_margin_pp) < 0 ? 'is-negative' : ''}">${Number(raw.delta_margin_pp) > 0 ? '+' : ''}${num(raw.delta_margin_pp, 2)} pp<br><span class="s9-muted" style="font-weight:400;">${pct(raw.net_margin_rate, 2)}</span></div></div>`;
          rows += `<div class="s9-sens-row"><div class="s9-sens-label">${esc(pay.label || '账期')}</div><div class="s9-sens-desc">${esc(pay.description || '')} ${esc(pay.assumption || '')}</div><div class="s9-sens-value ${Number(pay.delta_margin_pp) < 0 ? 'is-negative' : ''}">${Number(pay.delta_margin_pp) > 0 ? '+' : ''}${num(pay.delta_margin_pp, 2)} pp<br><span class="s9-muted" style="font-weight:400;">${pct(pay.net_margin_rate, 2)}</span></div></div>`;
        }
        const qty = (extra && extra.quantity) || [];
        sensHost.innerHTML = `<div class="s9-row" style="margin-bottom:6px;"><span class="s9-tag is-amber">情景分析 · 非预测</span><span class="s9-tag">基准净利率 ${pct(base, 2)}</span>${extra && extra.below_floor ? '<span class="s9-tag is-red">存在低于底线档位</span>' : ''}</div>${rows}<div class="s9-item" style="margin-top:9px;"><h4>订单数量：100 / 500 / 1,000 件（实际阶梯，不是假设）</h4><div class="s9-chips">${qty.map((t) => `<span class="s9-chip">${esc(t.quantity)} 件：净利率 ${pct(t.net_margin_rate, 2)} ${t.below_floor ? '（低于底线）' : ''}</span>`).join('') || '<span class="s9-muted">—</span>'}</div></div><p class="s9-sub" style="margin-top:8px;">${esc(summary.sensitivity.basis || '')} ${esc(extra && extra.disclaimer || '')}</p>`;
      }
    }
    const gateHost = document.getElementById('s9DealGate');
    if (gateHost) {
      const pending = currentRunApprovals().filter((a) => a.status === 'pending' && a.blocking);
      const rejected = currentRunApprovals().filter((a) => a.status === 'rejected' && a.blocking);
      const runReleased = S9.currentRun && S9.currentRun.release_status === 'released_local';
      let cls = '', msg = '尚无运行记录；审批在协同完成后自动生成。';
      if (c && runReleased) { cls = 'is-ready'; msg = '已通过人工审批并完成本地放行检查；本系统未连接外部发布 / 邮件平台，不会自动上线或发送。'; }
      else if (c && rejected.length) { cls = 'is-rejected'; msg = `存在 ${rejected.length} 项驳回的阻断审批，不能放行。`; }
      else if (c && pending.length) { msg = `待人工审批 ${pending.length} 项；其中包含以下阻断性事项：${pending.map((a) => a.title).join('；')}`; }
      else if (c) { msg = '阻断性审批已全部通过，可前往审批中心执行本地放行检查。'; }
      gateHost.innerHTML = `<div class="s9-gate ${cls}">${esc(msg)}</div><div class="s9-deal-actions"><button class="s9-btn is-amber" type="button" data-s9-target="approvals">前往人工审批中心 →</button><span class="s9-sub" style="margin:0;">低利润、高风险合规、未核实税费、高风险付款与未授权素材都在阻断范围内；审批记录本地留存。</span></div>`;
    }
  }

  // ---------------------------------------------------------------------------
  // Memory intelligence
  // ---------------------------------------------------------------------------
  function currentMemoryItems() {
    const snap = state.memory;
    if (!snap) return [];
    const refs = (state.completion && state.completion.memory_refs) || [];
    const refMap = {};
    refs.forEach((r) => { refMap[`${r.section}:${r.id}`] = r; });
    const out = [];
    (['pitfalls', 'winning_strategies']).forEach((section) => {
      (snap[section] || []).forEach((it) => {
        if (!it || !it.id) return;
        const ref = refMap[`${section}:${it.id}`];
        const validUntil = it.valid_until || null;
        const expired = Boolean(validUntil && new Date(validUntil).getTime() < Date.now());
        const sourceRun = String(it.source_run || '');
        const trust = it.trust_status === 'human_edited' ? 'human_edited' : sourceRun.startsWith('seed') ? 'verified' : 'pending';
        out.push({ ...it, section, section_label: section === 'pitfalls' ? '踩坑档案' : '已验证策略', valid_until: validUntil, expired, trust, used: ref ? Boolean(ref.used) : false, why_referenced: ref ? ref.why_referenced : '本轮尚未运行，未判断引用关系。' });
      });
    });
    return out;
  }
  function memoryMatches(it) {
    const q = S9.memoryQuery.trim().toLowerCase();
    if (S9.memoryCategory !== 'all' && (it.category || '') !== S9.memoryCategory) return false;
    if (S9.memoryFilter === 'used' && !it.used) return false;
    if (S9.memoryFilter === 'verified' && it.trust !== 'verified') return false;
    if (S9.memoryFilter === 'pending' && it.trust !== 'pending') return false;
    if (S9.memoryFilter === 'archived' && !it.archived) return false;
    if (S9.memoryFilter === 'expired' && !it.expired) return false;
    if (q) {
      const hay = [it.lesson, it.reuse_advice, it.category, it.market, (it.tags || []).join(' '), it.source_run].join(' ').toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  }
  function renderMemoryList(force = false) {
    const host = document.getElementById('s9MemoryList');
    if (!host || S9.editingKey) return;
    const items = currentMemoryItems();
    const cat = document.getElementById('s9MemoryCategory');
    if (cat) {
      const current = cat.value || S9.memoryCategory;
      const cats = [...new Set(items.map((i) => i.category || '通用'))].sort();
      cat.innerHTML = '<option value="all">全部分类</option>' + cats.map((c) => `<option value="${esc(c)}">${esc(c)}</option>`).join('');
      cat.value = cats.includes(current) ? current : 'all';
      S9.memoryCategory = cat.value;
    }
    const usedCount = items.filter((i) => i.used).length;
    const count = document.getElementById('s9MemoryCount'); if (count) count.textContent = `${items.length} 条 · 本轮引用 ${usedCount} 条`;
    const filtered = items.filter(memoryMatches);
    if (!items.length) { host.innerHTML = '<div class="s9-empty" style="grid-column:1/-1;">记忆库为空；请先完成一次协同，或刷新记忆。</div>'; return; }
    if (!filtered.length) { host.innerHTML = '<div class="s9-empty" style="grid-column:1/-1;">没有符合当前搜索 / 筛选条件的记忆。</div>'; return; }
    host.innerHTML = filtered.map((it) => {
      const key = `${it.section}:${it.id}`;
      return `<div class="s9-mem-card ${it.used ? 'is-used' : ''} ${it.archived ? 'is-archived' : ''}" data-s9-memkey="${esc(key)}">
        <div class="s9-item-top"><span class="s9-tag ${it.used ? 'is-green' : ''}">${it.used ? '本轮引用' : it.section_label}</span><span class="s9-tag">${esc(it.category || '通用')}</span><span class="s9-tag ${it.trust === 'verified' ? 'is-green' : it.trust === 'human_edited' ? 'is-blue' : 'is-amber'}">${it.trust === 'verified' ? '已验证 · 人工种子' : it.trust === 'human_edited' ? '人工编辑' : '待复核 · 本轮写入'}</span>${it.archived ? '<span class="s9-tag is-blue">已归档</span>' : ''}${it.expired ? '<span class="s9-tag is-red">已过期</span>' : ''}</div>
        <h4>${esc(it.lesson || '')}</h4>
        <div class="s9-chips">${(it.tags || []).map((t) => `<span class="s9-chip">#${esc(t)}</span>`).join('')}</div>
        <p><b>REUSE / 后续复用建议：</b>${esc(it.reuse_advice || '—')}</p>
        <div class="s9-mem-why"><b>本轮为什么引用？</b> ${esc(it.why_referenced || '')}</div>
        <div class="s9-item-meta">来源：${esc(it.source_run || '—')} · 记录于 ${esc(when(it.recorded_at))} · 有效期：${esc(it.valid_until || '长期有效（未设置到期）')}${it.evidence ? ` · 证据：${esc(it.evidence)}` : ''}</div>
        <div class="s9-item-actions">
          <button class="s9-btn is-small" type="button" data-s9-mem-edit="${esc(key)}">编辑</button>
          <button class="s9-btn is-small" type="button" data-s9-mem-archive="${esc(key)}" data-s9-archived="${it.archived ? '0' : '1'}">${it.archived ? '恢复' : '归档'}</button>
          <button class="s9-btn is-small is-danger" type="button" data-s9-mem-delete="${esc(key)}">申请删除</button>
        </div>
        <div class="s9-mem-edit" data-s9-memedit="${esc(key)}">
          <label class="s9-field"><span>教训 / 内容</span><textarea data-s9-field="lesson">${esc(it.lesson || '')}</textarea></label>
          <label class="s9-field"><span>复用建议</span><textarea data-s9-field="reuse_advice">${esc(it.reuse_advice || '')}</textarea></label>
          <div class="s9-row"><button class="s9-btn is-small is-primary" type="button" data-s9-mem-save="${esc(key)}">保存</button><button class="s9-btn is-small" type="button" data-s9-mem-cancel>取消</button></div>
        </div>
      </div>`;
    }).join('');
  }
  function memoryKeyOf(key) {
    return currentMemoryItems().find((it) => `${it.section}:${it.id}` === key) || null;
  }
  async function saveMemoryEdit(key, body) {
    const [section, ...rest] = key.split(':');
    const id = rest.join(':');
    try {
      await apiJson(`/api/memory/items/${encodeURIComponent(section)}/${encodeURIComponent(id)}`, { method: 'PATCH', body: JSON.stringify(body) });
      S9.editingKey = null;
      await loadMemoryIntel();
      pushToast('记忆已更新并标记为人工编辑；来源与编辑时间已保留。', 'success');
    } catch (error) { pushToast(`保存失败：${error.message}`, 'error'); }
  }
  async function archiveMemory(key, archived) {
    const [section, ...rest] = key.split(':');
    const id = rest.join(':');
    try {
      await apiJson(`/api/memory/items/${encodeURIComponent(section)}/${encodeURIComponent(id)}`, { method: 'PATCH', body: JSON.stringify({ archived }) });
      await loadMemoryIntel();
      pushToast(archived ? '记忆已归档（可恢复）；不会参与下一轮的默认引用。' : '记忆已恢复。', 'success');
    } catch (error) { pushToast(`操作失败：${error.message}`, 'error'); }
  }
  async function requestDeleteMemory(key) {
    const [section, ...rest] = key.split(':');
    const id = rest.join(':');
    if (!window.confirm('删除重要记忆需要人工审批。现在提交删除申请吗？审批通过前不会删除。')) return;
    try {
      const data = await apiJson('/api/memory/delete-request', { method: 'POST', body: JSON.stringify({ section, item_id: id, reason: '用户从记忆智能中心申请删除' }) });
      pushToast('删除申请已提交人工审批；请到「人工审批中心」处理。', 'success');
      await refreshGovernanceState();
    } catch (error) { pushToast(`提交失败：${error.message}`, 'error'); }
  }

  // ---------------------------------------------------------------------------
  // Event handlers
  // ---------------------------------------------------------------------------
  document.addEventListener('click', (event) => {
    const target = event.target.closest('button, .agent-card');
    if (!target) return;
    if (target.matches('.agent-card')) { selectAgent(target.dataset.agent); return; }
    if (target.matches('[data-s9-agent-close]')) { S9.selectedAgent = null; $$('#teamStrip .agent-card').forEach((c) => c.classList.remove('is-selected')); renderAgentDetail(true); return; }
    if (target.matches('[data-s9-tab]')) { S9.activeGovTab = target.dataset.s9Tab; renderGovernance(true); return; }
    if (target.matches('[data-s9-evfilter]')) { S9.evFilter = target.dataset.s9Evfilter; renderGovernance(true); return; }
    if (target.matches('[data-s9-target]')) { handleRiskTarget(target.dataset.s9Target); return; }
    if (target.matches('[data-s9-approve]')) { decideApproval(target.dataset.s9Approve, 'approved'); return; }
    if (target.matches('[data-s9-reject]')) { decideApproval(target.dataset.s9Reject, 'rejected'); return; }
    if (target.matches('[data-s9-release]')) { releaseCurrentRun(); return; }
    if (target.matches('[data-s9-mkt]')) { S9.mktTab = target.dataset.s9Mkt; renderMarketing(true); return; }
    if (target.matches('[data-s9-task-diff]')) { handleTaskAction('diff', target.dataset.s9TaskDiff); return; }
    if (target.matches('[data-s9-task-restore]')) { handleTaskAction('restore', target.dataset.s9TaskRestore); return; }
    if (target.matches('[data-s9-task-delete]')) { handleTaskAction('delete', target.dataset.s9TaskDelete); return; }
    if (target.matches('[data-s9-memfilter]')) { S9.memoryFilter = target.dataset.s9Memfilter; $$('#s9MemoryFilters [data-s9-memfilter]').forEach((b) => b.classList.toggle('is-active', b === target)); renderMemoryList(true); return; }
    if (target.matches('[data-s9-mem-edit]')) { const key = target.dataset.s9MemEdit; S9.editingKey = key; renderMemoryList(true); const box = document.querySelector(`[data-s9-memedit="${CSS.escape(key)}"]`); if (box) { box.classList.add('is-open'); const ta = box.querySelector('textarea'); if (ta) ta.focus(); } return; }
    if (target.matches('[data-s9-mem-cancel]')) { S9.editingKey = null; renderMemoryList(true); return; }
    if (target.matches('[data-s9-mem-save]')) {
      const key = target.dataset.s9MemSave; const box = document.querySelector(`[data-s9-memedit="${CSS.escape(key)}"]`);
      if (!box) return;
      const lesson = (box.querySelector('[data-s9-field="lesson"]') || {}).value || '';
      const advice = (box.querySelector('[data-s9-field="reuse_advice"]') || {}).value || '';
      saveMemoryEdit(key, { lesson, reuse_advice: advice });
      return;
    }
    if (target.matches('[data-s9-mem-archive]')) { archiveMemory(target.dataset.s9MemArchive, target.dataset.s9Archived === '1'); return; }
    if (target.matches('[data-s9-mem-delete]')) { requestDeleteMemory(target.dataset.s9MemDelete); return; }
    if (target.id === 's9StartBtn') { OFO.handleStart(); return; }
    if (target.id === 's9PauseBtn') { if (OFO.pauseCurrentRun()) pushToast('已暂停事件接收；后台运行继续，事件将在恢复后按序处理。', 'info'); renderAllLive(); return; }
    if (target.id === 's9ContinueBtn') { if (OFO.continueCurrentRun()) pushToast('已继续接收事件。', 'success'); renderAllLive(); return; }
    if (target.id === 's9StopBtn') { OFO.handleStop(); return; }
    if (target.id === 's9RetryBtn') { OFO.handleStart(); return; }
    if (target.id === 's9SaveTaskBtn') { saveTaskVersion(); return; }
    if (target.id === 's9RefreshTasksBtn') { loadTasks(); return; }
    if (target.id === 's9ApplyV3Btn') { applyV3Draft(); return; }
  });
  document.addEventListener('keydown', (event) => {
    if (event.target.matches && event.target.matches('.agent-card') && (event.key === 'Enter' || event.key === ' ')) {
      event.preventDefault(); selectAgent(event.target.dataset.agent);
    }
  });
  document.addEventListener('change', (event) => {
    if (event.target.id === 's9DocInput') { const f = event.target.files && event.target.files[0]; if (f) handleDocUpload(f); return; }
    if (event.target.id === 's9MemoryCategory') { S9.memoryCategory = event.target.value; renderMemoryList(true); return; }
    if (event.target.closest && event.target.closest('#s9StudioConfig')) { syncFormFromStudioConfig(); return; }
  });
  document.addEventListener('input', (event) => {
    if (event.target.id === 's9MemorySearch') { S9.memoryQuery = event.target.value || ''; renderMemoryList(true); }
    if (event.target.closest && event.target.closest('#s9StudioConfig')) { syncFormFromStudioConfig(); }
  });

  function scrollToEl(id) { const el = document.getElementById(id); if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' }); }

  // ---------------------------------------------------------------------------
  // Polling / lifecycle
  // ---------------------------------------------------------------------------
  function renderAllLive() {
    renderCommand();
    renderMetrics();
    if (S9.selectedAgent) renderAgentDetail();
    if (state.completion && state.completion.run_id && S9.lastRunId !== state.completion.run_id) refreshAfterRun();
    renderDocs();
    if (!S9.editingKey) renderMemoryList();
    renderGovernance();
    renderDealsInsights();
    renderStudioInsights();
    syncStudioConfigFromForm();
  }
  function poll() {
    S9.polls += 1;
    renderAllLive();
  }

  async function boot() {
    injectWorkbench();
    injectSetup();
    injectStudio();
    injectDeals();
    injectMemory();
    makeAgentCardsInteractive();
    renderCommand();
    renderMetrics();
    renderGovernance();
    renderDocs();
    await Promise.all([loadEvidence(), loadApprovalsAndRun(), loadRuns(), loadTasks(), loadMemoryIntel(), loadDocs()]);
    renderGovernance(true);
    renderDealsInsights(true);
    renderStudioInsights(true);
    renderDocs();
    renderCommand();
    renderMetrics();
    window.addEventListener('ofo:sse', () => { renderAllLive(); });
    if (window.ResizeObserver) {
      // ensure no horizontal page growth when panels resize
      const ro = new ResizeObserver(() => { if (!state.running) renderMetrics(); });
      const wb = document.getElementById('page-workbench'); if (wb) ro.observe(wb);
    }
    window.setInterval(poll, 650);
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
