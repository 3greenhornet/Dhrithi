/**
 * Dhriti Tactile Dual-Mode Focus Dashboard & App Shell Controller (v0.7.0+)
 * Handles:
 * 1. Dual-mode transitions (Art, Quote & Suspended Poem vs Executive App Shell)
 * 2. Solitaire wave sweep on tactile Lego blocks
 * 3. Navigation across views (The Desk, Focus, Tasks, Completed, Topics, Parking, Mirror, Backlog, Guard, Stats, Ledger, Settings)
 * 4. Procedural Pomodoro Engine with procedural alarms and ambient noise generator
 * 5. Life Mirror floating thought bubbles (D-092) with uniform random selection & silent expiry
 * 6. Dynamic Backlog & Pick-Your-Poison task balancer (D-093)
 * 7. Live Topic-Time stacked bar distributions (D-091 / L-11)
 * 8. Decompression Zone manager & Daily Lockdown controller (L-6 Asymmetric consent)
 * 9. Dark Purple & Light Cyan theme toggles with live underlay dials
 */

(function () {
  'use strict';

  // --- Curated Artwork Sets ---
  const DEFAULT_ARTWORKS = [
    {
      id: 'art-1',
      title: 'Water Lilies — Claude Monet',
      url: 'https://images.unsplash.com/photo-1579783900882-c0d3dad7b119?auto=format&fit=crop&w=2000&q=85'
    },
    {
      id: 'art-2',
      title: 'Starry Night — Vincent van Gogh',
      url: 'https://images.unsplash.com/photo-1541701494587-cb58502866ab?auto=format&fit=crop&w=2000&q=85'
    },
    {
      id: 'art-3',
      title: 'The Great Wave — Hokusai',
      url: 'https://images.unsplash.com/photo-1578301978693-85fa9c0320b9?auto=format&fit=crop&w=2000&q=85'
    },
    {
      id: 'art-4',
      title: 'Wanderer Above the Sea of Fog — Friedrich',
      url: 'https://images.unsplash.com/photo-1518709268805-4e9042af9f23?auto=format&fit=crop&w=2000&q=85'
    },
    {
      id: 'art-5',
      title: 'Golden Horizon — Minimalist Oil',
      url: 'https://images.unsplash.com/photo-1507679799987-c73779587ccf?auto=format&fit=crop&w=2000&q=85'
    }
  ];

  // --- Curated Quotes ---
  const DEFAULT_QUOTES = [
    {
      text: "You have power over your mind - not outside events. Realize this, and you will find strength.",
      author: "Marcus Aurelius"
    },
    {
      text: "Simplicity is prerequisite for reliability. Guard your attention with unwavering resolve.",
      author: "Edsger W. Dijkstra"
    },
    {
      text: "It is not that we have a short time to live, but that we waste a lot of it.",
      author: "Seneca"
    },
    {
      text: "Deep work is the ability to focus without distraction on a cognitively demanding task.",
      author: "Cal Newport"
    },
    {
      text: "To work alone is to preserve the sovereign silence where creation takes root.",
      author: "Rainer Maria Rilke"
    },
    {
      text: "One who has conquered the mind has already reached tranquility in cold and heat, joy and sorrow.",
      author: "Bhagavad Gita 6.7"
    }
  ];

  // --- Declared Life Alternatives (D-092 / L-12) ---
  // Past synthetic defaults preserved as reference fallbacks; never active by default:
  /*
  const DEFAULT_LIFE_ALTS = [
    { id: 'life-1', label: 'Back exercises — min 10m', category: 'physical', duration: 10 },
    { id: 'life-2', label: 'Walk around neighborhood — 15m', category: 'nature', duration: 15 },
    { id: 'life-3', label: 'Acoustic guitar practice — 20m', category: 'offline_craft', duration: 20 },
    { id: 'life-4', label: 'Deep breathing & posture reset — 5m', category: 'rest', duration: 5 },
    { id: 'life-5', label: 'Read physical book chapter — 15m', category: 'reading', duration: 15 }
  ];

  const DEFAULT_BACKLOG = [
    { id: 'task-101', title: 'Write zero-sample synthesized chime tests', units: 1.0, tier: 'medium' },
    { id: 'task-102', title: 'Verify FTS5 virtual table synchronization', units: 2.0, tier: 'hard' },
    { id: 'task-103', title: 'Review topic tokenization stopwords dictionary', units: 0.5, tier: 'light' },
    { id: 'task-104', title: 'Refactor bridge decompression strike counter', units: 1.0, tier: 'medium' },
    { id: 'task-105', title: 'Implement Vidura hierarchical topic tree tests', units: 2.0, tier: 'hard' },
    { id: 'task-106', title: 'Format daily topic-time stacked bar renderer', units: 0.5, tier: 'light' },
    { id: 'task-107', title: 'Full compiler optimization pass on audit chain', units: 3.0, tier: 'challenging' }
  ];
  */

  let initialLifeAlts = [];
  try { initialLifeAlts = JSON.parse(localStorage.getItem('dhriti_life_alts') || '[]'); } catch (_) {}
  let initialBacklog = [];
  try { initialBacklog = JSON.parse(localStorage.getItem('dhriti_backlog') || '[]'); } catch (_) {}
  let initialQuotes = DEFAULT_QUOTES;
  try {
    const savedQuotes = JSON.parse(localStorage.getItem('dhriti_quotes') || 'null');
    if (Array.isArray(savedQuotes) && savedQuotes.length > 0) initialQuotes = savedQuotes;
  } catch (_) {}

  // --- App State ---
  const state = {
    mode: 'picture', // 'picture' | 'dashboard'
    currentView: 'desk',
    theme: 'dark', // 'dark' | 'light'
    underlay: {
      brightness: parseInt(localStorage.getItem('dhriti_bg_brightness') || '100', 10),
      blur: parseInt(localStorage.getItem('dhriti_bg_blur') || '0', 10),
      opacity: parseInt(localStorage.getItem('dhriti_bg_opacity') || '100', 10)
    },
    currentArtIndex: 0,
    artworks: DEFAULT_ARTWORKS,
    localArtworks: [],
    artSets: [],
    activeSetId: localStorage.getItem('dhriti_active_set_id') || 'set-curated-museum',
    activeArtId: localStorage.getItem('dhriti_active_art') || 'art-1',
    inspectedSetId: null,
    pendingUploadFiles: [],
    cycleUserUploads: localStorage.getItem('dhriti_cycle_user_uploads') === 'true',
    quotes: initialQuotes,
    currentQuoteIndex: 0,
    lifeAlts: initialLifeAlts,
    backlog: initialBacklog,
    activeTasks: [],
    isCommandPaletteOpen: false,
    completedTasks: [],
    parkingItems: [],
    topicTime: [],
    stageRatio: 0.0,
    contractStreak: 0,
    decompression: {
      active: false,
      remaining_min: 90,
      strikes: 0,
      max_strikes: 4
    },
    pomodoro: {
      mode: 'standard', // 'standard' | 'extended' | 'deep'
      presets: {
        standard: { focus: 25 * 60, break: 5 * 60 },
        extended: { focus: 50 * 60, break: 15 * 60 },
        deep: { focus: 100 * 60, break: 30 * 60 }
      },
      phase: 'focus',
      remaining: 25 * 60,
      isRunning: false,
      timerId: null,
      noisePlaying: false,
      alarmSound: 'singing_bowl'
    },
    bubbleTimerId: null
  };

  // --- HTML Entity Sanitizer (D-A5 / Anti-XSS) ---
  function escapeHtml(str) {
    if (!str) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');
  }

  // --- Bridge Authentication Helper ---
  function getAuthHeaders() {
    const token = localStorage.getItem('dhriti_token') || '';
    const headers = { 'Content-Type': 'application/json' };
    if (token) {
      headers['X-Dhriti-Token'] = token;
    }
    return headers;
  }

  // --- Executive Toast Notification Engine (Zero-Alert Standard) ---
  const DhritiToast = (function() {
    let container = null;

    function ensureContainer() {
      if (!container) {
        container = document.createElement('div');
        container.id = 'dhriti-toast-container';
        container.className = 'dhriti-toast-container';
        document.body.appendChild(container);
      }
    }

    function show({ title, message, type = 'info', duration = 3800, actionLabel, onAction }) {
      ensureContainer();

      const toast = document.createElement('div');
      toast.className = `dhriti-toast toast-${type}`;

      const iconMap = {
        success: `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polyline points="20 6 9 17 4 12"/></svg>`,
        info: `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>`,
        warning: `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>`,
        emergency: `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>`
      };

      toast.innerHTML = `
        <div class="toast-indicator">${iconMap[type] || iconMap.info}</div>
        <div class="toast-body">
          ${title ? `<div class="toast-title">${escapeHtml(title)}</div>` : ''}
          <div class="toast-msg">${escapeHtml(message)}</div>
        </div>
        ${actionLabel ? `<button type="button" class="toast-action-btn">${escapeHtml(actionLabel)}</button>` : ''}
        <button type="button" class="toast-dismiss-btn" title="Dismiss">✕</button>
      `;

      if (actionLabel && onAction) {
        toast.querySelector('.toast-action-btn').addEventListener('click', () => {
          onAction();
          dismiss(toast);
        });
      }

      toast.querySelector('.toast-dismiss-btn').addEventListener('click', () => dismiss(toast));

      container.appendChild(toast);

      if (window.DhritiAudio && typeof window.DhritiAudio.playPebble === 'function') {
        window.DhritiAudio.playPebble(1.1);
      }

      requestAnimationFrame(() => toast.classList.add('toast-visible'));

      if (duration > 0) {
        setTimeout(() => dismiss(toast), duration);
      }
    }

    function dismiss(toast) {
      if (!toast || toast.dataset.dismissing) return;
      toast.dataset.dismissing = 'true';
      toast.classList.remove('toast-visible');
      toast.classList.add('toast-hiding');
      setTimeout(() => {
        if (toast.parentNode) toast.parentNode.removeChild(toast);
      }, 250);
    }

    return {
      success: (msg, opts = {}) => show({ message: msg, type: 'success', ...opts }),
      info: (msg, opts = {}) => show({ message: msg, type: 'info', ...opts }),
      warn: (msg, opts = {}) => show({ message: msg, type: 'warning', ...opts }),
      emergency: (msg, opts = {}) => show({ message: msg, type: 'emergency', duration: 7000, ...opts })
    };
  })();

  // --- DOM Elements Cache ---
  const DOM = {};

  function initDOM() {
    DOM.body = document.body;
    DOM.heroViewport = document.getElementById('hero-viewport');
    DOM.appShell = document.getElementById('app-shell');
    DOM.gridBoard = document.getElementById('grid-board');
    DOM.tiles = Array.from(document.querySelectorAll('.tactile-tile'));
    DOM.paintingUnderlay = document.getElementById('painting-underlay');
    DOM.floatingQuote = document.getElementById('floating-quote');
    DOM.quoteText = document.getElementById('quote-text');
    DOM.quoteAuthor = document.getElementById('quote-author');
    DOM.modeBadge = document.getElementById('mode-badge');
    DOM.modeBadgeText = document.getElementById('mode-badge-text');
    DOM.btnToggleMode = document.getElementById('btn-toggle-dashboard-mode');
    DOM.btnToggleText = document.getElementById('btn-toggle-text');
    DOM.btnNavArtMode = document.getElementById('btn-nav-art-mode');
    DOM.btnEnterWorkspace = document.getElementById('btn-enter-workspace');
    DOM.btnNavReturnArt = document.getElementById('btn-nav-return-art');
    DOM.sidebarBrand = document.querySelector('.sidebar-brand');
    DOM.btnThemeToggle = document.getElementById('btn-theme-toggle');
    DOM.themeIconDark = document.getElementById('theme-icon-dark');
    DOM.themeIconLight = document.getElementById('theme-icon-light');
    DOM.bubbleLayer = document.getElementById('bubble-layer');
    DOM.miniTimerPill = document.getElementById('mini-timer-pill');
    DOM.miniTimerDisplay = document.getElementById('mini-timer-display');
    DOM.headerPomoPill = document.getElementById('header-pomo-pill');
    DOM.headerPomoDot = document.getElementById('header-pomo-dot');
    DOM.headerPomoPhase = document.getElementById('header-pomo-phase');
    DOM.headerPomoTime = document.getElementById('header-pomo-time');
    DOM.headerPomoToggle = document.getElementById('header-pomo-toggle');
    DOM.headerPomoPlayIcon = document.getElementById('header-pomo-play-icon');
    DOM.headerPomoPauseIcon = document.getElementById('header-pomo-pause-icon');
    DOM.btnReturnArt = document.getElementById('btn-return-art');
    DOM.navItems = Array.from(document.querySelectorAll('.nav-item'));
    DOM.shellViews = Array.from(document.querySelectorAll('.shell-view'));

    // Desk elements
    DOM.deskTopicBars = document.getElementById('desk-topic-bars');
    DOM.donutCanvas = document.getElementById('donut-stage-canvas');
    DOM.quickParkInput = document.getElementById('quick-park-input');
    DOM.btnQuickPark = document.getElementById('btn-quick-park');
    DOM.quickParkFeedback = document.getElementById('quick-park-feedback');

    // Focus elements
    DOM.focusBigTimer = document.getElementById('focus-big-timer');
    DOM.btnFocusStart = document.getElementById('btn-focus-start');
    DOM.btnFocusReset = document.getElementById('btn-focus-reset');
    DOM.focusPresetBtns = Array.from(document.querySelectorAll('.pomo-preset-btn'));
    DOM.alarmSoundSelect = document.getElementById('alarm-sound-select');
    DOM.btnTestAlarm = document.getElementById('btn-test-alarm');
    DOM.btnToggleNoise = document.getElementById('btn-toggle-noise');
    DOM.sliderNoiseVol = document.getElementById('slider-noise-vol');
    DOM.valNoiseVol = document.getElementById('val-noise-vol');

    // Tasks elements
    DOM.contractTaskList = document.getElementById('contract-task-list');
    DOM.completedTaskList = document.getElementById('completed-task-list');
    DOM.btnClearCompleted = document.getElementById('btn-clear-completed');
    DOM.btnOpenPoisonModal = document.getElementById('btn-open-poison-modal');
    DOM.poisonModal = document.getElementById('poison-modal-overlay');
    DOM.btnClosePoison = document.getElementById('btn-close-poison');
    DOM.poisonOptionsGrid = document.getElementById('poison-options-grid');

    // Parking & Mirror
    DOM.parkingTimelineContainer = document.getElementById('parking-timeline-container');
    DOM.parkingCountBadge = document.getElementById('parking-count-badge');
    DOM.parkingViewInput = document.getElementById('parking-view-input');
    DOM.btnParkingViewAdd = document.getElementById('btn-parking-view-add');
    DOM.parkingViewFeedback = document.getElementById('parking-view-feedback');
    DOM.tileParkingCount = document.getElementById('tile-parking-count');
    DOM.tileParkingLatest = document.getElementById('tile-parking-latest');
    DOM.tileMirrorCount = document.getElementById('tile-mirror-count');
    DOM.tileMirrorStatus = document.getElementById('tile-mirror-status');
    DOM.lifeAltList = document.getElementById('life-alt-list');
    DOM.btnAddLifeAlt = document.getElementById('btn-add-life-alt');
    DOM.lifeModal = document.getElementById('life-modal-overlay');
    DOM.btnCloseLife = document.getElementById('btn-close-life');
    DOM.btnSaveLifeAlt = document.getElementById('btn-save-life-alt');
    DOM.newLifeLabel = document.getElementById('new-life-label');
    DOM.newLifeCategory = document.getElementById('new-life-category');
    DOM.newLifeDuration = document.getElementById('new-life-duration');

    // Backlog & Guard
    DOM.backlogTableContainer = document.getElementById('backlog-table-container');
    DOM.backlogCountBadge = document.getElementById('backlog-count-badge');
    DOM.btnAddBacklog = document.getElementById('btn-add-backlog');
    DOM.newBacklogTitle = document.getElementById('new-backlog-title');
    DOM.newBacklogTier = document.getElementById('new-backlog-tier');
    DOM.btnEvalAutofill = document.getElementById('btn-eval-autofill');
    DOM.guardTestPrompt = document.getElementById('guard-test-prompt');
    DOM.btnEvalPrompt = document.getElementById('btn-eval-prompt');
    DOM.guardVerdictBox = document.getElementById('guard-verdict-box');

    // Lockdown Modal
    DOM.btnLockdown = document.getElementById('btn-lockdown');
    DOM.lockdownModal = document.getElementById('lockdown-modal-overlay');
    DOM.btnCloseLockdown = document.getElementById('btn-close-lockdown');
    DOM.btnConfirmLockdown = document.getElementById('btn-confirm-lockdown');
    DOM.btnCancelLockdown = document.getElementById('btn-cancel-lockdown');

    // Settings elements
    DOM.btnSettings = document.getElementById('btn-settings');
    DOM.settingsOverlay = document.getElementById('settings-overlay');
    DOM.btnCloseSettings = document.getElementById('btn-close-settings');
    DOM.shellSliderBrightness = document.getElementById('shell-slider-brightness');
    DOM.shellSliderBlur = document.getElementById('shell-slider-blur');
    DOM.shellSliderOpacity = document.getElementById('shell-slider-opacity');
    DOM.shellValBrightness = document.getElementById('shell-val-brightness');
    DOM.shellValBlur = document.getElementById('shell-val-blur');
    DOM.shellValOpacity = document.getElementById('shell-val-opacity');
    DOM.shellThemeCardDark = document.getElementById('shell-theme-card-dark');
    DOM.shellThemeCardLight = document.getElementById('shell-theme-card-light');
    DOM.modalSliderBrightness = document.getElementById('slider-bg-brightness');
    DOM.modalSliderBlur = document.getElementById('slider-bg-blur');
    DOM.modalSliderOpacity = document.getElementById('slider-bg-opacity');
    DOM.modalValBrightness = document.getElementById('val-bg-brightness');
    DOM.modalValBlur = document.getElementById('val-bg-blur');
    DOM.modalValOpacity = document.getElementById('val-bg-opacity');
    DOM.modalThemeCardDark = document.getElementById('theme-card-dark');
    DOM.modalThemeCardLight = document.getElementById('theme-card-light');
    DOM.btnResetUnderlayShell = document.getElementById('btn-reset-underlay-shell');
    DOM.btnResetUnderlayModal = document.getElementById('btn-reset-underlay-modal');
    DOM.artPresetGrid = document.getElementById('art-preset-grid');
    DOM.quotesManagerList = document.getElementById('quotes-manager-list');
    DOM.btnAddQuote = document.getElementById('btn-add-quote');
    DOM.newQuoteText = document.getElementById('new-quote-text');
    DOM.newQuoteAuthor = document.getElementById('new-quote-author');
    DOM.btnFetchPoetryQuick = document.getElementById('btn-fetch-poetrydb-quick');
    DOM.btnFetchPoetryModal = document.getElementById('btn-fetch-poetrydb-modal');
    DOM.poetryStatusPill = document.getElementById('poetrydb-status-pill');
    DOM.poetryStatusModal = document.getElementById('poetrydb-status-modal');
    DOM.authorChips = Array.from(document.querySelectorAll('.author-chip'));
    DOM.streakRibbon = document.getElementById('stats-streak-ribbon');
    DOM.ledgerContainer = document.getElementById('ledger-events-container');
    DOM.topicsBreakdownContainer = document.getElementById('topics-breakdown-container');
    DOM.coOccurrenceContainer = document.getElementById('co-occurrence-chips-container');

    // Settings tabs & Local Gallery Studio elements
    DOM.settingsTabs = document.querySelectorAll('.settings-tabs-nav .tab-btn');
    DOM.tabPanes = document.querySelectorAll('.settings-tab-content .tab-pane');
    DOM.artUploadDropzone = document.getElementById('art-upload-dropzone');
    DOM.localArtFileInput = document.getElementById('local-art-file-input');
    DOM.btnBrowseImages = document.getElementById('btn-browse-images');
    DOM.uploadProgressWrap = document.getElementById('upload-progress-wrap');
    DOM.uploadProgressFill = document.getElementById('upload-progress-fill');
    DOM.uploadProgressText = document.getElementById('upload-progress-text');
    DOM.localImagesCountPill = document.getElementById('local-images-count-pill');
    DOM.checkCycleUserUploads = document.getElementById('check-cycle-user-uploads');
    DOM.btnRefreshGallery = document.getElementById('btn-refresh-gallery');
    DOM.localArtGrid = document.getElementById('local-art-grid');
    DOM.galleryServerStatus = document.getElementById('gallery-server-status');
    DOM.galleryStatusText = document.getElementById('gallery-status-text');
    DOM.customArtUrl = document.getElementById('custom-art-url');
    DOM.btnAddArt = document.getElementById('btn-add-art');

    // Artwork Sets & Collections elements
    DOM.artSetsGrid = document.getElementById('art-sets-grid');
    DOM.artSetsCountPill = document.getElementById('art-sets-count-pill');
    DOM.galleryActiveSetLabel = document.getElementById('gallery-active-set-label');
    DOM.setInspectorOverlay = document.getElementById('set-inspector-overlay');
    DOM.setInspectorTitle = document.getElementById('set-inspector-title');
    DOM.setInspectorCount = document.getElementById('set-inspector-count');
    DOM.setInspectorGrid = document.getElementById('set-inspector-grid');
    DOM.btnUseInspectedSet = document.getElementById('btn-use-inspected-set');
    DOM.btnInspectorAddPhotos = document.getElementById('btn-inspector-add-photos');
    DOM.btnInspectorDeleteSet = document.getElementById('btn-inspector-delete-set');
    DOM.btnCreateNewSet = document.getElementById('btn-create-new-set');
    DOM.btnCloseInspector = document.getElementById('btn-close-inspector');
    DOM.uploadSetModalOverlay = document.getElementById('upload-set-modal-overlay');
    DOM.uploadTargetSetSelect = document.getElementById('upload-target-set-select');
    DOM.groupNewSetName = document.getElementById('group-new-set-name');
    DOM.inputNewSetName = document.getElementById('input-new-set-name');
    DOM.btnCancelUploadSet = document.getElementById('btn-cancel-upload-set');
    DOM.btnConfirmUploadSet = document.getElementById('btn-confirm-upload-set');
    DOM.uploadSetFilesCount = document.getElementById('upload-set-files-count');
    DOM.btnCloseUploadSetModal = document.getElementById('btn-close-upload-set-modal');

    // Emergency & Recall Modal elements
    DOM.btnEmergencySidebar = document.getElementById('btn-emergency-sidebar');
    DOM.btnEmergencyTop = document.getElementById('btn-emergency-top');
    DOM.emergencyOverlay = document.getElementById('emergency-modal-overlay');
    DOM.emergencyReason = document.getElementById('emergency-reason-input');
    DOM.emergencyCharCount = document.getElementById('emergency-char-count');
    DOM.btnConfirmEmergency = document.getElementById('btn-confirm-emergency');
    DOM.btnCancelEmergency = document.getElementById('btn-cancel-emergency');
    DOM.btnCancelEmergencyX = document.getElementById('btn-cancel-emergency-x');

    DOM.recallOverlay = document.getElementById('recall-modal-overlay');
    DOM.recallTargetLabel = document.getElementById('recall-target-label');
    DOM.recallSynthesisInput = document.getElementById('recall-synthesis-input');
    DOM.recallWordCount = document.getElementById('recall-word-count');
    DOM.recallStatusHint = document.getElementById('recall-status-hint');
    DOM.btnSubmitRecall = document.getElementById('btn-submit-recall');
    DOM.btnCancelRecall = document.getElementById('btn-cancel-recall');
    DOM.btnCancelRecallX = document.getElementById('btn-cancel-recall-x');

    // Decompression elements
    DOM.btnStartDecomp = document.getElementById('btn-start-decompression');
    DOM.btnEndDecomp = document.getElementById('btn-end-decompression');
    DOM.decompStatusVal = document.getElementById('decomp-status-val');
    DOM.decompDurationVal = document.getElementById('decomp-duration-val');
    DOM.decompStrikesVal = document.getElementById('decomp-strikes-val');

    // System Settings elements
    DOM.settingBridgeToken = document.getElementById('setting-bridge-token');
    DOM.btnSaveToken = document.getElementById('btn-save-token');
    DOM.saveTokenFeedback = document.getElementById('save-token-feedback');
    DOM.btnFactoryReset = document.getElementById('btn-factory-reset');

    // Floating Command HUD elements
    DOM.floatingHUD = document.getElementById('floating-command-hud');
    DOM.hudElapsedTime = document.getElementById('hud-elapsed-time');
    DOM.hudPomoClock = document.getElementById('hud-pomo-clock');
    DOM.hudPomoPlay = document.getElementById('hud-pomo-play');
    DOM.hudBtnQuickPark = document.getElementById('hud-btn-quick-park');
    DOM.hudBtnEmergency = document.getElementById('hud-btn-emergency');
    DOM.hudBtnPalette = document.getElementById('hud-btn-palette');
    DOM.btnTopbarCommand = document.getElementById('btn-topbar-command');
    DOM.recallProgressFill = document.getElementById('recall-progress-fill');

    // Command Palette elements
    DOM.commandPaletteOverlay = document.getElementById('command-palette-overlay');
    DOM.paletteSearchInput = document.getElementById('palette-search-input');
    DOM.paletteResultsList = document.getElementById('palette-results-list');
    DOM.btnClosePaletteX = document.getElementById('btn-close-palette-x');

    // Keyboard Shortcuts modal elements
    DOM.shortcutsModalOverlay = document.getElementById('shortcuts-modal-overlay');
    DOM.btnCloseShortcutsX = document.getElementById('btn-close-shortcuts-x');

    // Decompression progressive UI elements
    DOM.decompProgressContainer = document.getElementById('decomp-progress-container');
    DOM.decompProgressBar = document.getElementById('decomp-progress-bar');
    DOM.decompProgressText = document.getElementById('decomp-progress-text');
  }

  // --- Dual-Mode Router ---
  function setMode(newMode) {
    state.mode = newMode;
    if (newMode === 'dashboard') {
      DOM.body.classList.remove('mode-picture');
      DOM.body.classList.add('mode-dashboard');
      DOM.appShell.style.display = 'flex';
      if (DOM.modeBadgeText) DOM.modeBadgeText.textContent = 'Dashboard Shell';
      if (DOM.btnToggleText) DOM.btnToggleText.textContent = 'Still Mode';
      if (window.DhritiBubbles && typeof window.DhritiBubbles.clear === 'function') {
        window.DhritiBubbles.clear();
      }
      showView(state.currentView || 'desk');
      drawDonutChart();
      renderTopicBars();
    } else {
      DOM.body.classList.remove('mode-dashboard');
      DOM.body.classList.add('mode-picture');
      DOM.appShell.style.display = 'none';
      if (DOM.modeBadgeText) DOM.modeBadgeText.textContent = 'Still Mode';
      if (DOM.btnToggleText) DOM.btnToggleText.textContent = 'Enter Dashboard Shell';
      if (window.DhritiBubbles && typeof window.DhritiBubbles.updateLoopState === 'function') {
        window.DhritiBubbles.updateLoopState();
      }
      drawDonutChart();
    }
  }

  function showView(viewId) {
    state.currentView = viewId;
    DOM.navItems.forEach(btn => {
      btn.classList.toggle('active', btn.dataset.view === viewId);
    });
    DOM.shellViews.forEach(view => {
      view.classList.toggle('active', view.id === `view-${viewId}`);
    });

    if (viewId === 'desk') {
      drawDonutChart();
      renderTopicBars();
    } else if (viewId === 'tasks') {
      renderContractTasks();
    } else if (viewId === 'completed') {
      renderCompletedTasks();
    } else if (viewId === 'topics') {
      renderTopicsView();
    } else if (viewId === 'parking') {
      renderParkingTimeline();
    } else if (viewId === 'mirror') {
      renderLifeAlts();
    } else if (viewId === 'backlog') {
      renderBacklogTable();
    } else if (viewId === 'stats') {
      renderStreakRibbon();
    } else if (viewId === 'ledger') {
      renderLedgerTable();
    }
  }

  // --- Solitaire / Minesweeper Wave Sweep Flip ---
  function flipToDashboard() {
    if (state.mode === 'dashboard') return;
    if (window.DhritiAudio) window.DhritiAudio.playFlipClick(0.8);

    // Wave cascade flip on tactile tiles
    DOM.tiles.forEach((tile, idx) => {
      const delay = idx * 60;
      setTimeout(() => {
        tile.classList.add('is-flipped');
        if (window.DhritiAudio && idx % 2 === 0) window.DhritiAudio.playChime(idx, 0.3);
      }, delay);
    });

    setTimeout(() => {
      setMode('dashboard');
    }, DOM.tiles.length * 60 + 350);
  }

  function returnToArt() {
    setMode('picture');
    DOM.tiles.forEach(tile => tile.classList.remove('is-flipped'));
    if (window.DhritiAudio) window.DhritiAudio.playChime(0, 0.4);
  }

  // --- Theme Controller ---
  function setTheme(newTheme) {
    state.theme = newTheme;
    if (newTheme === 'light') {
      DOM.body.classList.remove('theme-dark');
      DOM.body.classList.add('theme-light');
      if (DOM.themeIconDark) DOM.themeIconDark.style.display = 'none';
      if (DOM.themeIconLight) DOM.themeIconLight.style.display = 'block';
    } else {
      DOM.body.classList.remove('theme-light');
      DOM.body.classList.add('theme-dark');
      if (DOM.themeIconDark) DOM.themeIconDark.style.display = 'block';
      if (DOM.themeIconLight) DOM.themeIconLight.style.display = 'none';
    }

    // Keep theme selector cards in sync across Settings view and modal
    if (DOM.shellThemeCardDark) DOM.shellThemeCardDark.classList.toggle('active', newTheme === 'dark');
    if (DOM.shellThemeCardLight) DOM.shellThemeCardLight.classList.toggle('active', newTheme === 'light');
    const modalDark = document.getElementById('theme-card-dark');
    const modalLight = document.getElementById('theme-card-light');
    if (modalDark) modalDark.classList.toggle('active', newTheme === 'dark');
    if (modalLight) modalLight.classList.toggle('active', newTheme === 'light');

    updateUnderlayStyles();
    drawDonutChart();
  }

  function updateUnderlayStyles() {
    const brightnessVal = state.underlay.brightness / 100;
    const blurVal = `${state.underlay.blur}px`;
    const opacityVal = state.underlay.opacity / 100;

    const root = document.documentElement;
    root.style.setProperty('--dash-bg-brightness', brightnessVal);
    root.style.setProperty('--dash-bg-blur', blurVal);
    root.style.setProperty('--dash-bg-opacity', opacityVal);
    
    // Dynamic glassmorphism opacity for dashboard cards
    const isDark = !document.body.classList.contains('theme-light');
    const cardAlpha = isDark ? (0.60 + (opacityVal * 0.25)) : (0.70 + (opacityVal * 0.20));
    const cardGlass = isDark ? `rgba(32, 37, 59, ${cardAlpha})` : `rgba(255, 255, 255, ${cardAlpha})`;
    root.style.setProperty('--card-bg-glass', cardGlass);

    if (document.body) {
      document.body.style.setProperty('--dash-bg-brightness', brightnessVal);
      document.body.style.setProperty('--dash-bg-blur', blurVal);
      document.body.style.setProperty('--dash-bg-opacity', opacityVal);
      document.body.style.setProperty('--card-bg-glass', cardGlass);
    }

    // Direct inline style application for zero-lag instant visual feedback
    if (DOM.paintingUnderlay) {
      DOM.paintingUnderlay.style.filter = `blur(${blurVal}) brightness(${brightnessVal})`;
      DOM.paintingUnderlay.style.opacity = opacityVal.toString();
    }

    // Persist to local storage
    try {
      localStorage.setItem('dhriti_bg_brightness', state.underlay.brightness);
      localStorage.setItem('dhriti_bg_blur', state.underlay.blur);
      localStorage.setItem('dhriti_bg_opacity', state.underlay.opacity);
    } catch (e) {}

    // Sync input sliders and labels across Settings view and modal
    if (DOM.shellSliderBrightness) DOM.shellSliderBrightness.value = state.underlay.brightness;
    if (DOM.shellSliderBlur) DOM.shellSliderBlur.value = state.underlay.blur;
    if (DOM.shellSliderOpacity) DOM.shellSliderOpacity.value = state.underlay.opacity;
    if (DOM.shellValBrightness) DOM.shellValBrightness.textContent = `${state.underlay.brightness}%`;
    if (DOM.shellValBlur) DOM.shellValBlur.textContent = `${state.underlay.blur} px`;
    if (DOM.shellValOpacity) DOM.shellValOpacity.textContent = `${state.underlay.opacity}%`;

    if (DOM.modalSliderBrightness) DOM.modalSliderBrightness.value = state.underlay.brightness;
    if (DOM.modalSliderBlur) DOM.modalSliderBlur.value = state.underlay.blur;
    if (DOM.modalSliderOpacity) DOM.modalSliderOpacity.value = state.underlay.opacity;
    if (DOM.modalValBrightness) DOM.modalValBrightness.textContent = `${state.underlay.brightness}%`;
    if (DOM.modalValBlur) DOM.modalValBlur.textContent = `${state.underlay.blur} px`;
    if (DOM.modalValOpacity) DOM.modalValOpacity.textContent = `${state.underlay.opacity}%`;
  }

  function resetUnderlayDefaults() {
    state.underlay = {
      brightness: 100,
      blur: 0,
      opacity: 100
    };
    setTheme('dark');
    updateUnderlayStyles();
    if (window.DhritiAudio) window.DhritiAudio.playChime(5, 0.35);
  }

  // --- Donut Chart Renderer (Canvas-based for Desk & Mode 1 Tile 2) ---
  function drawDonutChart() {
    const canvases = [DOM.donutCanvas, document.getElementById('tile-donut-stage-canvas')].filter(Boolean);
    canvases.forEach(canvas => {
      const ctx = canvas.getContext('2d');
      const w = canvas.width;
      const h = canvas.height;
      ctx.clearRect(0, 0, w, h);

      const centerX = w / 2;
      const centerY = h / 2;
      const radius = Math.min(centerX, centerY) - 18;
      const thickness = 14;

      const stagePct = state.stageRatio !== undefined ? state.stageRatio : 0.0;
      const startAngle = -Math.PI / 2;
      const stageAngle = startAngle + (Math.PI * 2 * stagePct);

      // Track
      ctx.beginPath();
      ctx.arc(centerX, centerY, radius, 0, Math.PI * 2);
      ctx.strokeStyle = state.theme === 'dark' ? '#2a304e' : '#e2e8f0';
      ctx.lineWidth = thickness;
      ctx.stroke();

      // Stage Arc (only if active work exists)
      if (stagePct > 0) {
        ctx.beginPath();
        ctx.arc(centerX, centerY, radius, startAngle, stageAngle);
        ctx.strokeStyle = state.theme === 'dark' ? '#8b78f6' : '#00b894';
        ctx.lineWidth = thickness;
        ctx.lineCap = 'round';
        ctx.stroke();
      }

      // Center text with Poiret One font
      const pctText = stagePct > 0 ? `${Math.round(stagePct * 100)}%` : '0%';
      ctx.fillStyle = state.theme === 'dark' ? '#ffffff' : '#0f172a';
      ctx.font = '700 22px "Poiret One", sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(pctText, centerX, centerY - 2);

      ctx.fillStyle = state.theme === 'dark' ? '#a0a7c4' : '#64748b';
      ctx.font = 'italic 700 10px "Poiret One", sans-serif';
      ctx.fillText(stagePct > 0 ? 'STAGE' : 'STAGE (0m)', centerX, centerY + 14);
    });
  }

  // --- Topic-Time Stacked Bar Distribution (D-091 / L-11) ---
  function renderTopicBars() {
    if (!DOM.deskTopicBars) return;
    DOM.deskTopicBars.innerHTML = '';

    if (state.topicTime.length === 0) {
      DOM.deskTopicBars.innerHTML = '<div style="padding: 16px; text-align: center; color: var(--text-dim); font-size: 13px;">No topic browsing recorded today.</div>';
      return;
    }

    const maxMinutes = Math.max(...state.topicTime.map(t => t.duration_min), 1);

    state.topicTime.forEach(item => {
      const row = document.createElement('div');
      row.className = 'topic-bar-row';

      const hours = (item.duration_min / 60).toFixed(1);
      const widthPct = Math.min(100, (item.duration_min / maxMinutes) * 100);

      row.innerHTML = `
        <div class="topic-bar-meta">
          <span><strong>${item.domain}</strong> — ${item.category}</span>
          <div style="display: flex; align-items: center; gap: 8px;">
            <span>${hours}h (${item.duration_min}m)</span>
            <button type="button" class="btn-remove-item" data-remove-topic="${item.id}" title="Remove topic">✕</button>
          </div>
        </div>
        <div class="topic-bar-track">
          <div class="topic-bar-seg ${item.is_stage ? 'stage' : 'audience'}" style="width: ${widthPct}%;"></div>
        </div>
      `;
      DOM.deskTopicBars.appendChild(row);
    });

    // Wire topic removal
    DOM.deskTopicBars.querySelectorAll('[data-remove-topic]').forEach(btn => {
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        const tid = btn.getAttribute('data-remove-topic');
        state.topicTime = state.topicTime.filter(t => t.id !== tid);
        renderTopicBars();
        drawDonutChart();
      });
    });
  }

  // --- Active Tasks & Balancer (D-093) ---
  function renderContractTasks() {
    if (!DOM.contractTaskList) return;
    DOM.contractTaskList.innerHTML = '';

    if (state.activeTasks.length === 0) {
      DOM.contractTaskList.innerHTML = `
        <div style="padding: 28px; text-align: center; color: var(--text-dim); border: 1px dashed rgba(139, 120, 246, 0.2); border-radius: 12px; font-size: 13px;">
          <div style="font-size: 18px; margin-bottom: 6px; opacity: 0.6;">◈</div>
          Sovereign Horizon Clear. Seal today's daily contract or pull targets from Vidura feed.
        </div>
      `;
      return;
    }

    state.activeTasks.forEach((task, idx) => {
      const row = document.createElement('div');
      row.className = 'task-item-row';
      const safeTitle = escapeHtml(task.title);
      row.innerHTML = `
        <div class="task-item-left" style="flex: 1; min-width: 0;">
          <input type="checkbox" class="task-checkbox" data-index="${idx}" ${task.done ? 'checked' : ''}>
          <span class="task-name" data-task-id="${task.id}" style="${task.done ? 'text-decoration: line-through; opacity: 0.6;' : ''}; cursor: pointer;" title="Double-click to edit inline">${safeTitle}</span>
        </div>
        <div style="display: flex; align-items: center; gap: 8px;">
          <span class="task-units-badge">${task.units || 1.0}u</span>
          <span class="card-badge ${task.done ? 'success' : 'info'}">${task.proof || 'learning'}</span>
          <div class="task-hover-actions">
            ${!task.done ? `
            <button type="button" class="action-icon-btn btn-verify-icon" data-verify-task="${task.id}" data-task-title="${safeTitle}" title="Submit Recall Synthesis Proof (50+ words)">
              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M12 20h9"/><path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"/></svg>
              <span>Verify</span>
            </button>` : ''}
            <button type="button" class="action-icon-btn btn-edit-icon" data-edit-task="${task.id}" title="Edit Target">
              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>
            </button>
            <button type="button" class="action-icon-btn btn-danger-icon" data-remove-task="${task.id}" title="Remove Target">
              <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
            </button>
          </div>
        </div>
      `;
      DOM.contractTaskList.appendChild(row);
    });

    // Wire checkboxes (claim via bridge)
    DOM.contractTaskList.querySelectorAll('.task-checkbox').forEach(cb => {
      cb.addEventListener('change', async e => {
        const i = parseInt(e.target.dataset.index, 10);
        const task = state.activeTasks[i];
        if (!task) return;
        task.done = e.target.checked;
        if (task.done) {
          if (window.DhritiAudio) window.DhritiAudio.playBell();
          try {
            await fetch('/targets/claim', {
              method: 'POST',
              headers: getAuthHeaders(),
              body: JSON.stringify({ target_id: task.id, label: task.title })
            });
            DhritiToast.success(`Target claimed: ${task.title}`);
            syncDashboardTruth();
          } catch (err) {
            console.warn('Target claim error:', err);
          }
        }
        renderContractTasks();
      });
    });

    // Wire Verify Recall button
    DOM.contractTaskList.querySelectorAll('[data-verify-task]').forEach(btn => {
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        const tid = btn.getAttribute('data-verify-task');
        const title = btn.getAttribute('data-task-title') || 'Target Deliverable';
        openRecallModal(tid, title);
      });
    });

    // Wire Edit button (Inline editing, zero layout shift, zero OS prompt)
    function activateInlineEdit(tid, rowEl) {
      const task = state.activeTasks.find(t => t.id === tid);
      if (!task || !rowEl) return;
      const nameSpan = rowEl.querySelector('.task-name');
      if (!nameSpan || nameSpan.tagName === 'INPUT') return;

      const input = document.createElement('input');
      input.type = 'text';
      input.className = 'inline-title-input';
      input.value = task.title;
      nameSpan.replaceWith(input);
      input.focus();
      input.select();

      let committed = false;
      const commit = () => {
        if (committed) return;
        committed = true;
        const val = input.value.trim();
        if (val && val !== task.title) {
          task.title = val;
          DhritiToast.info('Target title updated');
        }
        renderContractTasks();
      };

      input.addEventListener('keydown', ke => {
        if (ke.key === 'Enter') {
          ke.preventDefault();
          commit();
        } else if (ke.key === 'Escape') {
          ke.preventDefault();
          committed = true;
          renderContractTasks();
        }
      });
      input.addEventListener('blur', commit);
    }

    DOM.contractTaskList.querySelectorAll('[data-edit-task]').forEach(btn => {
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        const tid = btn.getAttribute('data-edit-task');
        activateInlineEdit(tid, btn.closest('.task-item-row'));
      });
    });

    DOM.contractTaskList.querySelectorAll('.task-name').forEach(span => {
      span.addEventListener('dblclick', (e) => {
        e.stopPropagation();
        const tid = span.getAttribute('data-task-id');
        activateInlineEdit(tid, span.closest('.task-item-row'));
      });
    });

    // Wire task removal
    DOM.contractTaskList.querySelectorAll('[data-remove-task]').forEach(btn => {
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        const tid = btn.getAttribute('data-remove-task');
        state.activeTasks = state.activeTasks.filter(t => t.id !== tid);
        DhritiToast.info('Target removed from horizon');
        renderContractTasks();
      });
    });
  }

  // --- Modal Management (Emergency Release & Recall Synthesis) ---
  let currentRecallTargetId = null;

  function openRecallModal(targetId, targetTitle) {
    currentRecallTargetId = targetId;
    if (DOM.recallTargetLabel) DOM.recallTargetLabel.textContent = targetTitle;
    if (DOM.recallSynthesisInput) DOM.recallSynthesisInput.value = '';
    if (DOM.recallWordCount) DOM.recallWordCount.textContent = '0 / 50 words';
    if (DOM.recallProgressFill) {
      DOM.recallProgressFill.style.width = '0%';
      DOM.recallProgressFill.style.background = 'linear-gradient(90deg, #f59e0b, #10b981)';
    }
    if (DOM.recallStatusHint) {
      DOM.recallStatusHint.textContent = '50 words required';
      DOM.recallStatusHint.style.color = 'var(--accent-amber)';
    }
    if (DOM.btnSubmitRecall) DOM.btnSubmitRecall.disabled = true;
    if (DOM.recallOverlay) DOM.recallOverlay.classList.add('active');
  }

  function closeRecallModal() {
    currentRecallTargetId = null;
    if (DOM.recallOverlay) DOM.recallOverlay.classList.remove('active');
  }

  function openEmergencyModal() {
    if (DOM.emergencyReason) DOM.emergencyReason.value = '';
    if (DOM.emergencyCharCount) DOM.emergencyCharCount.textContent = '0 / 10 characters';
    if (DOM.btnConfirmEmergency) DOM.btnConfirmEmergency.disabled = true;
    if (DOM.emergencyOverlay) DOM.emergencyOverlay.classList.add('active');
  }

  function closeEmergencyModal() {
    if (DOM.emergencyOverlay) DOM.emergencyOverlay.classList.remove('active');
  }

  // --- Executive Command Palette (Linear / Raycast Standard) ---
  const PALETTE_COMMANDS = [
    // Navigation
    { id: 'view-desk', title: 'The Desk Overview', category: 'Navigation', icon: '🖥️', kbd: '1', action: () => { setMode('dashboard'); showView('desk'); } },
    { id: 'view-tasks', title: 'Active Daily Contract Tasks', category: 'Navigation', icon: '📋', kbd: '2', action: () => { setMode('dashboard'); showView('tasks'); } },
    { id: 'view-focus', title: 'Vidura Study Tube & Deep Focus', category: 'Navigation', icon: '📺', kbd: '3', action: () => { setMode('dashboard'); showView('focus'); } },
    { id: 'view-settings', title: 'Soundscape & Chimes Studio', category: 'Navigation', icon: '🎵', kbd: '4', action: () => { setMode('dashboard'); showView('settings'); } },
    { id: 'view-parking', title: 'Curiosity Parking Lot Timeline', category: 'Navigation', icon: '📬', kbd: '5', action: () => { setMode('dashboard'); showView('parking'); } },
    { id: 'view-mirror', title: 'Life Mirror & Thought Bubbles', category: 'Navigation', icon: '🪞', kbd: '6', action: () => { setMode('dashboard'); showView('mirror'); } },
    { id: 'view-completed', title: 'Completed Target Archive', category: 'Navigation', icon: '✅', kbd: '', action: () => { setMode('dashboard'); showView('completed'); } },
    { id: 'view-topics', title: 'Topics & Embedding Axis', category: 'Navigation', icon: '🧭', kbd: '', action: () => { setMode('dashboard'); showView('topics'); } },
    { id: 'view-ledger', title: 'Tamper-Evident Ledger', category: 'Navigation', icon: '⛓️', kbd: '', action: () => { setMode('dashboard'); showView('ledger'); } },
    { id: 'view-stats', title: 'Honest Metrics & Streak', category: 'Navigation', icon: '📊', kbd: '', action: () => { setMode('dashboard'); showView('stats'); } },

    // Actions
    { id: 'act-park', title: 'Quick Park Curiosity Thought', category: 'Actions', icon: '💡', kbd: '⌘P', action: () => { setMode('dashboard'); showView('desk'); const qp = document.getElementById('quick-park-input'); if (qp) { qp.focus(); qp.select(); } } },
    { id: 'act-pomo', title: 'Start / Pause Pomodoro Sprint', category: 'Actions', icon: '⏱️', kbd: 'Space', action: () => togglePomodoro() },
    { id: 'act-decomp', title: 'Start Decompression Transition', category: 'Actions', icon: '🌅', kbd: '', action: () => { setMode('dashboard'); showView('desk'); const btn = document.getElementById('btn-start-decompression'); if (btn && btn.style.display !== 'none') btn.click(); } },
    { id: 'act-emergency', title: 'Break-Glass Release Exception (D-019)', category: 'Actions', icon: '🚨', kbd: 'Esc', action: () => openEmergencyModal() },
    { id: 'act-art', title: 'Return to Still Museum Art', category: 'Actions', icon: '🖼️', kbd: 'Esc', action: () => returnToArt() },
    { id: 'act-shortcuts', title: 'Keyboard Shortcuts Cheatsheet', category: 'Actions', icon: '⌨️', kbd: '?', action: () => openShortcutsModal() },
    { id: 'act-sync-yt', title: 'Sync YouTube Watch Later to Vidura', category: 'Actions', icon: '🔄', kbd: '', action: () => { const btn = document.getElementById('btn-sync-youtube-top'); if (btn) btn.click(); } }
  ];

  let activePaletteIndex = 0;
  let filteredCommands = [];

  function openCommandPalette() {
    state.isCommandPaletteOpen = true;
    if (DOM.commandPaletteOverlay) {
      DOM.commandPaletteOverlay.classList.add('active');
    }
    if (DOM.paletteSearchInput) {
      DOM.paletteSearchInput.value = '';
      setTimeout(() => DOM.paletteSearchInput.focus(), 40);
    }
    renderPaletteResults('');
    if (window.DhritiAudio && typeof window.DhritiAudio.playPebble === 'function') {
      window.DhritiAudio.playPebble(1.1);
    }
  }

  function closeCommandPalette() {
    state.isCommandPaletteOpen = false;
    if (DOM.commandPaletteOverlay) {
      DOM.commandPaletteOverlay.classList.remove('active');
    }
    if (DOM.paletteSearchInput) {
      DOM.paletteSearchInput.blur();
    }
  }

  function renderPaletteResults(query) {
    if (!DOM.paletteResultsList) return;
    const cleanQuery = (query || '').toLowerCase().trim();
    filteredCommands = PALETTE_COMMANDS.filter(cmd => {
      if (!cleanQuery) return true;
      return cmd.title.toLowerCase().includes(cleanQuery) ||
             cmd.category.toLowerCase().includes(cleanQuery);
    });

    if (activePaletteIndex >= filteredCommands.length) {
      activePaletteIndex = Math.max(0, filteredCommands.length - 1);
    }

    if (filteredCommands.length === 0) {
      DOM.paletteResultsList.innerHTML = `
        <div style="padding: 24px; text-align: center; color: var(--text-muted); font-size: 13px;">
          No matching commands found.
        </div>
      `;
      return;
    }

    const groups = {};
    filteredCommands.forEach((cmd, idx) => {
      if (!groups[cmd.category]) groups[cmd.category] = [];
      groups[cmd.category].push({ ...cmd, globalIdx: idx });
    });

    let html = '';
    Object.keys(groups).forEach(cat => {
      html += `<div class="palette-group-header">${cat}</div>`;
      groups[cat].forEach(item => {
        const isSelected = item.globalIdx === activePaletteIndex;
        html += `
          <div class="palette-item ${isSelected ? 'active' : ''}" data-idx="${item.globalIdx}">
            <div class="palette-item-icon">${item.icon}</div>
            <div class="palette-item-details">
              <span class="palette-item-title">${escapeHtml(item.title)}</span>
              <span class="palette-item-subtitle">${cat}</span>
            </div>
            ${item.kbd ? `<div class="palette-item-kbd"><kbd>${item.kbd}</kbd></div>` : ''}
          </div>
        `;
      });
    });

    DOM.paletteResultsList.innerHTML = html;

    const itemEls = DOM.paletteResultsList.querySelectorAll('.palette-item');
    itemEls.forEach(el => {
      el.addEventListener('click', () => {
        const idx = parseInt(el.dataset.idx, 10);
        executePaletteCommand(idx);
      });
      el.addEventListener('mouseenter', () => {
        const idx = parseInt(el.dataset.idx, 10);
        if (activePaletteIndex !== idx) {
          activePaletteIndex = idx;
          itemEls.forEach(item => item.classList.remove('active'));
          el.classList.add('active');
        }
      });
    });
  }

  function navigatePalette(direction) {
    if (filteredCommands.length === 0) return;
    activePaletteIndex = (activePaletteIndex + direction + filteredCommands.length) % filteredCommands.length;
    renderPaletteResults(DOM.paletteSearchInput ? DOM.paletteSearchInput.value : '');
    const activeEl = DOM.paletteResultsList.querySelector('.palette-item.active');
    if (activeEl) {
      activeEl.scrollIntoView({ block: 'nearest' });
    }
    if (window.DhritiAudio && typeof window.DhritiAudio.playPebble === 'function') {
      window.DhritiAudio.playPebble(0.6);
    }
  }

  function executeActivePaletteCommand() {
    executePaletteCommand(activePaletteIndex);
  }

  function executePaletteCommand(index) {
    if (filteredCommands[index] && typeof filteredCommands[index].action === 'function') {
      const cmd = filteredCommands[index];
      closeCommandPalette();
      cmd.action();
      if (window.DhritiAudio && typeof window.DhritiAudio.playPebble === 'function') {
        window.DhritiAudio.playPebble(1.3);
      }
    }
  }

  // --- Keyboard Shortcuts Cheatsheet Modal ---
  function openShortcutsModal() {
    if (DOM.shortcutsModalOverlay) {
      DOM.shortcutsModalOverlay.classList.add('active');
      if (window.DhritiAudio && typeof window.DhritiAudio.playPebble === 'function') {
        window.DhritiAudio.playPebble(1.0);
      }
    }
  }

  function closeShortcutsModal() {
    if (DOM.shortcutsModalOverlay) {
      DOM.shortcutsModalOverlay.classList.remove('active');
    }
  }

  function renderCompletedTasks() {
    if (!DOM.completedTaskList) return;
    DOM.completedTaskList.innerHTML = '';

    if (state.completedTasks.length === 0) {
      DOM.completedTaskList.innerHTML = '<div style="padding: 16px; text-align: center; color: var(--text-dim); font-size: 13px;">No completed targets yet today.</div>';
      return;
    }

    state.completedTasks.forEach(task => {
      const row = document.createElement('div');
      row.className = 'task-item-row';
      const safeTitle = escapeHtml(task.title);
      const safeProof = escapeHtml(task.proof || 'verified');
      const safeTs = escapeHtml(task.timestamp || 'Today');
      row.innerHTML = `
        <div>
          <span class="task-name">${safeTitle}</span>
          <div style="font-size: 11px; color: var(--text-dim); margin-top: 2px;">Verified at ${safeTs}</div>
        </div>
        <span class="card-badge success">${safeProof}</span>
      `;
      DOM.completedTaskList.appendChild(row);
    });
  }

  // --- Pick Your Poison Equivalence Solver (D-093 / L-12) ---
  async function openPickYourPoison() {
    if (!DOM.poisonOptionsGrid) return;
    DOM.poisonOptionsGrid.innerHTML = '';

    // L-12: If backlog has no items, display honest empty state rather than synthetic illusions
    if (!state.backlog || state.backlog.length === 0) {
      DOM.poisonOptionsGrid.innerHTML = `
        <div style="grid-column: 1/-1; text-align: center; color: var(--text-muted); padding: 36px 20px;">
          <p style="font-size: 15px; font-weight: 500; color: var(--text-main);">No backlog tasks available to balance.</p>
          <p style="font-size: 12px; margin-top: 8px;">Add engineering tasks or interview prep targets to your backlog first.</p>
        </div>
      `;
      DOM.poisonModal.classList.add('active');
      return;
    }

    let options = [];
    try {
      const resp = await fetch('/api/task/poison', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ deficit: 2.0, backlog: state.backlog })
      });
      if (resp.ok) {
        const data = await resp.json();
        options = data.options || [];
      }
    } catch (_) {}

    // Fallback in-browser solver from real active backlog tasks if bridge is offline
    if (options.length === 0 && state.backlog.length > 0) {
      const b1 = state.backlog.slice(0, 2);
      const b2 = state.backlog.slice(1, 3);
      if (b1.length > 0) {
        options.push({
          label: 'Option A: Primary Task Combo',
          units: b1.reduce((acc, t) => acc + (t.units || 1.0), 0),
          items: b1.map(t => `${t.title} (${t.units || 1.0}u)`)
        });
      }
      if (b2.length > 0 && b2 !== b1) {
        options.push({
          label: 'Option B: Alternative Task Combo',
          units: b2.reduce((acc, t) => acc + (t.units || 1.0), 0),
          items: b2.map(t => `${t.title} (${t.units || 1.0}u)`)
        });
      }
    }

    options.forEach(opt => {
      const card = document.createElement('div');
      card.className = 'poison-card';
      card.innerHTML = `
        <div class="poison-card-head">
          <span>${opt.label}</span>
          <span>${opt.units} Units</span>
        </div>
        <ul style="font-size: 13px; color: var(--text-muted); margin-left: 18px; margin-top: 6px;">
          ${opt.items.map(it => `<li>${it}</li>`).join('')}
        </ul>
      `;
      card.addEventListener('click', () => {
        // Adopt option into active contract
        opt.items.forEach(it => {
          state.activeTasks.push({
            id: `task-${Date.now()}-${Math.random().toString(36).substring(7)}`,
            title: it,
            units: 1.0,
            proof: 'evidence_check',
            done: false
          });
        });
        DOM.poisonModal.classList.remove('active');
        if (typeof renderContractTasks === 'function') renderContractTasks();
        if (window.DhritiAudio && typeof window.DhritiAudio.playBell === 'function') window.DhritiAudio.playBell();
      });
      DOM.poisonOptionsGrid.appendChild(card);
    });

    DOM.poisonModal.classList.add('active');
  }

  // --- Pomodoro Focus Engine ---
  function updateTimerDisplay() {
    const mins = Math.floor(state.pomodoro.remaining / 60);
    const secs = state.pomodoro.remaining % 60;
    const str = `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;

    if (DOM.focusBigTimer) DOM.focusBigTimer.textContent = str;
    if (DOM.miniTimerDisplay) DOM.miniTimerDisplay.textContent = str;
    const tilePomo = document.getElementById('tile-pomo-time');
    if (tilePomo) tilePomo.textContent = str;
    if (DOM.hudPomoClock) DOM.hudPomoClock.textContent = str;
    if (DOM.hudPomoPlay) {
      DOM.hudPomoPlay.innerHTML = state.pomodoro.isRunning
        ? `<svg width="10" height="10" viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="4" width="4" height="16"/><rect x="14" y="4" width="4" height="16"/></svg>`
        : `<svg width="10" height="10" viewBox="0 0 24 24" fill="currentColor"><polygon points="5 3 19 12 5 21 5 3"/></svg>`;
    }

    // Persistent Header Pomodoro Timer Pill update
    if (DOM.headerPomoTime) DOM.headerPomoTime.textContent = str;
    if (DOM.headerPomoPhase) DOM.headerPomoPhase.textContent = (state.pomodoro.phase === 'break') ? 'REST' : 'FOCUS';
    if (DOM.headerPomoPill) {
      if (state.pomodoro.isRunning) {
        DOM.headerPomoPill.classList.add('running');
        if (DOM.headerPomoPlayIcon) DOM.headerPomoPlayIcon.style.display = 'none';
        if (DOM.headerPomoPauseIcon) DOM.headerPomoPauseIcon.style.display = 'block';
      } else {
        DOM.headerPomoPill.classList.remove('running');
        if (DOM.headerPomoPlayIcon) DOM.headerPomoPlayIcon.style.display = 'block';
        if (DOM.headerPomoPauseIcon) DOM.headerPomoPauseIcon.style.display = 'none';
      }
    }
  }

  function togglePomodoro() {
    if (state.pomodoro.isRunning) {
      clearInterval(state.pomodoro.timerId);
      state.pomodoro.isRunning = false;
      DOM.btnFocusStart.textContent = state.pomodoro.phase === 'break' ? 'Resume Break' : 'Resume Focus';
      if (DOM.miniTimerPill) DOM.miniTimerPill.style.display = 'none';
      updateTimerDisplay(); // Immediately flip || icon back to ▶
    } else {
      const preset = state.pomodoro.presets[state.pomodoro.mode];
      const maxTime = state.pomodoro.phase === 'break' ? preset.break : preset.focus;
      const isStartingFresh = (state.pomodoro.remaining === maxTime);

      state.pomodoro.isRunning = true;
      DOM.btnFocusStart.textContent = state.pomodoro.phase === 'break' ? 'Pause Break' : 'Pause Focus';
      if (DOM.miniTimerPill) DOM.miniTimerPill.style.display = 'none';
      updateTimerDisplay(); // Immediately flip ▶ icon to ||

      // Ring Tibetan Singing Bowl tone when starting from scratch
      if (isStartingFresh && window.DhritiAudio) {
        window.DhritiAudio.playProceduralAlarm('singing_bowl');
      }

      state.pomodoro.timerId = setInterval(() => {
        if (state.pomodoro.remaining > 0) {
          state.pomodoro.remaining--;
          updateTimerDisplay();
        } else {
          // Timer finished! Ring Tibetan sound to signal end of period
          clearInterval(state.pomodoro.timerId);
          state.pomodoro.isRunning = false;
          if (DOM.miniTimerPill) DOM.miniTimerPill.style.display = 'none';

          if (window.DhritiAudio) {
            window.DhritiAudio.playProceduralAlarm('singing_bowl');
          }

          if (state.pomodoro.phase === 'focus') {
            // Focus period ended -> transition to Break
            state.pomodoro.phase = 'break';
            state.pomodoro.remaining = preset.break;
            DOM.btnFocusStart.textContent = 'Start Break';
          } else {
            // Break period ended -> transition back to Focus
            state.pomodoro.phase = 'focus';
            state.pomodoro.remaining = preset.focus;
            DOM.btnFocusStart.textContent = 'Start Focus';
          }
          updateTimerDisplay();
        }
      }, 1000);
    }
  }

  function resetPomodoro() {
    clearInterval(state.pomodoro.timerId);
    state.pomodoro.isRunning = false;
    DOM.btnFocusStart.textContent = 'Start Focus';
    if (DOM.miniTimerPill) DOM.miniTimerPill.style.display = 'none';
    state.pomodoro.phase = 'focus';
    const preset = state.pomodoro.presets[state.pomodoro.mode];
    state.pomodoro.remaining = preset.focus;
    updateTimerDisplay();

    // Ring Tibetan sound whenever timer resets or restarts from scratch
    if (window.DhritiAudio) {
      window.DhritiAudio.playProceduralAlarm('singing_bowl');
    }
  }

  // --- Life Alternatives Data Synchronization ---
  function getLifeAlternatives() {
    return state.lifeAlts || [];
  }

  // --- Parking Timeline View ---
  function renderParkingTimeline() {
    if (DOM.parkingCountBadge) {
      DOM.parkingCountBadge.textContent = `${state.parkingItems.length} Item${state.parkingItems.length === 1 ? '' : 's'}`;
    }
    if (DOM.tileParkingCount) {
      DOM.tileParkingCount.textContent = `${state.parkingItems.length} waiting`;
    }
    if (DOM.tileParkingLatest) {
      DOM.tileParkingLatest.textContent = state.parkingItems.length > 0
        ? state.parkingItems[0].text
        : 'Parking lot clear. Zero items waiting.';
    }

    if (!DOM.parkingTimelineContainer) return;
    DOM.parkingTimelineContainer.innerHTML = '';

    if (state.parkingItems.length === 0) {
      DOM.parkingTimelineContainer.innerHTML = `
        <div style="padding: 24px; text-align: center; color: var(--text-dim); font-style: italic;">
          No parked thoughts waiting. Use the field above to park a mid-session curiosity for cold review.
        </div>
      `;
      return;
    }

    state.parkingItems.forEach((item, idx) => {
      const card = document.createElement('div');
      card.className = 'task-item-row';
      card.innerHTML = `
        <div>
          <span class="task-name">${item.text}</span>
          <div style="font-size: 11px; color: var(--text-dim); margin-top: 3px;">Age: ${item.age_days} day(s) • Type: ${item.type}</div>
        </div>
        <div style="display: flex; gap: 8px;">
          <button class="btn-primary" style="padding: 6px 12px; font-size: 11px;" data-park-action="approve" data-index="${idx}">Approve to Contract</button>
          <button class="btn-sec" style="padding: 6px 12px; font-size: 11px;" data-park-action="drop" data-index="${idx}">Drop</button>
        </div>
      `;
      DOM.parkingTimelineContainer.appendChild(card);
    });

    DOM.parkingTimelineContainer.querySelectorAll('button[data-park-action]').forEach(btn => {
      btn.addEventListener('click', e => {
        const action = e.target.dataset.parkAction;
        const i = parseInt(e.target.dataset.index, 10);
        const item = state.parkingItems[i];
        if (action === 'approve' && item) {
          state.activeTasks.push({
            id: `task-${Date.now()}`,
            title: item.text,
            units: 1.0,
            proof: 'cold_approved',
            done: false
          });
          renderContractTasks();
        }
        if (item && item.id) {
          fetch('/parking/delete', {
            method: 'POST',
            headers: getAuthHeaders(),
            body: JSON.stringify({ id: item.id })
          }).catch(err => console.warn('Could not delete parked thought:', err));
        }
        state.parkingItems.splice(i, 1);
        renderParkingTimeline();
      });
    });
  }

  // --- Life Alternatives View (Surfaced exclusively via Thought Bubbles D-092) ---
  function renderLifeAlts() {
    if (DOM.tileMirrorCount) {
      DOM.tileMirrorCount.textContent = `${state.lifeAlts.length} offline item${state.lifeAlts.length === 1 ? '' : 's'}`;
    }
    if (!DOM.lifeAltList) return;
    DOM.lifeAltList.innerHTML = '';

    if (state.lifeAlts.length === 0) {
      const emptyCard = document.createElement('div');
      emptyCard.className = 'empty-state-card';
      emptyCard.style.cssText = 'padding: 24px; text-align: center; color: var(--text-muted); border: 1px dashed var(--border-color); border-radius: 8px; margin-bottom: 16px;';
      emptyCard.innerHTML = `
        <p style="font-size: 14px; font-weight: 500; color: var(--text-main);">No offline life alternatives declared yet.</p>
        <p style="font-size: 12px; margin-top: 6px;">Declare what you actually love doing offline (reading, walk, gym, music) using the input below.</p>
      `;
      DOM.lifeAltList.appendChild(emptyCard);
      return;
    }

    const shapes = ['shape-cloud', 'shape-oval', 'shape-rect'];
    state.lifeAlts.forEach((alt, idx) => {
      const chip = document.createElement('div');
      const shape = shapes[idx % shapes.length];
      chip.className = `bubble-alt-chip ${shape}`;
      chip.innerHTML = `
        <button type="button" class="chip-remove-btn" data-remove-life="${alt.id}" title="Remove alternative">✕</button>
        <div class="chip-quote">“${alt.label}”</div>
        <div class="chip-meta">${alt.duration ? alt.duration + 'm' : 'Offline'} • ${alt.category || 'Rest'}</div>
      `;
      chip.title = "Click to release this thought bubble across the screen";
      chip.addEventListener('click', (e) => {
        if (e.target.closest('.chip-remove-btn')) return;
        if (window.DhritiBubbles && typeof window.DhritiBubbles.spawnNow === 'function') {
          window.DhritiBubbles.spawnNow(alt.label);
        }
      });
      DOM.lifeAltList.appendChild(chip);
    });

    // Wire life alternative removal
    DOM.lifeAltList.querySelectorAll('[data-remove-life]').forEach(btn => {
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        const lid = btn.getAttribute('data-remove-life');
        state.lifeAlts = state.lifeAlts.filter(a => a.id !== lid);
        try { localStorage.setItem('dhriti_life_alts', JSON.stringify(state.lifeAlts)); } catch (err) {}
        if (window.DhritiBubbles && typeof window.DhritiBubbles.refreshFeed === 'function') {
          window.DhritiBubbles.refreshFeed();
        }
        renderLifeAlts();
      });
    });
  }

  // --- Dynamic Backlog View ---
  function renderBacklogTable() {
    if (DOM.backlogCountBadge) {
      DOM.backlogCountBadge.textContent = `${state.backlog.length} Item${state.backlog.length === 1 ? '' : 's'}`;
    }
    if (!DOM.backlogTableContainer) return;
    DOM.backlogTableContainer.innerHTML = '';

    if (state.backlog.length === 0) {
      const emptyRow = document.createElement('div');
      emptyRow.className = 'empty-state-card';
      emptyRow.style.cssText = 'padding: 24px; text-align: center; color: var(--text-muted); border: 1px dashed var(--border-color); border-radius: 8px;';
      emptyRow.innerHTML = `
        <p style="font-size: 14px; font-weight: 500; color: var(--text-main);">No backlog tasks queued.</p>
        <p style="font-size: 12px; margin-top: 6px;">Add real engineering tasks or DSA targets to populate your backlog.</p>
      `;
      DOM.backlogTableContainer.appendChild(emptyRow);
      return;
    }

    state.backlog.forEach((item, idx) => {
      const row = document.createElement('div');
      row.className = 'task-item-row';
      const safeTitle = escapeHtml(item.title);
      const safeTier = escapeHtml(item.tier || 'medium');
      const units = item.units !== undefined ? item.units : 1.0;
      row.innerHTML = `
        <span class="task-name">${safeTitle}</span>
        <div style="display: flex; align-items: center; gap: 8px;">
          <span class="task-units-badge">${units}u (${safeTier})</span>
          <button class="btn-primary" style="padding: 6px 12px; font-size: 11px;" data-backlog-add="${idx}" title="Promote to active targets for today">Add to Day</button>
          <button class="btn-remove-item" data-backlog-delete="${idx}" title="Delete task from backlog" style="background: transparent; border: 1px solid var(--border-color); color: var(--text-muted); cursor: pointer; font-size: 11px; padding: 5px 9px; border-radius: 4px; transition: all 0.15s ease;">✕</button>
        </div>
      `;
      DOM.backlogTableContainer.appendChild(row);
    });

    DOM.backlogTableContainer.querySelectorAll('button[data-backlog-add]').forEach(btn => {
      btn.addEventListener('click', e => {
        const i = parseInt(e.currentTarget.dataset.backlogAdd, 10);
        const item = state.backlog[i];
        if (!item) return;
        state.activeTasks.push({
          id: item.id || `task-${Date.now()}`,
          title: item.title,
          units: item.units !== undefined ? item.units : 1.0,
          proof: 'evidence_check',
          done: false
        });
        state.backlog.splice(i, 1);
        try { localStorage.setItem('dhriti_backlog', JSON.stringify(state.backlog)); } catch (_) {}
        renderContractTasks();
        renderBacklogTable();
        if (window.DhritiAudio && typeof window.DhritiAudio.playPebble === 'function') {
          window.DhritiAudio.playPebble(1.0);
        }
      });
    });

    DOM.backlogTableContainer.querySelectorAll('button[data-backlog-delete]').forEach(btn => {
      btn.addEventListener('click', e => {
        const i = parseInt(e.currentTarget.dataset.backlogDelete, 10);
        state.backlog.splice(i, 1);
        try { localStorage.setItem('dhriti_backlog', JSON.stringify(state.backlog)); } catch (_) {}
        renderBacklogTable();
        if (window.DhritiAudio && typeof window.DhritiAudio.playClick === 'function') {
          window.DhritiAudio.playClick(0.7);
        }
      });
    });
  }

  // --- Quotes Management in Settings ---
  function renderQuotesManager() {
    if (!DOM.quotesManagerList) return;
    DOM.quotesManagerList.innerHTML = '';

    if (!state.quotes || state.quotes.length === 0) {
      DOM.quotesManagerList.innerHTML = `
        <div style="padding: 16px; text-align: center; color: var(--text-dim); font-size: 13px;">
          No custom quotes added. Using default philosophical set.
        </div>
      `;
      return;
    }

    state.quotes.forEach((q, idx) => {
      const row = document.createElement('div');
      row.className = 'task-item-row';
      row.style.cssText = 'display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; padding: 10px 12px; margin-bottom: 8px; background: var(--bg-card); border: 1px solid var(--border-color); border-radius: 6px;';
      row.innerHTML = `
        <div style="flex: 1;">
          <div style="font-size: 13px; color: var(--text-main); font-style: italic;">"${escapeHtml(q.text)}"</div>
          <div style="font-size: 11px; color: var(--accent-light); margin-top: 4px;">— ${escapeHtml(q.author || 'Anonymous')}</div>
        </div>
        <button class="btn-remove-item" data-quote-delete="${idx}" title="Remove quote" style="background: transparent; border: 1px solid var(--border-color); color: var(--text-muted); cursor: pointer; font-size: 11px; padding: 4px 8px; border-radius: 4px;">✕</button>
      `;
      DOM.quotesManagerList.appendChild(row);
    });

    DOM.quotesManagerList.querySelectorAll('button[data-quote-delete]').forEach(btn => {
      btn.addEventListener('click', e => {
        const i = parseInt(e.currentTarget.dataset.quoteDelete, 10);
        state.quotes.splice(i, 1);
        if (state.quotes.length === 0) {
          state.quotes = [...DEFAULT_QUOTES];
        }
        try { localStorage.setItem('dhriti_quotes', JSON.stringify(state.quotes)); } catch (_) {}
        renderQuotesManager();
        cycleQuote();
        if (window.DhritiAudio && typeof window.DhritiAudio.playClick === 'function') {
          window.DhritiAudio.playClick(0.7);
        }
      });
    });
  }

  // --- Prompt Inspection / Guard Governor ---
  function evaluatePromptAlignment() {
    const promptText = DOM.guardTestPrompt.value.trim();
    if (!promptText) return;

    const topicWords = ['dhriti', 'tactile', 'dashboard', 'architecture', 'token', 'sqlite', 'chime', 'bridge'];
    const promptTokens = promptText.toLowerCase().split(/\W+/);
    const overlap = promptTokens.filter(t => topicWords.includes(t));

    DOM.guardVerdictBox.style.display = 'block';
    if (overlap.length >= 1) {
      DOM.guardVerdictBox.innerHTML = `
        <div class="capsule-box" style="border-color: var(--accent-emerald);">
          <div class="capsule-key" style="color: var(--accent-emerald);">Verdict: On-Topic (Aligned)</div>
          <div class="capsule-value">Matching topic stems: [${overlap.join(', ')}]. Prompt accepted silently.</div>
        </div>
      `;
    } else {
      DOM.guardVerdictBox.innerHTML = `
        <div class="capsule-box" style="border-color: var(--accent-amber);">
          <div class="capsule-key" style="color: var(--accent-amber);">Verdict: Divergent (Topic Drift)</div>
          <div class="capsule-value">No shared stems with active contract topic. In strict session, turn is held for cold review.</div>
        </div>
      `;
    }
  }

  // --- Honest Stats View (L-2: 7-Day Daemon Active Time Distribution) ---
  async function renderStreakRibbon() {
    if (!DOM.streakRibbon) return;
    DOM.streakRibbon.innerHTML = '';

    let todayHours = 0;
    try {
      const resp = await fetch('/history');
      if (resp.ok) {
        const hist = await resp.json();
        const sessions = hist.sessions || [];
        const todayIso = new Date().toISOString().slice(0, 10);
        const todaySessions = sessions.filter(s => (s.day === todayIso || (s.ended_at && s.ended_at.startsWith(todayIso))));
        const totalMinutes = todaySessions.reduce((acc, s) => acc + (s.duration_min || 0), 0);
        todayHours = Math.round((totalMinutes / 60) * 10) / 10;
      }
    } catch (e) {
      console.warn('Failed to fetch history for streak ribbon:', e);
    }

    const hasData = todayHours > 0;
    const weekData = [
      { day: 'Mon', hours: 0, label: '0h', active: false },
      { day: 'Tue', hours: 0, label: '0h', active: false },
      { day: 'Wed', hours: 0, label: '0h', active: false },
      { day: 'Thu', hours: 0, label: '0h', active: false },
      { day: 'Fri', hours: 0, label: '0h', active: false },
      { day: 'Sat', hours: 0, label: '0h', active: false },
      { day: 'Today', hours: todayHours, label: hasData ? `${todayHours}h` : 'Fresh start (0.0h)', active: hasData, isToday: true }
    ];

    const maxHours = Math.max(4.0, todayHours);

    weekData.forEach(item => {
      const col = document.createElement('div');
      col.className = `daemon-bar-col ${item.active ? 'active' : 'inactive'} ${item.isToday ? 'today' : ''}`;
      const fillPct = item.hours > 0 ? Math.min(100, Math.round((item.hours / maxHours) * 100)) : 4;
      col.innerHTML = `
        <span class="daemon-bar-time">${item.label}</span>
        <div class="daemon-bar-track">
          <div class="daemon-bar-fill" style="height: ${fillPct}%;"></div>
        </div>
        <span class="daemon-bar-label">${item.day}</span>
      `;
      DOM.streakRibbon.appendChild(col);
    });
  }

  // --- Audit Ledger View ---
  async function renderLedgerTable() {
    if (!DOM.ledgerContainer) return;
    DOM.ledgerContainer.innerHTML = '';
    try {
      const resp = await fetch('/ledger/recent?limit=50');
      if (resp.ok) {
        const data = await resp.json();
        const events = data.events || [];
        if (events.length === 0) {
          DOM.ledgerContainer.innerHTML = '<div style="padding: 24px; text-align: center; color: var(--text-dim); font-size: 13px;">Audit ledger is empty for today. No events recorded yet.</div>';
          return;
        }
        events.forEach(ev => {
          const row = document.createElement('div');
          row.className = 'task-item-row';
          const ts = (ev.occurred_at_utc || '').slice(11, 19) || 'Just now';
          const hashSnippet = (ev.row_hash || ev.prev_hash || 'verified').slice(0, 16) + '...';
          row.innerHTML = `
            <div>
              <span class="task-name">${ev.event_type}</span>
              <div style="font-size: 11px; color: var(--text-dim); margin-top: 2px;">Seq: ${ev.seq || '-'} | Time: ${ts} UTC</div>
            </div>
            <span class="card-badge info">${hashSnippet}</span>
          `;
          DOM.ledgerContainer.appendChild(row);
        });
        return;
      }
    } catch (e) {
      console.warn('Failed to fetch ledger:', e);
    }
    DOM.ledgerContainer.innerHTML = '<div style="padding: 24px; text-align: center; color: var(--text-dim); font-size: 13px;">Audit ledger empty or offline.</div>';
  }

  // --- Topics & Co-occurrence View ---
  async function renderTopicsView() {
    let topics = [];
    try {
      const resp = await fetch('/topic/day');
      if (resp.ok) {
        const data = await resp.json();
        topics = data.topics || [];
      }
    } catch (e) {
      console.warn('Could not fetch topic/day:', e);
    }

    if (topics.length === 0 && state.topicTime.length > 0) {
      topics = state.topicTime.map(t => ({ name: t.domain || t.name, minutes: t.duration_min || 0 }));
    }

    if (DOM.topicsBreakdownContainer) {
      if (topics.length === 0) {
        DOM.topicsBreakdownContainer.innerHTML = `
          <div style="padding: 24px; text-align: center; color: var(--text-dim); font-size: 13px;">
            No topic segments recorded yet today. Active work during focus sessions will populate topic distribution.
          </div>
        `;
      } else {
        DOM.topicsBreakdownContainer.innerHTML = topics.map(t => `
          <div class="metric-row"><span class="metric-label">${escapeHtml(t.name || t.domain)}</span><span class="metric-val">${t.minutes || 0}m</span></div>
        `).join('');
      }
    }

    if (DOM.coOccurrenceContainer) {
      if (topics.length === 0) {
        DOM.coOccurrenceContainer.innerHTML = `
          <div style="padding: 16px; text-align: center; color: var(--text-dim); font-size: 12px;">
            No co-occurrence clusters recorded yet.
          </div>
        `;
      } else {
        DOM.coOccurrenceContainer.innerHTML = `
          <div style="display: flex; gap: 8px; flex-wrap: wrap;">
            ${topics.slice(0, 6).map(t => `<span class="author-chip">${escapeHtml(t.name || t.domain)}</span>`).join('')}
          </div>
        `;
      }
    }
  }

  // --- Local Artwork & Image Studio Engine ---

  function wireSettingsTabs() {
    if (!DOM.settingsTabs) return;
    DOM.settingsTabs.forEach(tabBtn => {
      tabBtn.addEventListener('click', () => {
        DOM.settingsTabs.forEach(b => b.classList.remove('active'));
        DOM.tabPanes.forEach(p => p.classList.remove('active'));
        tabBtn.classList.add('active');
        const targetId = tabBtn.dataset.tab;
        const targetPane = document.getElementById(targetId);
        if (targetPane) targetPane.classList.add('active');
        if (targetId === 'tab-quotes') {
          renderQuotesManager();
        }
      });
    });
  }

  // --- Curated Artwork Sets & Collections Architecture ---
  function getInitialArtSets() {
    let saved = null;
    try {
      saved = JSON.parse(localStorage.getItem('dhriti_art_sets'));
    } catch (e) {}

    if (saved && Array.isArray(saved) && saved.length > 0) {
      return saved;
    }

    const defaultSet = {
      id: 'set-curated-museum',
      name: 'Curated Museum Masterpieces',
      isDefault: true,
      images: [...DEFAULT_ARTWORKS]
    };

    let localSaved = [];
    try {
      localSaved = JSON.parse(localStorage.getItem('dhriti_local_gallery') || '[]');
    } catch (e) {}

    const sets = [defaultSet];
    if (localSaved.length > 0) {
      sets.push({
        id: 'set-local-uploads',
        name: 'My Local Uploads',
        isDefault: false,
        images: localSaved
      });
    }

    try {
      localStorage.setItem('dhriti_art_sets', JSON.stringify(sets));
    } catch (e) {}
    return sets;
  }

  function saveArtSets() {
    try {
      localStorage.setItem('dhriti_art_sets', JSON.stringify(state.artSets));
      localStorage.setItem('dhriti_active_set_id', state.activeSetId);
      localStorage.setItem('dhriti_active_art', state.activeArtId);
      const allLocal = [];
      state.artSets.forEach(s => {
        if (!s.isDefault) allLocal.push(...s.images);
      });
      localStorage.setItem('dhriti_local_gallery', JSON.stringify(allLocal));
    } catch (e) {}
  }

  async function loadGallery() {
    state.artSets = getInitialArtSets();

    let serverImages = [];
    let isServer = false;
    try {
      const resp = await fetch('/api/gallery/images');
      if (resp.ok) {
        const data = await resp.json();
        serverImages = data.images || [];
        isServer = true;
      }
    } catch (e) {}

    if (isServer) {
      if (DOM.galleryServerStatus) {
        DOM.galleryServerStatus.classList.remove('offline');
        if (DOM.galleryStatusText) DOM.galleryStatusText.textContent = 'Local Server Permanent Storage';
      }
      state.localArtworks = serverImages;
      if (serverImages.length > 0) {
        let localSet = state.artSets.find(s => s.id === 'set-local-uploads');
        if (!localSet) {
          localSet = { id: 'set-local-uploads', name: 'My Local Uploads', isDefault: false, images: [] };
          state.artSets.push(localSet);
        }
        serverImages.forEach(img => {
          if (!localSet.images.some(i => i.filename === img.filename)) {
            localSet.images.push(img);
          }
        });
        saveArtSets();
      }
    } else {
      if (DOM.galleryServerStatus) {
        DOM.galleryServerStatus.classList.add('offline');
        if (DOM.galleryStatusText) DOM.galleryStatusText.textContent = 'Browser Storage (Offline/Static)';
      }
    }

    renderArtSets();
    applyActiveArtwork();
  }

  function renderArtSets() {
    if (!DOM.artSetsGrid) return;
    DOM.artSetsGrid.innerHTML = '';

    const count = state.artSets.length;
    if (DOM.artSetsCountPill) {
      DOM.artSetsCountPill.textContent = `${count} collection${count === 1 ? '' : 's'}`;
    }

    const activeSet = state.artSets.find(s => s.id === state.activeSetId) || state.artSets[0];
    if (DOM.galleryActiveSetLabel && activeSet) {
      DOM.galleryActiveSetLabel.textContent = `Active Set: ${activeSet.name}`;
    }

    state.artSets.forEach(set => {
      const card = document.createElement('div');
      const isActive = (state.activeSetId === set.id);
      card.className = `art-set-card ${isActive ? 'active' : ''} ${set.isDefault ? 'default' : ''}`;

      const img1 = set.images[0];
      const img2 = set.images[1];
      const img3 = set.images[2];

      card.innerHTML = `
        <div class="art-stack-container" title="Click to view artworks inside ${set.name}">
          ${img3 ? `<div class="art-stack-back layer-3" style="background-image: url('${img3.url}')"></div>` : ''}
          ${img2 ? `<div class="art-stack-back layer-2" style="background-image: url('${img2.url}')"></div>` : ''}
          ${img1 ? `<div class="art-stack-front" style="background-image: url('${img1.url}')"></div>` : '<div class="art-stack-front empty-stack">Empty Collection</div>'}
        </div>
        <div class="art-set-info">
          <div class="art-set-title-row">
            <span class="art-set-name">${set.name}</span>
            ${set.isDefault ? '<span class="set-badge default">Default Set</span>' : ''}
            ${isActive ? '<span class="set-badge active">Active Set</span>' : ''}
          </div>
          <div class="set-meta-row">
            <span class="set-count-pill">${set.images.length} artwork${set.images.length === 1 ? '' : 's'}</span>
          </div>
          <div class="art-set-actions" style="display: flex; gap: 6px; flex-wrap: wrap;">
            <button type="button" class="btn-sec btn-sm btn-add-to-set" title="Add photos to this collection">＋ Add Photos</button>
            <button type="button" class="btn-sec btn-sm btn-open-set" title="View, delete or choose photos inside">Manage Photos</button>
            <button type="button" class="btn-primary btn-sm btn-use-set">${isActive ? 'In Use' : 'Use Set'}</button>
            ${!set.isDefault ? `<button type="button" class="btn-sec btn-sm btn-del-set" style="color: var(--accent-rose);" title="Delete set">Delete Set</button>` : ''}
          </div>
        </div>
      `;

      card.querySelector('.art-stack-container').addEventListener('click', () => openSetInspector(set.id));
      card.querySelector('.btn-open-set').addEventListener('click', () => openSetInspector(set.id));
      card.querySelector('.btn-use-set').addEventListener('click', () => activateSet(set.id));
      const addBtn = card.querySelector('.btn-add-to-set');
      if (addBtn) {
        addBtn.addEventListener('click', (e) => {
          e.stopPropagation();
          state.inspectedSetId = set.id;
          promptAddPhotosToCurrentSet();
        });
      }
      const delBtn = card.querySelector('.btn-del-set');
      if (delBtn) {
        delBtn.addEventListener('click', (e) => {
          e.stopPropagation();
          deleteSet(set.id);
        });
      }

      DOM.artSetsGrid.appendChild(card);
    });
  }

  function promptAddPhotosToCurrentSet() {
    state.preferredUploadSetId = state.inspectedSetId;
    if (DOM.localArtFileInput) {
      DOM.localArtFileInput.click();
    }
  }

  function openSetInspector(setId) {
    const set = state.artSets.find(s => s.id === setId);
    if (!set) return;
    state.inspectedSetId = setId;

    if (DOM.setInspectorTitle) DOM.setInspectorTitle.textContent = set.name;
    if (DOM.setInspectorCount) DOM.setInspectorCount.textContent = `${set.images.length} artwork${set.images.length === 1 ? '' : 's'}`;

    if (DOM.btnInspectorDeleteSet) {
      DOM.btnInspectorDeleteSet.style.display = set.isDefault ? 'none' : 'inline-flex';
    }

    renderSetInspectorGrid(set);
    if (DOM.setInspectorOverlay) DOM.setInspectorOverlay.style.display = 'flex';
  }

  function renderSetInspectorGrid(set) {
    if (!DOM.setInspectorGrid) return;
    DOM.setInspectorGrid.innerHTML = '';

    // Always provide an inline "＋ Add Photos" card at the beginning of the collection
    const addCard = document.createElement('div');
    addCard.className = 'set-img-card set-add-photo-card';
    addCard.setAttribute('role', 'button');
    addCard.setAttribute('tabindex', '0');
    addCard.title = `Add new photos directly to ${set.name}`;
    addCard.innerHTML = `
      <div class="set-add-photo-inner">
        <div class="set-add-photo-icon-wrap">
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
            <line x1="12" y1="5" x2="12" y2="19"></line>
            <line x1="5" y1="12" x2="19" y2="12"></line>
          </svg>
        </div>
        <div class="set-add-photo-label arvo-bold">Add Photos</div>
        <div class="set-add-photo-sub">Upload into collection</div>
      </div>
    `;
    addCard.addEventListener('click', () => {
      promptAddPhotosToCurrentSet();
    });
    DOM.setInspectorGrid.appendChild(addCard);

    if (set.images.length === 0) {
      const emptyNotice = document.createElement('div');
      emptyNotice.className = 'gallery-empty-state';
      emptyNotice.style.cssText = 'grid-column: 2 / -1; padding: 48px 24px; text-align: center;';
      emptyNotice.innerHTML = `
        <div style="font-size: 32px; margin-bottom: 12px; opacity: 0.7;">🖼️</div>
        <div class="arvo-bold" style="font-size: 15px; color: var(--text-main); margin-bottom: 6px;">This collection has no artworks yet</div>
        <p style="margin-bottom: 18px; color: var(--text-muted); font-size: 13px;">Click "Add Photos" above or on the card to upload your images.</p>
      `;
      DOM.setInspectorGrid.appendChild(emptyNotice);
      return;
    }

    set.images.forEach(img => {
      const card = document.createElement('div');
      const isActive = (state.activeArtId === img.id);
      card.className = `set-img-card ${isActive ? 'active' : ''}`;

      card.innerHTML = `
        <div class="set-img-thumb-wrap">
          <img class="set-img-thumb" src="${img.url}" alt="${img.title}" loading="lazy">
          <div class="set-img-overlay-top">
            ${isActive ? '<span class="set-img-badge active">Active Wallpaper</span>' : '<span></span>'}
            <button type="button" class="set-img-quick-del-btn" title="Delete image from collection" aria-label="Delete image">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                <polyline points="3 6 5 6 21 6"></polyline>
                <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path>
              </svg>
            </button>
          </div>
        </div>
        <div class="set-img-body">
          <div class="set-img-title" title="${img.title}">${img.title}</div>
          <div class="set-img-actions">
            <button type="button" class="btn-sec btn-sm btn-use-img ${isActive ? 'btn-active-art' : ''}" title="Use as active wallpaper">
              ${isActive ? '✓ In Use' : 'Use Art'}
            </button>
            <button type="button" class="btn-sec btn-sm btn-del-img btn-danger-soft" title="Delete picture from collection">
              Delete
            </button>
          </div>
        </div>
      `;

      card.querySelector('.btn-use-img').addEventListener('click', (e) => {
        e.stopPropagation();
        state.activeSetId = set.id;
        setActiveArtwork(img);
        renderSetInspectorGrid(set);
        renderArtSets();
        DhritiToast.success(`Wallpaper set to "${img.title}".`);
      });

      const quickDel = card.querySelector('.set-img-quick-del-btn');
      if (quickDel) {
        quickDel.addEventListener('click', (e) => {
          e.stopPropagation();
          deleteImageFromSet(set.id, img.id);
        });
      }

      const delBtn = card.querySelector('.btn-del-img');
      if (delBtn) {
        delBtn.addEventListener('click', (e) => {
          e.stopPropagation();
          deleteImageFromSet(set.id, img.id);
        });
      }

      DOM.setInspectorGrid.appendChild(card);
    });
  }

  async function deleteImageFromSet(setId, imgId) {
    const set = state.artSets.find(s => s.id === setId);
    if (!set) return;
    const img = set.images.find(i => i.id === imgId);
    if (!img) return;

    if (img.filename) {
      try {
        await fetch('/api/gallery/delete', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ filename: img.filename })
        });
      } catch (e) {}
    }

    set.images = set.images.filter(i => i.id !== imgId);
    saveArtSets();

    if (state.activeArtId === imgId) {
      const fallbackImg = set.images[0] || (state.artSets[0] && state.artSets[0].images[0]) || DEFAULT_ARTWORKS[0];
      setActiveArtwork(fallbackImg);
    }

    if (DOM.setInspectorCount) DOM.setInspectorCount.textContent = `${set.images.length} artwork${set.images.length === 1 ? '' : 's'}`;
    renderSetInspectorGrid(set);
    renderArtSets();
    DhritiToast.success(`Deleted "${img.title}".`);
    if (window.DhritiAudio) window.DhritiAudio.playChime(3, 0.25);
  }

  function deleteSet(setId) {
    const set = state.artSets.find(s => s.id === setId);
    if (!set || set.isDefault) {
      DhritiToast.warn('Default curated collections cannot be deleted.');
      return;
    }

    const setName = set.name;
    set.images.forEach(img => {
      if (img.filename) {
        try {
          fetch('/api/gallery/delete', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ filename: img.filename })
          });
        } catch (e) {}
      }
    });

    state.artSets = state.artSets.filter(s => s.id !== setId);
    if (state.activeSetId === setId) {
      state.activeSetId = state.artSets[0].id;
      setActiveArtwork(state.artSets[0].images[0] || DEFAULT_ARTWORKS[0]);
    }

    if (state.inspectedSetId === setId) {
      if (DOM.setInspectorOverlay) DOM.setInspectorOverlay.style.display = 'none';
      state.inspectedSetId = null;
    }

    saveArtSets();
    renderArtSets();
    DhritiToast.success(`Deleted collection "${setName}".`);
    if (window.DhritiAudio) window.DhritiAudio.playChime(3, 0.25);
  }

  function activateSet(setId) {
    const set = state.artSets.find(s => s.id === setId);
    if (!set) return;
    state.activeSetId = setId;
    localStorage.setItem('dhriti_active_set_id', setId);

    if (set.images.length > 0) {
      setActiveArtwork(set.images[0]);
    }
    renderArtSets();
    DhritiToast.success(`Active collection: ${set.name}`);
    if (window.DhritiAudio) window.DhritiAudio.playChime(5, 0.35);
  }

  function setActiveArtwork(art) {
    if (!art || !art.url) return;
    state.activeArtId = art.id;
    localStorage.setItem('dhriti_active_art', art.id);

    document.documentElement.style.setProperty('--bg-image', `url('${art.url}')`);
    if (document.body) document.body.style.setProperty('--bg-image', `url('${art.url}')`);
    if (DOM.paintingUnderlay) {
      DOM.paintingUnderlay.style.backgroundImage = `url('${art.url}')`;
    }

    renderArtSets();
    if (state.inspectedSetId) {
      const inspected = state.artSets.find(s => s.id === state.inspectedSetId);
      if (inspected) renderSetInspectorGrid(inspected);
    }
    if (window.DhritiAudio) window.DhritiAudio.playChime(4, 0.28);
  }

  function applyActiveArtwork() {
    const activeSet = state.artSets.find(s => s.id === state.activeSetId) || state.artSets[0];
    let found = null;
    if (activeSet && activeSet.images) {
      found = activeSet.images.find(a => a.id === state.activeArtId);
      if (!found) found = activeSet.images[0];
    }
    if (!found) {
      found = DEFAULT_ARTWORKS[0];
    }
    if (found && found.url) {
      document.documentElement.style.setProperty('--bg-image', `url('${found.url}')`);
      if (document.body) document.body.style.setProperty('--bg-image', `url('${found.url}')`);
      if (DOM.paintingUnderlay) {
        DOM.paintingUnderlay.style.backgroundImage = `url('${found.url}')`;
      }
    }
  }

  function handleBatchImageUpload(files) {
    if (!files || files.length === 0) return;
    const validFiles = Array.from(files).filter(f => f.type.startsWith('image/'));
    if (validFiles.length === 0) {
      DhritiToast.warn('Please select valid image files (JPEG, PNG, WEBP, GIF, SVG).');
      return;
    }

    state.pendingUploadFiles = validFiles;

    if (DOM.uploadSetFilesCount) {
      DOM.uploadSetFilesCount.textContent = `${validFiles.length} image${validFiles.length === 1 ? '' : 's'} selected to upload.`;
    }

    const preferredId = state.preferredUploadSetId || state.inspectedSetId || state.activeSetId;

    if (DOM.uploadTargetSetSelect) {
      DOM.uploadTargetSetSelect.innerHTML = '';
      state.artSets.forEach(s => {
        const opt = document.createElement('option');
        opt.value = s.id;
        opt.textContent = `${s.name} (${s.images.length} images)`;
        if (s.id === preferredId) opt.selected = true;
        DOM.uploadTargetSetSelect.appendChild(opt);
      });
      const newOpt = document.createElement('option');
      newOpt.value = '__new__';
      newOpt.textContent = '＋ Create a New Set...';
      if (!preferredId) newOpt.selected = true;
      DOM.uploadTargetSetSelect.appendChild(newOpt);
    }

    if (DOM.groupNewSetName) {
      DOM.groupNewSetName.style.display = (DOM.uploadTargetSetSelect && DOM.uploadTargetSetSelect.value === '__new__') ? 'block' : 'none';
    }
    if (DOM.inputNewSetName) DOM.inputNewSetName.value = '';

    if (DOM.uploadSetModalOverlay) DOM.uploadSetModalOverlay.style.display = 'flex';
  }

  async function confirmUploadIntoSet() {
    const files = state.pendingUploadFiles || [];

    let targetSetId = DOM.uploadTargetSetSelect ? DOM.uploadTargetSetSelect.value : '__new__';
    let targetSet = null;

    if (targetSetId === '__new__') {
      const newName = (DOM.inputNewSetName && DOM.inputNewSetName.value.trim()) || `Custom Collection ${state.artSets.length + 1}`;
      targetSet = {
        id: `set-${Date.now()}`,
        name: newName,
        isDefault: false,
        images: []
      };
      state.artSets.push(targetSet);
      targetSetId = targetSet.id;
    } else {
      targetSet = state.artSets.find(s => s.id === targetSetId);
    }

    if (!targetSet) return;

    if (DOM.uploadSetModalOverlay) DOM.uploadSetModalOverlay.style.display = 'none';

    // If no files (e.g. creating an empty collection via "＋ New Collection")
    if (files.length === 0) {
      saveArtSets();
      renderArtSets();
      openSetInspector(targetSet.id);
      DhritiToast.success(`Collection "${targetSet.name}" created. You can now add photos!`);
      if (window.DhritiAudio) window.DhritiAudio.playChime(5, 0.35);
      return;
    }

    if (DOM.uploadProgressWrap) DOM.uploadProgressWrap.style.display = 'block';

    let processed = 0;
    const total = files.length;

    for (const file of files) {
      if (DOM.uploadProgressText) {
        DOM.uploadProgressText.textContent = `Saving ${file.name} to "${targetSet.name}" (${processed + 1}/${total})...`;
      }
      if (DOM.uploadProgressFill) {
        DOM.uploadProgressFill.style.width = `${Math.round(((processed + 0.3) / total) * 100)}%`;
      }

      const dataUrl = await readFileAsDataURL(file);
      let uploadedImage = null;

      try {
        const resp = await fetch('/api/gallery/upload', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            filename: file.name,
            title: file.name.replace(/\.[^/.]+$/, '').replace(/[_\-]/g, ' '),
            data: dataUrl
          })
        });
        if (resp.ok) {
          const resData = await resp.json();
          if (resData.ok && resData.image) {
            uploadedImage = resData.image;
          }
        }
      } catch (e) {}

      if (!uploadedImage) {
        uploadedImage = {
          id: `local-${Date.now()}-${Math.random().toString(36).substr(2, 5)}`,
          title: file.name.replace(/\.[^/.]+$/, '').replace(/[_\-]/g, ' '),
          filename: file.name,
          url: dataUrl,
          size: file.size
        };
      }

      if (!targetSet.images.some(img => img.filename === uploadedImage.filename && img.id === uploadedImage.id)) {
        targetSet.images.unshift(uploadedImage);
      }

      processed++;
      if (DOM.uploadProgressFill) {
        DOM.uploadProgressFill.style.width = `${Math.round((processed / total) * 100)}%`;
      }
    }

    state.activeSetId = targetSet.id;
    if (targetSet.images.length > 0) {
      setActiveArtwork(targetSet.images[0]);
    }

    saveArtSets();

    setTimeout(() => {
      if (DOM.uploadProgressWrap) DOM.uploadProgressWrap.style.display = 'none';
      if (DOM.uploadProgressFill) DOM.uploadProgressFill.style.width = '0%';
    }, 1200);

    renderArtSets();
    if (state.inspectedSetId === targetSet.id) {
      renderSetInspectorGrid(targetSet);
      if (DOM.setInspectorCount) DOM.setInspectorCount.textContent = `${targetSet.images.length} artwork${targetSet.images.length === 1 ? '' : 's'}`;
    }
    DhritiToast.success(`Added ${processed} image${processed === 1 ? '' : 's'} to "${targetSet.name}".`);
    if (window.DhritiAudio) window.DhritiAudio.playChime(6, 0.45);
  }

  function readFileAsDataURL(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = reject;
      reader.readAsDataURL(file);
    });
  }

  function wireGalleryStudio() {
    if (DOM.btnBrowseImages && DOM.localArtFileInput) {
      DOM.btnBrowseImages.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        DOM.localArtFileInput.click();
      });
    }

    if (DOM.artUploadDropzone) {
      DOM.artUploadDropzone.addEventListener('click', (e) => {
        if (e.target !== DOM.btnBrowseImages && DOM.localArtFileInput) {
          DOM.localArtFileInput.click();
        }
      });

      const dropzone = DOM.artUploadDropzone;
      ['dragenter', 'dragover'].forEach(eventName => {
        dropzone.addEventListener(eventName, e => {
          e.preventDefault();
          e.stopPropagation();
          dropzone.classList.add('drag-active');
        });
      });

      ['dragleave', 'drop'].forEach(eventName => {
        dropzone.addEventListener(eventName, e => {
          e.preventDefault();
          e.stopPropagation();
          dropzone.classList.remove('drag-active');
        });
      });

      dropzone.addEventListener('drop', e => {
        const dt = e.dataTransfer;
        if (dt && dt.files && dt.files.length > 0) {
          handleBatchImageUpload(dt.files);
        }
      });
    }

    if (DOM.localArtFileInput) {
      DOM.localArtFileInput.addEventListener('change', e => {
        handleBatchImageUpload(e.target.files);
        DOM.localArtFileInput.value = '';
      });
    }

    if (DOM.btnRefreshGallery) {
      DOM.btnRefreshGallery.addEventListener('click', loadGallery);
    }

    if (DOM.checkCycleUserUploads) {
      DOM.checkCycleUserUploads.checked = state.cycleUserUploads;
      DOM.checkCycleUserUploads.addEventListener('change', e => {
        state.cycleUserUploads = e.target.checked;
        localStorage.setItem('dhriti_cycle_user_uploads', e.target.checked);
      });
    }

    if (DOM.uploadTargetSetSelect) {
      DOM.uploadTargetSetSelect.addEventListener('change', (e) => {
        if (DOM.groupNewSetName) {
          DOM.groupNewSetName.style.display = e.target.value === '__new__' ? 'block' : 'none';
        }
      });
    }

    if (DOM.btnConfirmUploadSet) {
      DOM.btnConfirmUploadSet.addEventListener('click', confirmUploadIntoSet);
    }

    if (DOM.btnCancelUploadSet) {
      DOM.btnCancelUploadSet.addEventListener('click', () => {
        if (DOM.uploadSetModalOverlay) DOM.uploadSetModalOverlay.style.display = 'none';
        state.pendingUploadFiles = [];
      });
    }

    if (DOM.btnCloseUploadSetModal) {
      DOM.btnCloseUploadSetModal.addEventListener('click', () => {
        if (DOM.uploadSetModalOverlay) DOM.uploadSetModalOverlay.style.display = 'none';
        state.pendingUploadFiles = [];
      });
    }

    if (DOM.btnCloseInspector) {
      DOM.btnCloseInspector.addEventListener('click', () => {
        if (DOM.setInspectorOverlay) DOM.setInspectorOverlay.style.display = 'none';
        state.inspectedSetId = null;
      });
    }

    if (DOM.btnUseInspectedSet) {
      DOM.btnUseInspectedSet.addEventListener('click', () => {
        if (state.inspectedSetId) {
          activateSet(state.inspectedSetId);
          if (DOM.setInspectorOverlay) DOM.setInspectorOverlay.style.display = 'none';
          state.inspectedSetId = null;
        }
      });
    }

    if (DOM.btnInspectorAddPhotos) {
      DOM.btnInspectorAddPhotos.addEventListener('click', () => {
        promptAddPhotosToCurrentSet();
      });
    }

    if (DOM.btnInspectorDeleteSet) {
      DOM.btnInspectorDeleteSet.addEventListener('click', () => {
        if (state.inspectedSetId) {
          deleteSet(state.inspectedSetId);
        }
      });
    }

    if (DOM.btnCreateNewSet) {
      DOM.btnCreateNewSet.addEventListener('click', () => {
        state.pendingUploadFiles = [];
        state.preferredUploadSetId = null;
        if (DOM.uploadSetFilesCount) {
          DOM.uploadSetFilesCount.textContent = 'Create a new collection. You can add photos now or later.';
        }
        if (DOM.uploadTargetSetSelect) {
          DOM.uploadTargetSetSelect.innerHTML = '';
          state.artSets.forEach(s => {
            const opt = document.createElement('option');
            opt.value = s.id;
            opt.textContent = `${s.name} (${s.images.length} images)`;
            DOM.uploadTargetSetSelect.appendChild(opt);
          });
          const newOpt = document.createElement('option');
          newOpt.value = '__new__';
          newOpt.textContent = '＋ Create a New Set...';
          newOpt.selected = true;
          DOM.uploadTargetSetSelect.appendChild(newOpt);
        }
        if (DOM.groupNewSetName) DOM.groupNewSetName.style.display = 'block';
        if (DOM.inputNewSetName) {
          DOM.inputNewSetName.value = '';
          DOM.inputNewSetName.placeholder = 'e.g. Zen Focus, Cyberpunk, Studio Ghibli...';
          setTimeout(() => DOM.inputNewSetName.focus(), 80);
        }
        if (DOM.uploadSetModalOverlay) DOM.uploadSetModalOverlay.style.display = 'flex';
      });
    }

    if (DOM.btnAddArt && DOM.customArtUrl) {
      DOM.btnAddArt.addEventListener('click', () => {
        const url = DOM.customArtUrl.value.trim();
        if (!url) return;
        const customItem = {
          id: `url-${Date.now()}`,
          title: 'Custom Web Image',
          filename: 'web_image.jpg',
          url: url,
          size: 0
        };
        let targetSet = state.artSets.find(s => s.id === state.activeSetId);
        if (!targetSet || targetSet.isDefault) {
          targetSet = state.artSets.find(s => s.id === 'set-local-uploads');
          if (!targetSet) {
            targetSet = { id: 'set-local-uploads', name: 'My Local Uploads', isDefault: false, images: [] };
            state.artSets.push(targetSet);
          }
        }
        targetSet.images.unshift(customItem);
        saveArtSets();
        renderArtSets();
        setActiveArtwork(customItem);
        DOM.customArtUrl.value = '';
      });
    }
  }

  // --- Artwork & Quote Rotation ---
  function cycleArtwork() {
    const activeSet = state.artSets.find(s => s.id === state.activeSetId) || state.artSets[0];
    const pool = (activeSet && activeSet.images && activeSet.images.length > 0) ? activeSet.images : DEFAULT_ARTWORKS;
    state.currentArtIndex = (state.currentArtIndex + 1) % pool.length;
    setActiveArtwork(pool[state.currentArtIndex]);
  }

  function cycleQuote() {
    state.currentQuoteIndex = (state.currentQuoteIndex + 1) % state.quotes.length;
    const q = state.quotes[state.currentQuoteIndex];
    if (DOM.quoteText) DOM.quoteText.textContent = q.text;
    if (DOM.quoteAuthor) DOM.quoteAuthor.textContent = `— ${q.author}`;
  }

  // --- PoetryDB API & Offline Fallback Manifest Loader (D-20.8) ---
  async function fetchAndSetPoem(author) {
    const statusMsg = author ? `PoetryDB: Querying ${author}...` : 'PoetryDB: Querying random poem...';
    if (DOM.poetryStatusPill) DOM.poetryStatusPill.textContent = statusMsg;
    if (DOM.poetryStatusModal) DOM.poetryStatusModal.textContent = statusMsg;

    let targetPoem = null;

    // 1. Try live PoetryDB API with 3.5s timeout
    try {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), 3500);
      const url = author 
        ? `https://poetrydb.org/author/${encodeURIComponent(author)}`
        : 'https://poetrydb.org/random/1';
      const resp = await fetch(url, { signal: controller.signal });
      clearTimeout(timer);
      if (resp.ok) {
        const data = await resp.json();
        if (Array.isArray(data) && data.length > 0) {
          const item = data[Math.floor(Math.random() * data.length)];
          if (item && item.lines) {
            const stanzas = [];
            let currentStanza = [];
            item.lines.forEach(line => {
              const clean = (line || '').trim();
              if (!clean) {
                if (currentStanza.length > 0) {
                  stanzas.push(currentStanza);
                  currentStanza = [];
                }
              } else {
                currentStanza.push(clean);
                if (currentStanza.length >= 4) {
                  stanzas.push(currentStanza);
                  currentStanza = [];
                }
              }
            });
            if (currentStanza.length > 0) stanzas.push(currentStanza);

            if (stanzas.length > 0) {
              targetPoem = {
                title: item.title || 'Untitled',
                author: item.author || (author || 'PoetryDB'),
                stanzas: stanzas.slice(0, 8)
              };
            }
          }
        }
      }
    } catch (e) {
      console.info('PoetryDB live query failed or timed out, loading local curated poems:', e.message);
    }

    // 2. Offline fallback: local dashboard/poems.json manifest
    if (!targetPoem) {
      try {
        const resp = await fetch('poems.json');
        if (resp.ok) {
          const list = await resp.json();
          if (Array.isArray(list) && list.length > 0) {
            if (author) {
              const matches = list.filter(p => p.author && p.author.toLowerCase().includes(author.toLowerCase()));
              targetPoem = matches.length > 0 ? matches[Math.floor(Math.random() * matches.length)] : list[Math.floor(Math.random() * list.length)];
            } else {
              targetPoem = list[Math.floor(Math.random() * list.length)];
            }
          }
        }
      } catch (err) {
        console.warn('Could not load local poems.json:', err);
      }
    }

    // 3. Apply poem if found
    if (targetPoem && window.DhritiChimes && typeof window.DhritiChimes.setPoem === 'function') {
      window.DhritiChimes.setPoem(targetPoem);
      const label = `${targetPoem.author} — ${targetPoem.title}`;
      if (DOM.poetryStatusPill) DOM.poetryStatusPill.textContent = `PoetryDB: ${label}`;
      if (DOM.poetryStatusModal) DOM.poetryStatusModal.textContent = `Active Poem: ${label}`;
      if (window.DhritiAudio && typeof window.DhritiAudio.playGong === 'function') {
        window.DhritiAudio.playGong();
      }
    } else {
      if (DOM.poetryStatusPill) DOM.poetryStatusPill.textContent = 'PoetryDB: Idle (Using default installation)';
      if (DOM.poetryStatusModal) DOM.poetryStatusModal.textContent = 'Using default installation';
    }
  }

  // --- Dynamic Auto-Fill Day from Backlog (§18.5) ---
  function autoFillDayFromBacklog() {
    const activeUnits = state.activeTasks.reduce((acc, t) => acc + (t.units !== undefined ? t.units : 1.0), 0);
    const targetBudget = 2.5;
    const deficit = Math.max(0, targetBudget - activeUnits);

    if (deficit <= 0) {
      DhritiToast.info(`Daily target budget already satisfied (${activeUnits.toFixed(1)}u active).`);
      return;
    }

    if (!state.backlog || state.backlog.length === 0) {
      DhritiToast.warn('Backlog is currently empty. Add tasks to your backlog repository first.');
      return;
    }

    let filledUnits = 0;
    const moved = [];
    while (state.backlog.length > 0 && (filledUnits < deficit || moved.length === 0)) {
      const item = state.backlog.shift();
      state.activeTasks.push({
        id: item.id || `task-${Date.now()}`,
        title: item.title,
        units: item.units !== undefined ? item.units : 1.0,
        proof: 'evidence_check',
        done: false
      });
      filledUnits += (item.units !== undefined ? item.units : 1.0);
      moved.push(item);
    }

    try { localStorage.setItem('dhriti_backlog', JSON.stringify(state.backlog)); } catch (_) {}
    renderContractTasks();
    renderBacklogTable();

    if (window.DhritiAudio && typeof window.DhritiAudio.playPebble === 'function') {
      window.DhritiAudio.playPebble(1.2);
    }
  }

  // --- Wire Event Listeners ---
  function wireEvents() {
    // Mode toggles
    if (DOM.btnToggleMode) {
      DOM.btnToggleMode.addEventListener('click', () => {
        if (state.mode === 'picture') flipToDashboard();
        else returnToArt();
      });
    }

    if (DOM.btnEnterWorkspace) {
      DOM.btnEnterWorkspace.addEventListener('click', flipToDashboard);
    }

    const btnStopDaemon = document.getElementById('btn-stop-daemon');
    if (btnStopDaemon) {
      btnStopDaemon.addEventListener('click', async (e) => {
        e.stopPropagation();
        const ok = window.confirm(
          "Stop Dhriti daemon & all background services?\n\nThis will immediately kill the background server (port 7311) and classifier sidecar (port 8765), freeing your system completely."
        );
        if (!ok) return;

        btnStopDaemon.disabled = true;
        btnStopDaemon.innerHTML = `<span>Stopping...</span>`;

        try {
          await fetch('/api/daemon/stop', { method: 'POST' });
        } catch (_) {}

        const banner = document.createElement('div');
        banner.style.cssText = `
          position: fixed; inset: 0; background: rgba(15, 23, 42, 0.94);
          backdrop-filter: blur(14px); z-index: 999999;
          display: flex; flex-direction: column; align-items: center; justify-content: center;
          color: #f8fafc; font-family: system-ui, -apple-system, sans-serif; text-align: center; padding: 24px;
        `;
        banner.innerHTML = `
          <div style="background: rgba(30, 41, 59, 0.98); border: 1px solid rgba(239, 68, 68, 0.45); border-radius: 16px; padding: 40px 48px; max-width: 480px; box-shadow: 0 25px 60px rgba(0,0,0,0.7);">
            <div style="width: 58px; height: 58px; border-radius: 50%; background: rgba(239, 68, 68, 0.15); display: flex; align-items: center; justify-content: center; margin: 0 auto 18px; color: #ef4444;">
              <svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                <path d="M18.36 6.64a9 9 0 1 1-12.73 0"></path>
                <line x1="12" y1="2" x2="12" y2="12"></line>
              </svg>
            </div>
            <h2 style="font-size: 22px; font-weight: 700; color: #f8fafc; margin: 0 0 12px;">Dhriti Daemon Terminated</h2>
            <p style="font-size: 14px; color: #94a3b8; line-height: 1.6; margin: 0 0 24px;">
              The background daemon (port 7311) and classifier sidecar (port 8765) have been cleanly stopped.<br><br>
              All ports are freed and your system is completely untouched. You can close this tab or window.
            </p>
            <button onclick="window.close()" style="background: #ef4444; color: #ffffff; border: none; padding: 11px 26px; border-radius: 8px; font-size: 13.5px; font-weight: 600; cursor: pointer;">
              Close Window
            </button>
          </div>
        `;
        document.body.appendChild(banner);
      });
    }

    if (DOM.btnReturnArt) {
      DOM.btnReturnArt.addEventListener('click', returnToArt);
    }

    if (DOM.btnNavArtMode) {
      DOM.btnNavArtMode.addEventListener('click', returnToArt);
    }

    if (DOM.btnNavReturnArt) {
      DOM.btnNavReturnArt.addEventListener('click', returnToArt);
    }

    if (DOM.sidebarBrand) {
      DOM.sidebarBrand.addEventListener('click', returnToArt);
    }

    if (DOM.modeBadge) {
      DOM.modeBadge.addEventListener('click', () => {
        if (state.mode === 'picture') flipToDashboard();
        else returnToArt();
      });
    }

    // Persistent header Pomodoro controls
    if (DOM.headerPomoToggle) {
      DOM.headerPomoToggle.addEventListener('click', (e) => {
        e.stopPropagation();
        togglePomodoro();
      });
    }
    if (DOM.headerPomoPill) {
      DOM.headerPomoPill.addEventListener('click', () => {
        if (state.mode === 'picture') {
          // Flip the Pomodoro tile so user can see it right in Mode 1
          const pomoTile = document.querySelector('.tactile-tile[data-tile-id="1"]');
          if (pomoTile) pomoTile.classList.toggle('is-flipped');
        } else {
          showView('focus');
        }
      });
    }

    // Clicking tile in Mode 1 flips tile with audio and smoothly opens The Desk / target view in Dashboard
    DOM.tiles.forEach(tile => {
      tile.addEventListener('click', (e) => {
        e.stopPropagation();
        tile.classList.add('is-flipped');
        if (window.DhritiAudio) window.DhritiAudio.playFlipClick(0.7);
        const targetView = tile.getAttribute('data-view') || 'desk';
        setTimeout(() => {
          setMode('dashboard');
          showView(targetView);
        }, 180);
      });
    });

    // Theme toggle
    DOM.btnThemeToggle.addEventListener('click', () => {
      setTheme(state.theme === 'dark' ? 'light' : 'dark');
    });

    // Navigation items
    DOM.navItems.forEach(btn => {
      btn.addEventListener('click', () => {
        showView(btn.dataset.view);
      });
    });

    // Helper to add parked thought from Desk or Parking Lot view
    async function addParkedThought(text, feedbackEl, inputEl) {
      const clean = (text || '').trim();
      if (!clean) return;
      const tempId = `park-${Date.now()}`;
      state.parkingItems.unshift({ id: tempId, text: clean, age_days: 0, type: 'spark' });
      if (inputEl) inputEl.value = '';
      if (feedbackEl) {
        feedbackEl.textContent = 'Parked in curiosity mail slot for cold review.';
        setTimeout(() => { if (feedbackEl) feedbackEl.textContent = ''; }, 3000);
      }
      renderParkingTimeline();
      if (window.DhritiAudio && typeof window.DhritiAudio.playPebble === 'function') {
        window.DhritiAudio.playPebble(1.2);
      }
      try {
        await fetch('/guard/park', {
          method: 'POST',
          headers: getAuthHeaders(),
          body: JSON.stringify({ prompt: clean, reason: 'Curiosity mail slot' })
        });
      } catch (e) {
        console.warn('Could not sync parked thought to bridge:', e);
      }
    }

    // Quick park input on The Desk
    if (DOM.btnQuickPark) {
      DOM.btnQuickPark.addEventListener('click', () => {
        addParkedThought(DOM.quickParkInput ? DOM.quickParkInput.value : '', DOM.quickParkFeedback, DOM.quickParkInput);
      });
    }
    if (DOM.quickParkInput) {
      DOM.quickParkInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
          e.preventDefault();
          addParkedThought(DOM.quickParkInput.value, DOM.quickParkFeedback, DOM.quickParkInput);
        }
      });
    }

    // Add to Parking Lot in Curiosity Parking Lot view
    if (DOM.btnParkingViewAdd) {
      DOM.btnParkingViewAdd.addEventListener('click', () => {
        addParkedThought(DOM.parkingViewInput ? DOM.parkingViewInput.value : '', DOM.parkingViewFeedback, DOM.parkingViewInput);
      });
    }
    if (DOM.parkingViewInput) {
      DOM.parkingViewInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
          e.preventDefault();
          addParkedThought(DOM.parkingViewInput.value, DOM.parkingViewFeedback, DOM.parkingViewInput);
        }
      });
    }

    // Focus engine
    if (DOM.btnFocusStart) DOM.btnFocusStart.addEventListener('click', togglePomodoro);
    if (DOM.btnFocusReset) DOM.btnFocusReset.addEventListener('click', resetPomodoro);

    DOM.focusPresetBtns.forEach(btn => {
      btn.addEventListener('click', () => {
        DOM.focusPresetBtns.forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        state.pomodoro.mode = btn.dataset.preset;
        resetPomodoro();
      });
    });

    if (DOM.alarmSoundSelect) {
      DOM.alarmSoundSelect.addEventListener('change', e => {
        state.pomodoro.alarmSound = e.target.value;
      });
    }

    if (DOM.btnTestAlarm) {
      DOM.btnTestAlarm.addEventListener('click', () => {
        if (window.DhritiAudio) {
          window.DhritiAudio.playProceduralAlarm(state.pomodoro.alarmSound);
        }
      });
    }

    if (DOM.btnToggleNoise) {
      DOM.btnToggleNoise.addEventListener('click', () => {
        if (!window.DhritiAudio) return;
        if (state.pomodoro.noisePlaying) {
          window.DhritiAudio.stopNoise();
          state.pomodoro.noisePlaying = false;
          DOM.btnToggleNoise.textContent = 'Start Ambient Noise';
        } else {
          const type = document.querySelector('input[name="noise-type"]:checked').value;
          const vol = parseInt(DOM.sliderNoiseVol.value, 10) / 100;
          window.DhritiAudio.startNoise(type, vol);
          state.pomodoro.noisePlaying = true;
          DOM.btnToggleNoise.textContent = 'Stop Ambient Noise';
        }
      });
    }

    if (DOM.sliderNoiseVol) {
      DOM.sliderNoiseVol.addEventListener('input', e => {
        const v = parseInt(e.target.value, 10);
        DOM.valNoiseVol.textContent = `${v}%`;
        if (window.DhritiAudio) window.DhritiAudio.setNoiseVolume(v / 100);
      });
    }

    // Sidebar collapse / expand toggle
    const btnToggleSidebar = document.getElementById('btn-toggle-sidebar');
    const btnExpandSidebarTab = document.getElementById('btn-expand-sidebar-tab');
    function toggleSidebarCollapse() {
      if (!DOM.appShell) return;
      const isCollapsed = DOM.appShell.classList.toggle('sidebar-collapsed');
      if (btnExpandSidebarTab) {
        btnExpandSidebarTab.style.display = isCollapsed ? 'flex' : 'none';
      }
    }
    if (btnToggleSidebar) btnToggleSidebar.addEventListener('click', toggleSidebarCollapse);
    if (btnExpandSidebarTab) btnExpandSidebarTab.addEventListener('click', toggleSidebarCollapse);

    // Pick-Your-Poison modal
    if (DOM.btnOpenPoisonModal) DOM.btnOpenPoisonModal.addEventListener('click', openPickYourPoison);
    if (DOM.btnClosePoison) DOM.btnClosePoison.addEventListener('click', () => DOM.poisonModal.classList.remove('active'));

    // Life Mirror modal
    if (DOM.btnAddLifeAlt) DOM.btnAddLifeAlt.addEventListener('click', () => DOM.lifeModal.classList.add('active'));
    if (DOM.btnCloseLife) DOM.btnCloseLife.addEventListener('click', () => DOM.lifeModal.classList.remove('active'));
    if (DOM.btnSaveLifeAlt) {
      DOM.btnSaveLifeAlt.addEventListener('click', () => {
        const label = DOM.newLifeLabel.value.trim();
        if (!label) return;
        const newAlt = {
          id: `life-${Date.now()}`,
          label: label,
          category: DOM.newLifeCategory.value,
          duration: parseInt(DOM.newLifeDuration.value, 10)
        };
        state.lifeAlts.push(newAlt);
        try {
          localStorage.setItem('dhriti_life_alts', JSON.stringify(state.lifeAlts));
        } catch (e) {}
        fetch('/life/declare', {
          method: 'POST',
          headers: getAuthHeaders(),
          body: JSON.stringify({ label: label, kind: DOM.newLifeCategory.value })
        }).catch(err => console.warn('Could not declare life alt on bridge:', err));

        if (window.DhritiBubbles && typeof window.DhritiBubbles.refreshFeed === 'function') {
          window.DhritiBubbles.refreshFeed();
        }
        DOM.newLifeLabel.value = '';
        DOM.lifeModal.classList.remove('active');
        renderLifeAlts();
      });
    }

    // Release Test Thought Bubble button
    const btnTestBubble = document.getElementById('btn-trigger-test-bubble');
    if (btnTestBubble) {
      btnTestBubble.addEventListener('click', () => {
        if (window.DhritiBubbles && typeof window.DhritiBubbles.spawnNow === 'function') {
          window.DhritiBubbles.spawnNow();
        }
      });
    }

    // Inline Add Topic Handler
    const btnAddTopic = document.getElementById('btn-add-topic');
    const inputTopicDom = document.getElementById('new-topic-domain');
    const inputTopicMin = document.getElementById('new-topic-minutes');
    if (btnAddTopic && inputTopicDom) {
      btnAddTopic.addEventListener('click', () => {
        const dom = (inputTopicDom.value || '').trim();
        if (!dom) return;
        const mins = parseInt(inputTopicMin ? inputTopicMin.value : '30', 10) || 30;
        state.topicTime.push({
          id: `top-${Date.now()}`,
          domain: dom,
          category: 'Stage (Active Focus)',
          duration_min: mins,
          is_stage: true
        });
        inputTopicDom.value = '';
        if (inputTopicMin) inputTopicMin.value = '';
        renderTopicBars();
        drawDonutChart();
      });
    }

    // Inline Add Contract Target Handler
    const btnAddTask = document.getElementById('btn-add-task');
    const inputTaskTitle = document.getElementById('new-task-title');
    const selectTaskTier = document.getElementById('new-task-tier');
    if (btnAddTask && inputTaskTitle) {
      btnAddTask.addEventListener('click', () => {
        const t = (inputTaskTitle.value || '').trim();
        if (!t) return;
        const units = selectTaskTier ? parseFloat(selectTaskTier.value) || 1.0 : 1.0;
        state.activeTasks.push({
          id: `task-${Date.now()}`,
          title: t,
          units: units,
          proof: 'machine_check',
          done: false
        });
        inputTaskTitle.value = '';
        renderContractTasks();
        if (window.DhritiAudio) window.DhritiAudio.playBell();
      });
    }

    // Inline Add Life Alternative Handler
    const btnQuickLife = document.getElementById('btn-quick-add-life');
    const inputQuickLife = document.getElementById('quick-life-label');
    if (btnQuickLife && inputQuickLife) {
      btnQuickLife.addEventListener('click', () => {
        const lbl = (inputQuickLife.value || '').trim();
        if (!lbl) return;
        state.lifeAlts.push({
          id: `life-${Date.now()}`,
          label: lbl,
          category: 'rest',
          duration: 15
        });
        try { localStorage.setItem('dhriti_life_alts', JSON.stringify(state.lifeAlts)); } catch (e) {}
        fetch('/life/declare', {
          method: 'POST',
          headers: getAuthHeaders(),
          body: JSON.stringify({ label: lbl, kind: 'rest' })
        }).catch(err => console.warn('Could not declare quick life alt on bridge:', err));

        if (window.DhritiBubbles && typeof window.DhritiBubbles.refreshFeed === 'function') {
          window.DhritiBubbles.refreshFeed();
        }
        inputQuickLife.value = '';
        renderLifeAlts();
      });
    }

    // Lockdown modal
    if (DOM.btnLockdown) DOM.btnLockdown.addEventListener('click', () => DOM.lockdownModal.classList.add('active'));
    if (DOM.btnCloseLockdown) DOM.btnCloseLockdown.addEventListener('click', () => DOM.lockdownModal.classList.remove('active'));
    if (DOM.btnCancelLockdown) DOM.btnCancelLockdown.addEventListener('click', () => DOM.lockdownModal.classList.remove('active'));
    if (DOM.btnConfirmLockdown) {
      DOM.btnConfirmLockdown.addEventListener('click', async () => {
        try {
          const resp = await fetch('/lockdown/engage', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ reason: 'Manual dashboard lockdown trigger' })
          });
          const data = await resp.json();
          DOM.lockdownModal.classList.remove('active');
          if (window.DhritiAudio) window.DhritiAudio.playGong();
          DhritiToast.warn(data.message || 'Daily Lockdown Engaged. Enforcement active until tomorrow morning.');
        } catch (e) {
          DOM.lockdownModal.classList.remove('active');
          DhritiToast.info('Lockdown signal engaged locally.');
        }
      });
    }

    // Decompression Zone buttons
    if (DOM.btnStartDecomp) {
      DOM.btnStartDecomp.addEventListener('click', async () => {
        try {
          const resp = await fetch('/decompression/action', {
            method: 'POST',
            headers: getAuthHeaders(),
            body: JSON.stringify({ action: 'start' })
          });
          const data = await resp.json();
          updateDecompressionUI(data);
          DhritiToast.info('Decompression window activated: 90m search release.');
        } catch (e) {
          console.warn('Decompression start error:', e);
        }
      });
    }

    if (DOM.btnEndDecomp) {
      DOM.btnEndDecomp.addEventListener('click', async () => {
        try {
          const resp = await fetch('/decompression/action', {
            method: 'POST',
            headers: getAuthHeaders(),
            body: JSON.stringify({ action: 'end' })
          });
          const data = await resp.json();
          updateDecompressionUI(data);
          DhritiToast.info('Decompression concluded. Evening earned.');
        } catch (e) {
          console.warn('Decompression end error:', e);
        }
      });
    }

    // Emergency Break-Glass modal
    if (DOM.btnEmergencySidebar) DOM.btnEmergencySidebar.addEventListener('click', openEmergencyModal);
    if (DOM.btnEmergencyTop) DOM.btnEmergencyTop.addEventListener('click', openEmergencyModal);
    if (DOM.btnCancelEmergency) DOM.btnCancelEmergency.addEventListener('click', closeEmergencyModal);
    if (DOM.btnCancelEmergencyX) DOM.btnCancelEmergencyX.addEventListener('click', closeEmergencyModal);

    if (DOM.emergencyReason) {
      DOM.emergencyReason.addEventListener('input', () => {
        const len = DOM.emergencyReason.value.trim().length;
        if (DOM.emergencyCharCount) DOM.emergencyCharCount.textContent = `${len} / 10 characters`;
        if (DOM.btnConfirmEmergency) DOM.btnConfirmEmergency.disabled = (len < 10);
      });
    }

    if (DOM.btnConfirmEmergency) {
      DOM.btnConfirmEmergency.addEventListener('click', async () => {
        const reason = (DOM.emergencyReason ? DOM.emergencyReason.value : '').trim();
        if (reason.length < 10) return;

        DOM.btnConfirmEmergency.disabled = true;
        DOM.btnConfirmEmergency.textContent = 'Releasing...';

        try {
          const resp = await fetch('/break-glass/emergency', {
            method: 'POST',
            headers: getAuthHeaders(),
            body: JSON.stringify({ reason })
          });
          const data = await resp.json();
          if (resp.ok && data.ok) {
            closeEmergencyModal();
            DhritiToast.emergency('Emergency break-glass release active. Browser unblocked for 30 minutes.');
            syncDashboardTruth();
          } else {
            DhritiToast.warn('Failed to execute emergency release: ' + (data.error || 'Unknown error'));
            DOM.btnConfirmEmergency.disabled = false;
            DOM.btnConfirmEmergency.textContent = 'Confirm Release';
          }
        } catch (err) {
          DhritiToast.warn('Network error connecting to bridge: ' + err);
          DOM.btnConfirmEmergency.disabled = false;
          DOM.btnConfirmEmergency.textContent = 'Confirm Release';
        }
      });
    }

    // Recall Synthesis Verification modal
    if (DOM.btnCancelRecall) DOM.btnCancelRecall.addEventListener('click', closeRecallModal);
    if (DOM.btnCancelRecallX) DOM.btnCancelRecallX.addEventListener('click', closeRecallModal);

    if (DOM.recallSynthesisInput) {
      DOM.recallSynthesisInput.addEventListener('input', () => {
        const text = DOM.recallSynthesisInput.value || '';
        const words = text.trim().split(/\s+/).filter(Boolean).length;
        if (DOM.recallWordCount) DOM.recallWordCount.textContent = `${words} / 50 words`;
        const pct = Math.min(100, Math.round((words / 50) * 100));
        if (DOM.recallProgressFill) {
          DOM.recallProgressFill.style.width = `${pct}%`;
          DOM.recallProgressFill.style.background = words >= 50
            ? '#10b981'
            : 'linear-gradient(90deg, #f59e0b, #10b981)';
        }
        if (words >= 50) {
          if (DOM.btnSubmitRecall) DOM.btnSubmitRecall.disabled = false;
          if (DOM.recallStatusHint) {
            DOM.recallStatusHint.textContent = '✓ Ready to verify';
            DOM.recallStatusHint.style.color = '#10b981';
          }
        } else {
          if (DOM.btnSubmitRecall) DOM.btnSubmitRecall.disabled = true;
          if (DOM.recallStatusHint) {
            DOM.recallStatusHint.textContent = `${50 - words} more word${50 - words === 1 ? '' : 's'} needed`;
            DOM.recallStatusHint.style.color = 'var(--accent-amber)';
          }
        }
      });
    }

    if (DOM.btnSubmitRecall) {
      DOM.btnSubmitRecall.addEventListener('click', async () => {
        if (!currentRecallTargetId) return;
        const text = (DOM.recallSynthesisInput ? DOM.recallSynthesisInput.value : '').trim();
        const words = text.split(/\s+/).filter(Boolean).length;
        if (words < 50) return;

        DOM.btnSubmitRecall.disabled = true;
        DOM.btnSubmitRecall.textContent = 'Verifying...';

        try {
          const resp = await fetch('/targets/verify_recall', {
            method: 'POST',
            headers: getAuthHeaders(),
            body: JSON.stringify({ target_id: currentRecallTargetId, synthesis: text })
          });
          const data = await resp.json();
          if (resp.ok && data.ok) {
            if (window.DhritiAudio && typeof window.DhritiAudio.playBell === 'function') {
              window.DhritiAudio.playBell();
            }
            closeRecallModal();
            DhritiToast.success('Recall verified with machine proof.');
            syncDashboardTruth();
          } else {
            DhritiToast.warn('Verification rejected: ' + (data.error || 'Requires 50+ words of concrete synthesis'));
            DOM.btnSubmitRecall.disabled = false;
            DOM.btnSubmitRecall.textContent = 'Verify & Complete Target';
          }
        } catch (err) {
          DhritiToast.warn('Failed to connect to verification service: ' + err);
          DOM.btnSubmitRecall.disabled = false;
          DOM.btnSubmitRecall.textContent = 'Verify & Complete Target';
        }
      });
    }

    // Focus & System Settings
    if (DOM.settingBridgeToken) {
      DOM.settingBridgeToken.value = localStorage.getItem('dhriti_token') || '';
    }
    if (DOM.btnSaveToken) {
      DOM.btnSaveToken.addEventListener('click', () => {
        const token = (DOM.settingBridgeToken ? DOM.settingBridgeToken.value : '').trim();
        localStorage.setItem('dhriti_token', token);
        DhritiToast.success('Bridge security token saved.');
      });
    }
    if (DOM.btnFactoryReset) {
      DOM.btnFactoryReset.addEventListener('click', () => {
        if (confirm('Reset Dhriti UI to default factory setup? This clears local caches and reloads a clean fresh start.')) {
          localStorage.clear();
          window.location.reload();
        }
      });
    }

    // Floating Executive Command HUD Wiring
    if (DOM.hudBtnQuickPark) {
      DOM.hudBtnQuickPark.addEventListener('click', () => {
        setMode('dashboard');
        showView('desk');
        const qp = document.getElementById('quick-park-input');
        if (qp) {
          qp.focus();
          qp.select();
        }
      });
    }

    if (DOM.hudBtnEmergency) {
      DOM.hudBtnEmergency.addEventListener('click', openEmergencyModal);
    }

    if (DOM.hudPomoPlay) {
      DOM.hudPomoPlay.addEventListener('click', togglePomodoro);
    }

    if (DOM.hudBtnPalette) {
      DOM.hudBtnPalette.addEventListener('click', openCommandPalette);
    }

    if (DOM.btnTopbarCommand) {
      DOM.btnTopbarCommand.addEventListener('click', openCommandPalette);
    }

    if (DOM.btnClosePaletteX) {
      DOM.btnClosePaletteX.addEventListener('click', closeCommandPalette);
    }

    if (DOM.paletteSearchInput) {
      DOM.paletteSearchInput.addEventListener('input', e => {
        activePaletteIndex = 0;
        renderPaletteResults(e.target.value);
      });
    }

    if (DOM.commandPaletteOverlay) {
      DOM.commandPaletteOverlay.addEventListener('click', e => {
        if (e.target === DOM.commandPaletteOverlay) closeCommandPalette();
      });
    }

    if (DOM.btnCloseShortcutsX) {
      DOM.btnCloseShortcutsX.addEventListener('click', closeShortcutsModal);
    }

    if (DOM.shortcutsModalOverlay) {
      DOM.shortcutsModalOverlay.addEventListener('click', e => {
        if (e.target === DOM.shortcutsModalOverlay) closeShortcutsModal();
      });
    }

    // Guard test prompt
    if (DOM.btnEvalPrompt) DOM.btnEvalPrompt.addEventListener('click', evaluatePromptAlignment);

    // Settings overlay
    if (DOM.btnSettings) {
      DOM.btnSettings.addEventListener('click', () => {
        DOM.settingsOverlay.classList.add('active');
        renderQuotesManager();
      });
    }
    if (DOM.btnCloseSettings) DOM.btnCloseSettings.addEventListener('click', () => DOM.settingsOverlay.classList.remove('active'));

    // Settings Dials (Shell View) - Real-time synchronization
    if (DOM.shellSliderBrightness) {
      DOM.shellSliderBrightness.addEventListener('input', e => {
        state.underlay.brightness = parseInt(e.target.value, 10);
        updateUnderlayStyles();
      });
    }
    if (DOM.shellSliderBlur) {
      DOM.shellSliderBlur.addEventListener('input', e => {
        state.underlay.blur = parseInt(e.target.value, 10);
        updateUnderlayStyles();
      });
    }
    if (DOM.shellSliderOpacity) {
      DOM.shellSliderOpacity.addEventListener('input', e => {
        state.underlay.opacity = parseInt(e.target.value, 10);
        updateUnderlayStyles();
      });
    }

    // Settings Dials (Modal View) - Real-time synchronization
    if (DOM.modalSliderBrightness) {
      DOM.modalSliderBrightness.addEventListener('input', e => {
        state.underlay.brightness = parseInt(e.target.value, 10);
        updateUnderlayStyles();
      });
    }
    if (DOM.modalSliderBlur) {
      DOM.modalSliderBlur.addEventListener('input', e => {
        state.underlay.blur = parseInt(e.target.value, 10);
        updateUnderlayStyles();
      });
    }
    if (DOM.modalSliderOpacity) {
      DOM.modalSliderOpacity.addEventListener('input', e => {
        state.underlay.opacity = parseInt(e.target.value, 10);
        updateUnderlayStyles();
      });
    }

    // Theme Choosers (Both Shell and Modal)
    if (DOM.shellThemeCardDark) DOM.shellThemeCardDark.addEventListener('click', () => setTheme('dark'));
    if (DOM.shellThemeCardLight) DOM.shellThemeCardLight.addEventListener('click', () => setTheme('light'));
    if (DOM.modalThemeCardDark) DOM.modalThemeCardDark.addEventListener('click', () => setTheme('dark'));
    if (DOM.modalThemeCardLight) DOM.modalThemeCardLight.addEventListener('click', () => setTheme('light'));

    // Reset Wallpaper Underlay to Defaults
    if (DOM.btnResetUnderlayShell) DOM.btnResetUnderlayShell.addEventListener('click', resetUnderlayDefaults);
    if (DOM.btnResetUnderlayModal) DOM.btnResetUnderlayModal.addEventListener('click', resetUnderlayDefaults);

    // Backlog inline task creation
    function handleAddBacklog() {
      if (!DOM.newBacklogTitle) return;
      const title = DOM.newBacklogTitle.value.trim();
      if (!title) return;
      const tier = (DOM.newBacklogTier ? DOM.newBacklogTier.value : 'medium') || 'medium';
      const tierUnitMap = { light: 0.5, medium: 1.0, hard: 2.0, challenging: 3.0 };
      const units = tierUnitMap[tier] || 1.0;

      state.backlog.push({
        id: `task-${Date.now()}`,
        title: title,
        units: units,
        tier: tier
      });

      DOM.newBacklogTitle.value = '';
      try { localStorage.setItem('dhriti_backlog', JSON.stringify(state.backlog)); } catch (_) {}
      renderBacklogTable();
      if (window.DhritiAudio && typeof window.DhritiAudio.playClick === 'function') {
        window.DhritiAudio.playClick(0.9);
      }
    }

    if (DOM.btnAddBacklog) {
      DOM.btnAddBacklog.addEventListener('click', handleAddBacklog);
    }
    if (DOM.newBacklogTitle) {
      DOM.newBacklogTitle.addEventListener('keydown', e => {
        if (e.key === 'Enter') {
          e.preventDefault();
          handleAddBacklog();
        }
      });
    }

    // Auto-fill day from backlog
    if (DOM.btnEvalAutofill) {
      DOM.btnEvalAutofill.addEventListener('click', autoFillDayFromBacklog);
    }

    // Clear completed tasks
    if (DOM.btnClearCompleted) {
      DOM.btnClearCompleted.addEventListener('click', () => {
        state.completedTasks = [];
        renderCompletedTasks();
        const subnoteEl = document.getElementById('desk-contract-subnote');
        if (subnoteEl) subnoteEl.textContent = '0 verified with machine proof';
        if (window.DhritiAudio && typeof window.DhritiAudio.playPebble === 'function') {
          window.DhritiAudio.playPebble(0.8);
        }
      });
    }

    // Quotes manager in Settings
    if (DOM.btnAddQuote) {
      DOM.btnAddQuote.addEventListener('click', () => {
        if (!DOM.newQuoteText) return;
        const text = DOM.newQuoteText.value.trim();
        if (!text) return;
        const author = (DOM.newQuoteAuthor ? DOM.newQuoteAuthor.value.trim() : '') || 'Anonymous';
        state.quotes.push({ text, author });
        try { localStorage.setItem('dhriti_quotes', JSON.stringify(state.quotes)); } catch (_) {}
        DOM.newQuoteText.value = '';
        if (DOM.newQuoteAuthor) DOM.newQuoteAuthor.value = '';
        renderQuotesManager();
        cycleQuote();
        if (window.DhritiAudio && typeof window.DhritiAudio.playPebble === 'function') {
          window.DhritiAudio.playPebble(1.0);
        }
      });
    }

    // PoetryDB fetching buttons & author chips
    if (DOM.btnFetchPoetryQuick) {
      DOM.btnFetchPoetryQuick.addEventListener('click', () => fetchAndSetPoem());
    }
    if (DOM.btnFetchPoetryModal) {
      DOM.btnFetchPoetryModal.addEventListener('click', () => fetchAndSetPoem());
    }
    if (DOM.authorChips && DOM.authorChips.length > 0) {
      DOM.authorChips.forEach(chip => {
        chip.addEventListener('click', () => {
          const author = chip.dataset.author || chip.textContent.trim();
          fetchAndSetPoem(author);
        });
      });
    }

    // Global Workstation Keyboard Accelerators (Linear / Raycast / Cron Standard)
    window.addEventListener('keydown', e => {
      const activeEl = document.activeElement;
      const isInput = activeEl && (
        activeEl.tagName === 'INPUT' ||
        activeEl.tagName === 'TEXTAREA' ||
        activeEl.isContentEditable ||
        activeEl.classList.contains('form-input') ||
        activeEl.classList.contains('form-textarea') ||
        activeEl.classList.contains('inline-title-input')
      );

      // 1. Command Palette: Cmd+K / Ctrl+K
      if ((e.metaKey || e.ctrlKey) && (e.key === 'k' || e.key === 'K')) {
        e.preventDefault();
        if (state.isCommandPaletteOpen) {
          closeCommandPalette();
        } else {
          openCommandPalette();
        }
        return;
      }

      // 2. Quick Curiosity Park: Cmd+P / Ctrl+P
      if ((e.metaKey || e.ctrlKey) && (e.key === 'p' || e.key === 'P')) {
        e.preventDefault();
        setMode('dashboard');
        showView('desk');
        const qp = document.getElementById('quick-park-input');
        if (qp) {
          qp.focus();
          qp.select();
        }
        return;
      }

      // If Command Palette is open, handle palette keyboard navigation
      if (state.isCommandPaletteOpen) {
        if (e.key === 'Escape') {
          e.preventDefault();
          closeCommandPalette();
          return;
        }
        if (e.key === 'ArrowDown') {
          e.preventDefault();
          navigatePalette(1);
          return;
        }
        if (e.key === 'ArrowUp') {
          e.preventDefault();
          navigatePalette(-1);
          return;
        }
        if (e.key === 'Enter') {
          e.preventDefault();
          executeActivePaletteCommand();
          return;
        }
        return;
      }

      // 3. Escape key priority cascade
      if (e.key === 'Escape') {
        // Priority 3a: Close shortcuts modal if open
        if (DOM.shortcutsModalOverlay && DOM.shortcutsModalOverlay.classList.contains('active')) {
          closeShortcutsModal();
          return;
        }
        // Priority 3b: Close emergency break-glass modal if open
        if (DOM.emergencyOverlay && DOM.emergencyOverlay.classList.contains('active')) {
          closeEmergencyModal();
          return;
        }
        // Priority 3c: Close recall modal if open
        if (DOM.recallOverlay && DOM.recallOverlay.classList.contains('active')) {
          closeRecallModal();
          return;
        }
        // Priority 3d: Close settings modal if open
        if (DOM.settingsOverlay && DOM.settingsOverlay.classList.contains('active')) {
          DOM.settingsOverlay.classList.remove('active');
          return;
        }
        // Priority 3e: Close any generic modal overlay or inspector
        const genericModal = document.querySelector('.modal-overlay.active, .inspector-overlay.active, .ritual-modal-overlay.active');
        if (genericModal) {
          genericModal.classList.remove('active');
          return;
        }
        // Priority 3f: Blur input if input is currently focused
        if (isInput) {
          activeEl.blur();
          return;
        }
        // Priority 3g: Toggle mode between Still Art and Dashboard
        if (state.mode === 'picture') flipToDashboard();
        else returnToArt();
        return;
      }

      // If operator is typing in an input or textarea, avoid intercepting single-key shortcuts
      if (isInput) return;

      // 4. Keyboard Shortcuts cheatsheet: '?' or Shift+'/'
      if (e.key === '?' || (e.shiftKey && e.key === '/')) {
        e.preventDefault();
        openShortcutsModal();
        return;
      }

      // 5. Pomodoro toggle: Space
      if (e.code === 'Space') {
        e.preventDefault();
        togglePomodoro();
        return;
      }

      // 6. Direct numeric view switching: '1' through '6'
      const viewMap = {
        '1': 'desk',
        '2': 'tasks',
        '3': 'focus',
        '4': 'settings',
        '5': 'parking',
        '6': 'mirror'
      };
      if (viewMap[e.key]) {
        e.preventDefault();
        setMode('dashboard');
        showView(viewMap[e.key]);
        if (window.DhritiAudio && typeof window.DhritiAudio.playPebble === 'function') {
          window.DhritiAudio.playPebble(1.0);
        }
        return;
      }
    });

    // Double-click on background underlay to toggle modes
    if (DOM.paintingUnderlay) {
      DOM.paintingUnderlay.addEventListener('dblclick', () => {
        if (state.mode === 'picture') flipToDashboard();
        else returnToArt();
      });
    }

    // Triple-click gesture (Monotonic timeStamp window without wall-clock jitter - §16.4)
    let stamps = [];
    document.addEventListener('click', e => {
      stamps.push(e.timeStamp);
      stamps = stamps.filter(t => e.timeStamp - t <= 400);
      if (stamps.length >= 3) {
        stamps = [];
        if (state.mode === 'picture') {
          cycleArtwork();
          cycleQuote();
        } else {
          returnToArt();
        }
      }
    });

    // Wire Play Configuration Panel (Niyam Vora Chimes Standards)
    wireChimesPlayPanel();

    // Wire Settings Tabs & Local Gallery Studio
    wireSettingsTabs();
    wireGalleryStudio();

    // Hourly quote rotation
    setInterval(cycleQuote, 3600000);
  }

  // --- Wire Chimes Play / Customise Configuration Panel ---
  function wireChimesPlayPanel() {
    const panel = document.getElementById('chimes-play-panel');
    const collapseBtn = document.getElementById('tp-collapse-toggle');
    const togglePanelBtn = document.getElementById('btn-toggle-play-panel');
    const titleBar = document.querySelector('.tp-title-bar');

    if (collapseBtn) {
      collapseBtn.addEventListener('click', e => {
        e.stopPropagation();
        if (panel) panel.style.display = 'none';
      });
    }

    if (titleBar) {
      titleBar.addEventListener('click', () => {
        if (!panel) return;
        panel.classList.toggle('is-collapsed');
      });
    }

    if (togglePanelBtn) {
      togglePanelBtn.addEventListener('click', () => {
        if (!panel) return;
        const isHidden = panel.style.display === 'none' || getComputedStyle(panel).display === 'none';
        if (isHidden) {
          panel.style.display = 'block';
          panel.classList.remove('is-collapsed');
        } else {
          panel.style.display = 'none';
        }
      });
    }

    // Two-way slider <-> number input binder
    function bindSliderNumPair(sliderId, numId, onUpdate) {
      const slider = document.getElementById(sliderId);
      const num = document.getElementById(numId);
      if (!slider || !num) return;

      slider.addEventListener('input', e => {
        num.value = e.target.value;
        onUpdate(e.target.value);
      });
      num.addEventListener('input', e => {
        slider.value = e.target.value;
        onUpdate(e.target.value);
      });
    }

    // Destination Country
    const countrySelect = document.getElementById('tp-country-select');
    if (countrySelect) {
      countrySelect.addEventListener('change', e => {
        if (window.DhritiChimes) window.DhritiChimes.setCountry(e.target.value);
      });
    }

    // Cloth Properties
    bindSliderNumPair('tp-slider-width', 'tp-num-width', val => {
      if (window.DhritiChimes) window.DhritiChimes.updateConfig({ width: parseFloat(val) });
    });
    bindSliderNumPair('tp-slider-height', 'tp-num-height', val => {
      if (window.DhritiChimes) window.DhritiChimes.updateConfig({ height: parseFloat(val) });
    });
    bindSliderNumPair('tp-slider-gridW', 'tp-num-gridW', val => {
      if (window.DhritiChimes) window.DhritiChimes.updateConfig({ gridW: parseInt(val, 10) });
    });
    bindSliderNumPair('tp-slider-gridH', 'tp-num-gridH', val => {
      if (window.DhritiChimes) window.DhritiChimes.updateConfig({ gridH: parseInt(val, 10) });
    });

    const btnRebuild = document.getElementById('tp-btn-rebuild');
    if (btnRebuild) {
      btnRebuild.addEventListener('click', () => {
        if (window.DhritiChimes) window.DhritiChimes.rebuild();
      });
    }

    // Motion & Sound Properties
    bindSliderNumPair('tp-slider-gravity', 'tp-num-gravity', val => {
      if (window.DhritiChimes) window.DhritiChimes.updateConfig({ gravity: parseFloat(val) });
    });
    bindSliderNumPair('tp-slider-damping', 'tp-num-damping', val => {
      if (window.DhritiChimes) window.DhritiChimes.updateConfig({ damping: parseFloat(val) });
    });
    bindSliderNumPair('tp-slider-iterations', 'tp-num-iterations', val => {
      if (window.DhritiChimes) window.DhritiChimes.updateConfig({ iterationsPerFrame: parseInt(val, 10) });
    });
    bindSliderNumPair('tp-slider-stretch', 'tp-num-stretch', val => {
      if (window.DhritiChimes) window.DhritiChimes.updateConfig({ stretchFactor: parseFloat(val) });
    });
    bindSliderNumPair('tp-slider-compress', 'tp-num-compress', val => {
      if (window.DhritiChimes) window.DhritiChimes.updateConfig({ compressFactor: parseFloat(val) });
    });
    bindSliderNumPair('tp-slider-mouseSize', 'tp-num-mouseSize', val => {
      if (window.DhritiChimes) window.DhritiChimes.updateConfig({ mouseSize: parseFloat(val) });
    });
    bindSliderNumPair('tp-slider-mouseStrength', 'tp-num-mouseStrength', val => {
      if (window.DhritiChimes) window.DhritiChimes.updateConfig({ mouseStrength: parseFloat(val) });
    });

    const checkChimes = document.getElementById('tp-check-chimes');
    if (checkChimes) {
      checkChimes.addEventListener('change', e => {
        if (window.DhritiChimes) window.DhritiChimes.updateConfig({ chimes: e.target.checked });
      });
    }

    bindSliderNumPair('tp-slider-volume', 'tp-num-volume', val => {
      if (window.DhritiChimes) window.DhritiChimes.updateConfig({ chimeVolume: parseFloat(val) });
    });

    const checkContain = document.getElementById('tp-check-contain');
    if (checkContain) {
      checkContain.addEventListener('change', e => {
        if (window.DhritiChimes) window.DhritiChimes.updateConfig({ contain: e.target.checked });
      });
    }
  }

  // --- Vidura Surfacing & Bookmark Recall ---
  let currentRecallItem = null;

  async function loadDailySurfacingCard(excludeId = null) {
    try {
      const url = excludeId ? `/api/vidura/surface?exclude_id=${encodeURIComponent(excludeId)}` : '/api/vidura/surface';
      const resp = await fetch(url);
      if (!resp.ok) return;
      const data = await resp.json();
      if (!data.ok || !data.card) {
        const promptEl = document.getElementById('vidura-prompt-text');
        if (promptEl) promptEl.textContent = 'All saved bookmarks and study assets are up to date! Check back tomorrow.';
        return;
      }
      currentRecallItem = data.card;

      const sourcePill = document.getElementById('vidura-source-pill');
      if (sourcePill) sourcePill.textContent = data.card.source_label || (data.card.source === 'chrome_bookmarks' ? 'Browser Bookmark' : 'Watch Later');

      const domainEl = document.getElementById('vidura-domain-pill');
      if (domainEl) domainEl.textContent = `Domain: ${(data.card.domain || 'general').toUpperCase()}`;

      const badgeEl = document.getElementById('vidura-item-source-badge');
      if (badgeEl) badgeEl.textContent = data.card.source === 'chrome_bookmarks' ? 'Curated Bookmark' : 'Study Resource';

      const ageEl = document.getElementById('vidura-item-age');
      if (ageEl) ageEl.textContent = data.card.days_ago > 0 ? `Saved ${data.card.days_ago} days ago` : 'Saved recently';

      const promptEl = document.getElementById('vidura-prompt-text');
      if (promptEl) promptEl.textContent = data.card.title;

      const urlPreview = document.getElementById('vidura-item-url-preview');
      if (urlPreview) urlPreview.textContent = data.card.url || '';

      const linkEl = document.getElementById('vidura-revealed-link');
      if (linkEl && data.card.url) {
        linkEl.href = data.card.url;
        linkEl.style.display = 'inline-flex';
      }

      const btnMark = document.getElementById('btn-vidura-mark-reviewed');
      if (btnMark) {
        btnMark.textContent = 'Mark Reviewed ✓';
        btnMark.disabled = false;
      }
    } catch (e) {
      console.warn('Vidura surfacing load notice:', e);
    }
  }

  async function submitViduraRecall(answer) {
    if (!currentRecallItem) return;
    try {
      const resp = await fetch('/api/vidura/recall', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ item_id: currentRecallItem.item_id, answer: answer || '' })
      });
      if (!resp.ok) return;
      const data = await resp.json();
      if (data.ok && data.result) {
        const maskedView = document.getElementById('vidura-recall-masked-view');
        const revealedView = document.getElementById('vidura-recall-revealed-view');
        if (maskedView) maskedView.style.display = 'none';
        if (revealedView) revealedView.style.display = 'block';

        const statusEl = document.getElementById('vidura-revealed-status');
        if (statusEl) {
          if (data.result.recalled) {
            statusEl.textContent = 'Recall Successful — Item Unlocked';
            statusEl.style.color = '#00b894';
          } else {
            statusEl.textContent = 'Recall Acknowledged (Decay Recorded) — Item Unlocked';
            statusEl.style.color = '#fdcb6e';
          }
        }
        const titleEl = document.getElementById('vidura-revealed-title');
        if (titleEl) titleEl.textContent = data.result.title;
        const descEl = document.getElementById('vidura-revealed-desc');
        if (descEl) descEl.textContent = data.result.description || 'Saved resource unlocked from Vidura archive.';
        const linkEl = document.getElementById('vidura-revealed-link');
        if (linkEl) linkEl.href = data.result.url;
        const metaEl = document.getElementById('vidura-revealed-meta');
        if (metaEl) {
          metaEl.textContent = `Source: ${data.result.source || 'vidura'} | Domain: ${data.result.facet_domain}`;
        }
        const thumbEl = document.getElementById('vidura-revealed-thumb');
        if (thumbEl) {
          const extId = data.result.external_id || (data.result.url && data.result.url.match(/(?:v=|youtu\.be\/)([a-zA-Z0-9_-]{11})/)?.[1]);
          if (extId) {
            thumbEl.src = `https://img.youtube.com/vi/${extId}/mqdefault.jpg`;
            thumbEl.style.display = 'block';
          } else {
            thumbEl.style.display = 'none';
          }
        }
      }
    } catch (e) {
      console.warn('Vidura recall error:', e);
    }
  }

  async function loadLifeInstruments() {
    try {
      const resp = await fetch('/api/vidura/instruments');
      if (!resp.ok) return;
      const data = await resp.json();
      if (!data.ok || !data.instruments) return;

      const container = document.getElementById('vidura-instruments-list');
      const badge = document.getElementById('badge-instrument-count');
      if (badge) badge.textContent = `${data.count} Interactive Tools`;
      if (!container) return;

      container.innerHTML = '';
      data.instruments.forEach(inst => {
        const card = document.createElement('div');
        card.className = 'alt-bubble-chip';
        card.style.flexDirection = 'column';
        card.style.alignItems = 'flex-start';
        card.style.gap = '8px';
        card.style.padding = '12px 14px';
        card.style.borderRadius = '12px';

        const extId = inst.external_id || (inst.url && inst.url.match(/(?:v=|youtu\.be\/)([a-zA-Z0-9_-]{11})/)?.[1]);
        const visualBadge = extId
          ? `<img src="https://img.youtube.com/vi/${extId}/mqdefault.jpg" alt="${escapeHtml(inst.title)}" style="width: 100%; height: 110px; object-fit: cover; border-radius: 8px; border: 1px solid rgba(255, 255, 255, 0.08);">`
          : `<div style="display: inline-flex; align-items: center; gap: 6px; font-size: 11px; padding: 4px 8px; background: rgba(139, 120, 246, 0.15); border: 1px solid rgba(139, 120, 246, 0.25); border-radius: 6px; color: var(--accent-primary);"><span style="font-size: 13px;">⚙️</span> Interactive Foundation Instrument</div>`;

        card.innerHTML = `
          ${visualBadge}
          <div style="font-weight: 600; font-size: 13.5px; color: var(--text-primary); line-height: 1.35;">
            ${escapeHtml(inst.title)}
          </div>
          <div style="font-size: 11px; opacity: 0.75; color: var(--text-secondary);">
            Domain: <strong>${escapeHtml(inst.facet_domain || 'general')}</strong> | Effort: <strong>${escapeHtml(inst.facet_effort || '5min')}</strong>
          </div>
          <div style="display: flex; gap: 8px; margin-top: 4px; width: 100%;">
            <a href="${escapeHtml(inst.url)}" target="_blank" class="btn-primary btn-sm" style="text-decoration: none; padding: 4px 10px; font-size: 11.5px; display: inline-flex; align-items: center; gap: 4px;">
              <span>Launch Tool</span> ↗
            </a>
            <button type="button" class="btn-sec btn-sm btn-log-inst" style="padding: 4px 10px; font-size: 11.5px;">
              Log Practice
            </button>
          </div>
        `;

        const logBtn = card.querySelector('.btn-log-inst');
        if (logBtn) {
          logBtn.addEventListener('click', () => {
            logBtn.textContent = 'Logged!';
            logBtn.disabled = true;
            logBtn.style.opacity = '0.6';
          });
        }
        container.appendChild(card);
      });
    } catch (e) {
      console.warn('Instruments load notice:', e);
    }
  }

  function wireViduraControls() {
    const btnNext = document.getElementById('btn-vidura-next');
    if (btnNext) {
      btnNext.addEventListener('click', () => {
        const currentId = currentRecallItem ? currentRecallItem.item_id : null;
        loadDailySurfacingCard(currentId);
        DhritiToast.info('Rotated to next saved study bookmark.');
      });
    }

    const btnMarkReviewed = document.getElementById('btn-vidura-mark-reviewed');
    if (btnMarkReviewed) {
      btnMarkReviewed.addEventListener('click', async () => {
        if (!currentRecallItem) return;
        btnMarkReviewed.textContent = 'Reviewed ✓';
        btnMarkReviewed.disabled = true;
        try {
          await fetch('/api/vidura/recall', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ item_id: currentRecallItem.item_id, answer: 'reviewed' })
          });
          DhritiToast.success('Saved resource marked as reviewed in Vidura ledger.');
        } catch (e) {}
      });
    }

    const btnSaveNote = document.getElementById('btn-vidura-save-note');
    const input = document.getElementById('vidura-recall-input');
    if (btnSaveNote && input) {
      const doSave = async () => {
        if (!currentRecallItem || !input.value.trim()) return;
        try {
          await fetch('/api/vidura/recall', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ item_id: currentRecallItem.item_id, answer: input.value.trim() })
          });
          DhritiToast.success('Reflection logged to Vidura spaced review ledger.');
          input.value = '';
        } catch (e) {}
      };
      btnSaveNote.addEventListener('click', doSave);
      input.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') doSave();
      });
    }

    // YouTube Sync buttons
    const syncButtons = [
      document.getElementById('btn-sync-youtube'),
      document.getElementById('btn-sync-youtube-top')
    ];
    const syncStatus = document.getElementById('sync-youtube-status');

    syncButtons.forEach(btn => {
      if (!btn) return;
      btn.addEventListener('click', async () => {
        btn.disabled = true;
        const originalText = btn.textContent;
        btn.textContent = 'Syncing Queue...';
        if (syncStatus) syncStatus.textContent = 'Executing Vidura YouTube sync in background...';

        try {
          const resp = await fetch('/api/vidura/sync', { method: 'POST' });
          const res = await resp.json();
          if (syncStatus) syncStatus.textContent = res.message || 'Sync started in background.';
          setTimeout(() => {
            btn.disabled = false;
            btn.textContent = originalText;
            loadDailySurfacingCard();
            loadLifeInstruments();
          }, 3500);
        } catch (err) {
          if (syncStatus) syncStatus.textContent = 'Failed to trigger sync: ' + err;
          btn.disabled = false;
          btn.textContent = originalText;
        }
      });
    });
  }

  let cachedYesterdayContract = null;

  function createRitualTargetRow(label = '', kind = 'learning') {
    const row = document.createElement('div');
    row.className = 'ritual-target-row';
    row.style.cssText = 'display: flex; gap: 8px; align-items: center;';
    row.innerHTML = `
      <select class="styled-input ritual-row-kind" style="width: 110px; padding: 8px; font-size: 13px;">
        <option value="code"${kind === 'code' ? ' selected' : ''}>Code (DSA)</option>
        <option value="learning"${kind === 'learning' ? ' selected' : ''}>Learning/Video</option>
        <option value="aptitude"${kind === 'aptitude' ? ' selected' : ''}>Aptitude</option>
      </select>
      <input type="text" class="styled-input ritual-row-label" placeholder="Target description or video URL" value="${label.replace(/"/g, '&quot;')}" style="flex: 1; padding: 8px 10px; font-size: 13px;">
      <button type="button" class="icon-btn btn-remove-row" style="color: var(--text-muted); font-size: 14px; padding: 4px 8px;" title="Remove row">✕</button>
    `;
    row.querySelector('.btn-remove-row').addEventListener('click', () => row.remove());
    return row;
  }

  async function checkRitualState() {
    try {
      const resp = await fetch('/ritual/state');
      if (!resp.ok) return;
      const data = await resp.json();
      if (!data.ok) return;

      const dateEl = document.getElementById('ritual-modal-date');
      if (dateEl) dateEl.textContent = data.date || data.local_date;
      cachedYesterdayContract = data.yesterday;

      const overlay = document.getElementById('ritual-modal-overlay');
      const container = document.getElementById('ritual-targets-container');

      if (!data.sealed) {
        if (overlay) overlay.style.display = 'flex';
        if (container && container.children.length === 0) {
          container.appendChild(createRitualTargetRow('LeetCode Binary Tree Traversals (3 problems)', 'code'));
          container.appendChild(createRitualTargetRow('Kunal Kushwaha Java OOPs Tutorial Lecture 4', 'learning'));
          container.appendChild(createRitualTargetRow('Quantitative Aptitude: Probability & P&C', 'aptitude'));
        }
      } else {
        if (overlay) overlay.style.display = 'none';
        const anchorEl = document.getElementById('tile-anchor-next');
        const deskAnchorEl = document.getElementById('desk-anchor-next');
        if (data.contract_line) {
          if (anchorEl) anchorEl.textContent = data.contract_line;
          if (deskAnchorEl) deskAnchorEl.textContent = data.contract_line;
        }
      }
    } catch (e) {
      console.warn('Ritual check notice:', e);
    }
  }

  function wireMorningRitual() {
    const overlay = document.getElementById('ritual-modal-overlay');
    const closeBtn = document.getElementById('btn-close-ritual');
    if (closeBtn && overlay) {
      closeBtn.addEventListener('click', () => { overlay.style.display = 'none'; });
    }

    const addRowBtn = document.getElementById('btn-ritual-add-row');
    const container = document.getElementById('ritual-targets-container');
    if (addRowBtn && container) {
      addRowBtn.addEventListener('click', () => {
        container.appendChild(createRitualTargetRow('', 'learning'));
      });
    }

    const prefillBtn = document.getElementById('btn-prefill-yesterday');
    if (prefillBtn) {
      prefillBtn.addEventListener('click', () => {
        if (!cachedYesterdayContract) {
          DhritiToast.info('No previous contract found in history.');
          return;
        }
        const lineInput = document.getElementById('ritual-input-line');
        if (lineInput && cachedYesterdayContract.contract_line) {
          lineInput.value = cachedYesterdayContract.contract_line;
        }
        if (container && cachedYesterdayContract.targets) {
          container.innerHTML = '';
          cachedYesterdayContract.targets.forEach(t => {
            const lbl = typeof t === 'string' ? t : (t.label || t.target || '');
            const knd = typeof t === 'object' ? (t.kind || 'learning') : 'learning';
            container.appendChild(createRitualTargetRow(lbl, knd));
          });
        }
      });
    }

    const sealBtn = document.getElementById('btn-seal-contract');
    const statusEl = document.getElementById('ritual-seal-status');
    if (sealBtn) {
      sealBtn.addEventListener('click', async () => {
        const lineInput = document.getElementById('ritual-input-line');
        const contractLine = (lineInput ? lineInput.value : '').trim();
        if (!contractLine) {
          DhritiToast.warn('Please enter a one-line focus contract before sealing.');
          return;
        }

        const rows = container ? container.querySelectorAll('.ritual-target-row') : [];
        const targets = [];
        rows.forEach(r => {
          const k = r.querySelector('.ritual-row-kind').value;
          const l = r.querySelector('.ritual-row-label').value.trim();
          if (l) {
            targets.push({ label: l, kind: k, evidence: { class: 'learning' } });
          }
        });

        if (targets.length === 0) {
          targets.push({ label: contractLine, kind: 'learning', evidence: { class: 'learning' } });
        }

        sealBtn.disabled = true;
        sealBtn.textContent = 'Sealing Cold...';

        try {
          const resp = await fetch('/ritual/seal', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              contract_line: contractLine,
              targets: targets
            })
          });
          const res = await resp.json();
          if (res.ok) {
            if (statusEl) {
              statusEl.style.display = 'block';
              statusEl.textContent = '✓ Contract sealed cold. Sovereign day armed.';
            }
            DhritiToast.success('Daily contract sealed cold. Sovereign day armed.');
            setTimeout(() => {
              if (overlay) overlay.style.display = 'none';
              const anchorEl = document.getElementById('tile-anchor-next');
              const deskAnchorEl = document.getElementById('desk-anchor-next');
              if (anchorEl) anchorEl.textContent = contractLine;
              if (deskAnchorEl) deskAnchorEl.textContent = contractLine;
            }, 1200);
          } else {
            DhritiToast.warn('Failed to seal contract: ' + (res.error || 'unknown'));
            sealBtn.disabled = false;
            sealBtn.textContent = 'Seal Today\'s Contract';
          }
        } catch (err) {
          DhritiToast.warn('Network error sealing contract: ' + err);
          sealBtn.disabled = false;
          sealBtn.textContent = 'Seal Today\'s Contract';
        }
      });
    }
  }

  // --- Decompression UI Updater ---
  function updateDecompressionUI(status) {
    if (!status) return;
    const isActive = !!status.active;
    if (DOM.decompStatusVal) {
      DOM.decompStatusVal.textContent = isActive ? 'Active (Bounded)' : 'Armed on Target Finish';
      DOM.decompStatusVal.style.color = isActive ? '#10b981' : 'inherit';
    }
    if (DOM.decompDurationVal) {
      DOM.decompDurationVal.textContent = isActive ? `${status.remaining_minutes || 0} min remaining` : `${status.window_minutes || 90} min max`;
    }
    if (DOM.decompStrikesVal) {
      DOM.decompStrikesVal.textContent = `${status.strikes || 0} / ${status.max_strikes || 4}`;
    }
    const deskDecompFig = document.getElementById('desk-decomp-figure');
    if (deskDecompFig) {
      deskDecompFig.textContent = isActive ? `${status.remaining_minutes || 0}m Left` : 'Ready';
    }

    // Progressive disclosure of transition controls & progress bar
    if (DOM.btnStartDecomp && DOM.btnEndDecomp) {
      if (isActive) {
        DOM.btnStartDecomp.style.display = 'none';
        DOM.btnEndDecomp.style.display = 'block';
        if (DOM.decompProgressContainer) DOM.decompProgressContainer.style.display = 'block';
        const rem = status.remaining_minutes || 0;
        const total = status.window_minutes || 90;
        const pct = Math.max(0, Math.min(100, Math.round((rem / Math.max(1, total)) * 100)));
        if (DOM.decompProgressBar) DOM.decompProgressBar.style.width = `${pct}%`;
        if (DOM.decompProgressText) DOM.decompProgressText.textContent = `${rem}m remaining`;
      } else {
        DOM.btnStartDecomp.style.display = 'block';
        DOM.btnEndDecomp.style.display = 'none';
        if (DOM.decompProgressContainer) DOM.decompProgressContainer.style.display = 'none';
      }
    }
  }

  // --- Real-time Parking Timeline Loader ---
  async function loadParkingTimeline() {
    try {
      const resp = await fetch('/parking/timeline');
      if (resp.ok) {
        const data = await resp.json();
        const items = data.items || data.timeline || [];
        if (items.length > 0) {
          state.parkingItems = items.map(it => ({
            id: it.id,
            text: it.text || it.question || '',
            age_days: it.age_days || 0,
            type: it.type || (it.sparked_by ? 'spark' : 'curiosity')
          }));
          renderParkingTimeline();
        }
      }
    } catch (e) {
      console.warn('Could not load parking timeline:', e);
    }
  }

  // --- Real-time Life Alternatives Loader ---
  async function loadLifeAltsFromBridge() {
    try {
      const resp = await fetch('/life/list');
      if (resp.ok) {
        const data = await resp.json();
        const items = data.items || data.declarations || [];
        if (items.length > 0) {
          state.lifeAlts = items.map(it => ({
            id: it.id || `life-${Date.now()}`,
            label: it.label || it.name || '',
            category: it.kind || it.category || 'hobby',
            duration: it.duration || 15
          }));
          renderLifeAlts();
        }
      }
    } catch (e) {
      console.warn('Could not load life alts from bridge:', e);
    }
  }

  // --- Sovereign Dashboard Data Synchronization (Package M Truth) ---
  async function syncDashboardTruth() {
    // 1. Fetch real targets from contract
    try {
      const resp = await fetch('/targets');
      if (resp.ok) {
        const data = await resp.json();
        const targets = data.targets || [];
        state.activeTasks = targets.filter(t => !t.claimed).map(t => ({
          id: t.id || `task-${Math.random()}`,
          title: t.label,
          units: t.units || 1.0,
          proof: t.evidence ? t.evidence.class : 'learning',
          done: false,
          is_pivot: t.is_pivot
        }));
        state.completedTasks = targets.filter(t => t.claimed).map(t => ({
          id: t.id,
          title: t.label,
          proof: t.proof || 'sha256:verified',
          timestamp: (t.claimed_at || '').slice(11, 16) || 'Today'
        }));
        renderContractTasks();
        renderCompletedTasks();

        const countEl = document.getElementById('desk-contract-target');
        const subnoteEl = document.getElementById('desk-contract-subnote');
        if (countEl) countEl.textContent = `${targets.length} Target${targets.length === 1 ? '' : 's'}`;
        if (subnoteEl) {
          const verifiedCount = state.completedTasks.length;
          subnoteEl.textContent = `${verifiedCount} verified with machine proof`;
        }

        const tileAnchorNext = document.getElementById('tile-anchor-next');
        const deskAnchorNext = document.getElementById('desk-anchor-next');
        const tileAnchorBlocker = document.getElementById('tile-anchor-blocker');
        const deskAnchorBlocker = document.getElementById('desk-anchor-blocker');
        const tileTargetsList = document.getElementById('tile-targets-list');

        if (state.activeTasks.length > 0) {
          const nextTarget = state.activeTasks.find(t => !t.done) || state.activeTasks[0];
          const nextTitle = nextTarget ? nextTarget.title : 'All targets verified for today.';
          if (tileAnchorNext) tileAnchorNext.textContent = nextTitle;
          if (deskAnchorNext) deskAnchorNext.textContent = nextTitle;
          if (tileAnchorBlocker) tileAnchorBlocker.textContent = 'None recorded';
          if (deskAnchorBlocker) deskAnchorBlocker.textContent = 'None recorded';

          if (tileTargetsList) {
            tileTargetsList.innerHTML = '';
            state.activeTasks.slice(0, 3).forEach(t => {
              const r = document.createElement('div');
              r.className = 'metric-row';
              r.style.marginBottom = '4px';
              r.innerHTML = `
                <span class="metric-label" style="overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 170px;">${escapeHtml(t.title)}</span>
                <span class="card-badge ${t.done ? 'success' : 'info'}">${t.done ? 'verified' : (t.proof || 'learning')}</span>
              `;
              tileTargetsList.appendChild(r);
            });
          }
        } else {
          if (tileAnchorNext) tileAnchorNext.textContent = 'Awaiting daily contract seal';
          if (deskAnchorNext) deskAnchorNext.textContent = 'Awaiting daily contract seal';
          if (tileAnchorBlocker) tileAnchorBlocker.textContent = 'None recorded';
          if (deskAnchorBlocker) deskAnchorBlocker.textContent = 'None recorded';
          if (tileTargetsList) {
            tileTargetsList.innerHTML = '<div style="font-size: 12px; color: var(--text-dim); padding: 8px 0;">Awaiting daily contract seal.</div>';
          }
        }
      }
    } catch (e) {
      console.warn('Could not sync targets:', e);
    }

    // 2. Fetch honest stage ratio
    try {
      const resp = await fetch('/stats/stage_ratio');
      if (resp.ok) {
        const data = await resp.json();
        state.stageRatio = data.stage_ratio || 0.0;
        drawDonutChart();
        const deskStageFig = document.getElementById('desk-stage-figure');
        if (deskStageFig) {
          deskStageFig.textContent = `${data.stage_pct || 0}%`;
        }
      }
    } catch (e) {
      console.warn('Could not sync stage ratio:', e);
    }

    // 3. Fetch unbroken contract streak
    try {
      const resp = await fetch('/stats/streak');
      if (resp.ok) {
        const data = await resp.json();
        const streak = data.streak || 0;
        state.contractStreak = streak;
        const deskStreakFig = document.getElementById('desk-streak-figure');
        const tileStreakFig = document.getElementById('tile-streak-figure');
        const tileStreakBadge = document.getElementById('tile-streak-badge');
        if (deskStreakFig) deskStreakFig.textContent = streak;
        if (tileStreakFig) tileStreakFig.textContent = streak;
        if (tileStreakBadge) tileStreakBadge.textContent = `${streak} Day Streak`;
      }
    } catch (e) {
      console.warn('Could not sync streak:', e);
    }

    // 4. Fetch decompression status
    try {
      const resp = await fetch('/decompression/status');
      if (resp.ok) {
        const decomp = await resp.json();
        updateDecompressionUI(decomp);
      }
    } catch (e) {
      console.warn('Could not sync decompression status:', e);
    }

    // 5. Fetch parking timeline & life alternatives
    await loadParkingTimeline();
    await loadLifeAltsFromBridge();

    // 6. Fetch ledger events & honest analytics
    renderLedgerTable();
    await renderStreakRibbon();
    await renderTopicsView();
  }

  // --- Initialization ---
  function init() {
    window.DhritiState = state;
    initDOM();
    wireEvents();
    wireViduraControls();
    wireMorningRitual();
    updateTimerDisplay();
    updateUnderlayStyles();
    loadGallery();
    drawDonutChart();
    renderParkingTimeline();
    renderLifeAlts();
    loadDailySurfacingCard();
    loadLifeInstruments();
    checkRitualState();
    syncDashboardTruth();
    setInterval(syncDashboardTruth, 15000);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }

})();
