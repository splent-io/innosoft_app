/* Photo viewer for the public site, loaded through the layout.scripts hook.
   See viewer.py.

   It replaces the theme's lightbox (splent_feature_theme's lightbox.js)
   without touching the feature:
   - Clicks on the same images the theme opens are caught in the capture
     phase, before the theme's listener on document, which never sees them.
   - window.splentLightbox is swapped for this viewer's, with the same
     methods (open, close, next, prev, refresh), so the media feature's
     gallery.js (slideshow button, infinite scroll) drives this one.

   Two modes. A photo clicked in the grid or the mosaic opens the plain
   viewer: thumbnails, a click outside the photo closes, a double click or
   tap zooms, a tap on the photo shows or hides the controls.

   The gallery's Slideshow button (or play inside the viewer) switches to
   a mode that plays like social-media stories, until the viewer closes:
   - The photos play by activity of an edition ("InnoSoft Days XIII ·
     Closing Ceremony"), named at the top, one after another. On /media the
     groups come from the server (stories.py), which knows every photo and
     its edition; elsewhere they are the page's photos grouped by title.
   - One progress segment per photo of the activity along the top, as many
     as fit the bar's width (SEGMENT_MIN px each); a longer activity is
     split into even stretches.
   - Press and hold pauses and hides the controls; letting go carries on
     from the same point. The pause button (or the space bar) pauses for good.
   - A tap on the left edge goes back, anywhere else goes forward, and the
     slideshow keeps playing. A sideways swipe does the same, following the
     finger; a swipe down closes.
   - Another tab or window in front pauses it.

   Also: zoom (wheel, pinch, +/- and the buttons) with panning, thumbnails
   while paused, full screen, download (of the original), the photo loaded
   before it is shown (a screen-sized copy of a library upload, display.py,
   or the original when there is none), controls that hide while the mouse is still, and the browser's
   back button closing the viewer (on a phone, back is how people close
   things).

   Accessibility: a named modal dialog, Tab kept inside, focus handed back
   to the photo the reader was on when it closes, the position announced
   while paused, Enter on a gallery link opens it (a keyboard click lands on
   the <a>, not the <img>), and a pause control for the moving slideshow
   (WCAG 2.2.2). */
(() => {
    'use strict';
    if (!document.body.classList.contains('cms-public')) return;

    const script = document.currentScript;
    const L = Object.assign({
        dialog: 'Image viewer', close: 'Close', prev: 'Previous', next: 'Next',
        play: 'Start slideshow', pause: 'Pause slideshow', zoomIn: 'Zoom in',
        zoomOut: 'Zoom out', fullscreen: 'Full screen', exitFullscreen: 'Exit full screen',
        download: 'Download', thumbs: 'Thumbnails', position: 'Photo {n} of {total}',
    }, script ? script.dataset : {});

    // Same images the theme's lightbox opens.
    const IMAGES = '.prose img, img[data-lightbox], [data-lightbox] img, [data-lightbox-gallery] img, .gallery-grid img';
    const GALLERY = '[data-lightbox-gallery], .gallery-grid';
    const IMAGE_HREF = /\.(avif|gif|jpe?g|png|webp|svg)(\?.*)?$/i;
    // A library upload, which has a screen-sized copy (display.py). The
    // imported photos name the site's address in full, so any host is
    // accepted: the server answers 404 for a file it does not have.
    const UPLOAD_PATH = /^\/static\/uploads\/([^/]+\.(?:jpe?g|png|webp))$/i;
    const SLIDE_MS = 4000;
    const MAX_ZOOM = 4;
    const TAP_ZOOM = 2.5;
    const HOLD_MS = 200;       // pressed this long: a hold (pause), not a tap
    const BACK_ZONE = 0.3;     // left share of the photo that goes back
    const SEGMENT_MIN = 6;     // px: the narrowest a progress segment gets
    const SEGMENT_GAP = 2;     // px between segments
    const IDLE_MS = 2500;
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

    const ICON = {
        close: '<path d="M18 6 6 18M6 6l12 12"/>',
        prev: '<path d="m15 18-6-6 6-6"/>',
        next: '<path d="m9 18 6-6-6-6"/>',
        play: '<path d="M7 4.5v15l12-7.5z" fill="currentColor"/>',
        pause: '<path d="M8 5v14M16 5v14" stroke-width="3.5"/>',
        zoomIn: '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4M11 8v6M8 11h6"/>',
        zoomOut: '<circle cx="11" cy="11" r="7"/><path d="m20 20-4-4M8 11h6"/>',
        fullscreen: '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>',
        exitFullscreen: '<path d="M9 4v5H4M15 4v5h5M9 20v-5H4M15 20v-5h5"/>',
        download: '<path d="M12 4v11m-5-5 5 5 5-5M5 20h14"/>',
    };
    const svg = name => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON[name]}</svg>`;
    const esc = text => String(text).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
    const clamp = (value, min, max) => Math.min(max, Math.max(min, value));
    const fullscreenEnabled = !!(document.fullscreenEnabled && document.documentElement.requestFullscreen);

    let root = null;
    let els = {};
    let items = [];
    let index = 0;
    let openedAt = 0;
    let galleryEl = null;
    let opener = null;
    let waitingForMore = false;
    let loadToken = 0;
    let spinnerTimer = null;
    let idleTimer = null;
    let inHistory = false;
    let view = { s: 1, x: 0, y: 0 };

    // Slideshow: playing is the reader's choice (play/pause); held is a
    // finger or the mouse button pressed on the photo. The current photo's
    // time runs only while playing, not held and the page is in front.
    let stories = false;       // the slideshow mode, see the top of the file
    // In that mode: the activities, as ranges of items ({edition, activity,
    // start, end}), and whether items came from the server (every photo,
    // not just the loaded pages).
    let groups = [];
    let fromServer = false;
    let playing = false;
    let held = false;
    let slideTimer = null;
    let slideStart = null;     // when the running stretch began; null when stopped
    let remaining = SLIDE_MS;  // time left for the current photo

    /* ── Reading the page ───────────────────────────────────────────── */

    // Originals whose copy failed: shown as they are from then on.
    const noCopy = new Set();

    // What the viewer shows: the screen-sized copy of a library upload,
    // else the original. The download button keeps the original.
    function viewOf(item) {
        if (!L.displayUrl || noCopy.has(item.src)) return item.src;
        try {
            const match = UPLOAD_PATH.exec(new URL(item.src, location.href).pathname);
            return match ? L.displayUrl + match[1] : item.src;
        } catch (e) {
            return item.src;
        }
    }

    // Resolves once the image is decoded, rejects if it cannot be loaded.
    function loaded(image) {
        return (image.decode ? image.decode() : Promise.reject()).catch(() => new Promise((resolve, reject) => {
            if (image.complete) return image.naturalWidth ? resolve() : reject();
            image.onload = resolve;
            image.onerror = reject;
        }));
    }

    // The full-size file: the wrapping link when it points at an image.
    function sourceOf(img) {
        const link = img.closest('a');
        if (link && IMAGE_HREF.test(link.getAttribute('href') || '')) return link.href;
        return img.currentSrc || img.src;
    }

    function captionOf(img) {
        const caption = img.closest('figure')?.querySelector('figcaption');
        return (caption && caption.textContent.trim()) || img.getAttribute('alt') || img.getAttribute('title') || '';
    }

    function itemOf(img) {
        return {
            el: img,
            src: sourceOf(img),
            thumb: img.currentSrc || img.src,
            alt: img.getAttribute('alt') || '',
            caption: captionOf(img),
        };
    }

    function collect(img) {
        galleryEl = img.closest(GALLERY);
        // Without the copies a looping carousel adds (innonews.js marks
        // them aria-hidden): each photo once, and a click on a copy opens
        // its original.
        const imgs = galleryEl
            ? [...galleryEl.querySelectorAll('img')].filter(i => !i.closest('[aria-hidden="true"]'))
            : [img];
        items = imgs.map(itemOf);
        const src = sourceOf(img);
        index = Math.max(0, imgs.findIndex(i => sourceOf(i) === src));
    }

    const multi = () => items.length > 1;
    const position = i => L.position.replace('{n}', i + 1).replace('{total}', items.length);

    /* ── Building the dialog ────────────────────────────────────────── */

    function button(cls, label, icon, extra = '') {
        return `<button type="button" class="pv__btn ${cls}" aria-label="${esc(label)}" title="${esc(label)}" ${extra}>${svg(icon)}</button>`;
    }

    function build() {
        root = document.createElement('div');
        root.className = 'pv';
        root.tabIndex = -1;
        root.setAttribute('role', 'dialog');
        root.setAttribute('aria-modal', 'true');
        root.setAttribute('aria-label', L.dialog);
        root.innerHTML =
            '<div class="pv__backdrop" aria-hidden="true"></div>' +
            '<div class="pv__progress" aria-hidden="true"></div>' +
            '<div class="pv__top">' +
                '<div class="pv__meta">' +
                    '<span class="pv__group"></span>' +
                    '<span class="pv__counter" aria-hidden="true"></span>' +
                '</div>' +
                '<div class="pv__tools">' +
                    button('pv__zoom-out', L.zoomOut, 'zoomOut') +
                    button('pv__zoom-in', L.zoomIn, 'zoomIn') +
                    button('pv__play', L.play, 'play', 'aria-pressed="false"') +
                    (fullscreenEnabled ? button('pv__fs', L.fullscreen, 'fullscreen') : '') +
                    `<a class="pv__btn pv__download" download aria-label="${esc(L.download)}" title="${esc(L.download)}">${svg('download')}</a>` +
                    button('pv__close', L.close, 'close') +
                '</div>' +
            '</div>' +
            '<div class="pv__stage">' +
                '<img class="pv__img" alt="" draggable="false">' +
                '<span class="pv__spinner" hidden></span>' +
            '</div>' +
            button('pv__nav pv__nav--prev', L.prev, 'prev') +
            button('pv__nav pv__nav--next', L.next, 'next') +
            '<div class="pv__bottom">' +
                '<p class="pv__caption"></p>' +
                `<div class="pv__thumbs" role="group" aria-label="${esc(L.thumbs)}"></div>` +
            '</div>' +
            '<p class="pv__sr" aria-live="polite"></p>';
        const $ = sel => root.querySelector(sel);
        els = {
            backdrop: $('.pv__backdrop'), progress: $('.pv__progress'), counter: $('.pv__counter'),
            group: $('.pv__group'),
            zoomIn: $('.pv__zoom-in'), zoomOut: $('.pv__zoom-out'), play: $('.pv__play'), fs: $('.pv__fs'),
            download: $('.pv__download'), stage: $('.pv__stage'), img: $('.pv__img'),
            spinner: $('.pv__spinner'), caption: $('.pv__caption'), thumbs: $('.pv__thumbs'), live: $('.pv__sr'),
        };
        bindDialog();
    }

    // Parts that only make sense in a gallery, shown or hidden as it grows.
    function syncGalleryParts() {
        root.classList.toggle('pv--single', !multi());
        renderThumbs();
        renderSegments();
    }

    function renderThumbs() {
        els.thumbs.innerHTML = multi() ? items.map((item, i) =>
            `<button type="button" class="pv__thumb" data-index="${i}" tabindex="-1" aria-label="${esc(position(i))}">` +
            `<img src="${esc(item.thumb)}" alt="" loading="lazy" decoding="async"></button>`
        ).join('') : '';
        markThumb();
    }

    function markThumb() {
        const previous = els.thumbs.querySelector('[aria-current]');
        if (previous) {
            previous.removeAttribute('aria-current');
            previous.tabIndex = -1;
        }
        const current = els.thumbs.children[index];
        if (!current) return;
        current.setAttribute('aria-current', 'true');
        current.tabIndex = 0;
        const strip = els.thumbs;
        strip.scrollTo({
            left: current.offsetLeft - strip.clientWidth / 2 + current.offsetWidth / 2,
            behavior: reduceMotion.matches ? 'auto' : 'smooth',
        });
    }

    // The activity the photo i belongs to; the whole list without groups.
    function groupOf(i) {
        return groups.find(g => i >= g.start && i < g.end) || { edition: '', activity: '', start: 0, end: items.length };
    }

    // How many segments fit the bar's width.
    function segmentsThatFit() {
        const width = els.progress.clientWidth || window.innerWidth;
        return Math.max(1, Math.floor((width + SEGMENT_GAP) / (SEGMENT_MIN + SEGMENT_GAP)));
    }

    // One segment per photo of the activity, sized to share the bar. More
    // photos than fit: the activity splits into even stretches (104 photos
    // where 45 fit: three of 35) and the segments are the current stretch's.
    function renderSegments() {
        if (!multi() || !stories) {
            els.progress.innerHTML = '';
            return;
        }
        const g = groupOf(index);
        const size = g.end - g.start;
        const stretch = Math.ceil(size / Math.ceil(size / segmentsThatFit()));
        const start = g.start + Math.floor((index - g.start) / stretch) * stretch;
        const end = Math.min(g.end, start + stretch);
        let html = '';
        for (let i = start; i < end; i++) {
            html += `<span class="pv__seg${i < index ? ' is-done' : ''}${i === index ? ' is-current' : ''}"><i></i></span>`;
        }
        els.progress.innerHTML = html;
    }

    const currentFill = () => els.progress.querySelector('.is-current i');

    /* ── Showing a photo ────────────────────────────────────────────── */

    function show(i, direction = 0) {
        if (!root || !items.length) return;
        if (i >= items.length && !fromServer && galleryEl && galleryEl.getAttribute('data-gallery-next')) {
            // Past the last loaded photo: the gallery fetches the next page
            // and calls next() when it arrives.
            if (!waitingForMore) {
                waitingForMore = true;
                galleryEl.dispatchEvent(new CustomEvent('splent:lightbox:end', { bubbles: true }));
            }
            return;
        }
        waitingForMore = false;
        const before = groupOf(index);
        index = (i + items.length) % items.length;
        const item = items[index];
        const group = groupOf(index);
        const newGroup = stories && group.start !== before.start;
        const token = ++loadToken;
        stopClock();
        remaining = slideMs();
        renderSegments();

        updateMeta();
        els.download.href = item.src;
        els.backdrop.style.backgroundImage = `url(${JSON.stringify(item.thumb)})`;
        // Every few seconds out loud would drown the reader: only when they
        // moved or a new activity starts, not every photo while it plays.
        if (!playing) els.live.textContent = multi() ? `${position(index)}. ${item.caption}` : item.caption;
        else if (newGroup) els.live.textContent = groupLabel(group);
        markThumb();

        // Keep the previous photo, dimmed, until the full-size file is
        // decoded: no blank frame and no jump from a cropped thumbnail.
        root.classList.add('pv--loading');
        clearTimeout(spinnerTimer);
        spinnerTimer = setTimeout(() => { els.spinner.hidden = false; }, 200);
        const full = new Image();
        const view = viewOf(item);
        full.src = view;
        const reveal = src => {
            if (token !== loadToken || !root) return;
            clearTimeout(spinnerTimer);
            els.spinner.hidden = true;
            root.classList.remove('pv--loading');
            resetZoom(false);
            els.img.src = src;
            els.img.alt = item.alt;
            if (direction && !reduceMotion.matches && els.img.animate) {
                // A new activity comes in from further, like turning a page.
                els.img.animate(newGroup ? [
                    { opacity: 0, transform: `translateX(${direction * 140}px) scale(.92)` },
                    { opacity: 1, transform: 'none' },
                ] : [
                    { opacity: 0, transform: `translateX(${direction * 48}px)` },
                    { opacity: 1, transform: 'none' },
                ], { duration: newGroup ? 380 : 260, easing: 'cubic-bezier(.2,.7,.2,1)' });
            }
            preload(index + 1);
            preload(index - 1);
            // The photo's time starts once it is on screen.
            if (playing) startFill();
            runClock();
        };
        loaded(full).then(() => reveal(view), () => {
            if (view === item.src) return reveal(item.src);
            // No copy of this one: the original, as before display.py.
            noCopy.add(item.src);
            const original = new Image();
            original.src = item.src;
            loaded(original).then(() => reveal(item.src), () => reveal(item.src));
        });
    }

    const groupLabel = g => [g.edition, g.activity].filter(Boolean).join(' · ');

    // Counter, caption and, in stories mode, the activity's name. There the
    // name goes first (the edition's for its loose photos), with the edition
    // and the count within the activity under it, and a caption that only
    // repeats the name is left out.
    function updateMeta() {
        const item = items[index];
        const g = groupOf(index);
        const inGroup = stories && groups.length;
        const name = inGroup ? (g.activity || g.edition) : '';
        els.group.textContent = name;
        const count = !multi() ? ''
            : inGroup ? `${index - g.start + 1} / ${g.end - g.start}` : `${index + 1} / ${items.length}`;
        els.counter.textContent = inGroup && g.activity && g.edition ? `${g.edition} · ${count}` : count;
        const caption = inGroup && item.caption === g.activity ? '' : item.caption;
        els.caption.textContent = caption;
        els.caption.hidden = !caption;
    }

    function preload(i) {
        if (!multi()) return;
        const image = new Image();
        image.src = viewOf(items[(i + items.length) % items.length]);
    }

    // Moving by hand keeps a playing slideshow playing, as stories do.
    function go(step) {
        if (!multi()) return;
        show(index + step, Math.sign(step));
    }

    /* ── Slideshow clock ────────────────────────────────────────────── */

    function slideMs() {
        // A gallery may set its own pace (data-slideshow-ms, editable in the
        // media settings).
        return parseInt(galleryEl && galleryEl.getAttribute('data-slideshow-ms'), 10) || SLIDE_MS;
    }

    // The current segment fills over the photo's whole time; pausing the
    // CSS animation freezes it where the clock stopped.
    function startFill() {
        const fill = currentFill();
        if (!fill || fill.style.animationName) return;
        fill.style.animation = `pv-progress ${slideMs()}ms linear forwards`;
        fill.style.animationPlayState = 'paused';
    }

    function runClock() {
        if (!root || !playing || held || document.hidden || slideStart !== null || root.classList.contains('pv--loading')) return;
        slideStart = performance.now();
        slideTimer = setTimeout(() => show(index + 1, 1), remaining);
        const fill = currentFill();
        if (fill) fill.style.animationPlayState = 'running';
    }

    function stopClock() {
        clearTimeout(slideTimer);
        if (slideStart !== null) remaining = Math.max(0, remaining - (performance.now() - slideStart));
        slideStart = null;
        const fill = root && currentFill();
        if (fill) fill.style.animationPlayState = 'paused';
    }

    function setPlaying(on) {
        playing = on && multi();
        root.classList.toggle('pv--playing', playing);
        els.play.innerHTML = svg(playing ? 'pause' : 'play');
        els.play.setAttribute('aria-pressed', String(playing));
        els.play.setAttribute('aria-label', playing ? L.pause : L.play);
        els.play.title = playing ? L.pause : L.play;
    }

    /* ── Stories: the photos by activity ────────────────────────────── */

    // The page's photos grouped by title, the same rule as stories.py
    // without editions: a title several photos share is an activity, the
    // rest go together.
    function groupsFromPage(list) {
        const byCaption = new Map();
        list.forEach(item => {
            const key = item.caption || '';
            if (!byCaption.has(key)) byCaption.set(key, []);
            byCaption.get(key).push(item);
        });
        const result = [];
        let loose = null;
        byCaption.forEach((members, caption) => {
            if (caption && members.length > 1) {
                result.push({ edition: '', activity: caption, items: members });
            } else {
                if (!loose) {
                    loose = { edition: '', activity: '', items: [] };
                    result.push(loose);
                }
                loose.items.push(...members);
            }
        });
        return result;
    }

    // stories.py's groups, with each photo tied to its thumbnail on the
    // page when it is loaded (focus goes back to it on closing).
    function groupsFromServer(data) {
        const onPage = new Map();
        if (galleryEl) galleryEl.querySelectorAll('img').forEach(img => onPage.set(sourceOf(img), img));
        return data.map(g => ({
            edition: g.edition || '',
            activity: g.activity || '',
            items: g.items.map(p => {
                const src = new URL(p.src, location.href).href;
                return { el: onPage.get(src) || null, src, thumb: new URL(p.thumb || p.src, location.href).href, alt: p.caption || '', caption: p.caption || '' };
            }),
        }));
    }

    function applyGroups(list, keepSrc) {
        items = [];
        groups = [];
        list.forEach(g => {
            if (!g.items.length) return;
            groups.push({ edition: g.edition, activity: g.activity, start: items.length, end: items.length + g.items.length });
            items.push(...g.items);
        });
        const at = keepSrc ? items.findIndex(item => item.src === keepSrc) : 0;
        index = Math.max(0, at);
    }

    // Into stories mode. On /media (the gallery that pages, marked
    // data-gallery-next) the server's groups; elsewhere, or if the request
    // fails, the page's. fromStart: the gallery's Slideshow button, which
    // plays from the first activity rather than from the photo on screen.
    function enterStories(fromStart) {
        if (stories || !multi()) return Promise.resolve();
        stories = true;
        root.classList.add('pv--stories');
        const keep = fromStart ? null : items[index] && items[index].src;
        const remote = L.storiesUrl && galleryEl && galleryEl.hasAttribute('data-gallery-next');
        const pageGroups = () => groupsFromPage(items);
        const load = remote
            ? fetch(L.storiesUrl, { headers: { Accept: 'application/json' } })
                .then(r => (r.ok ? r.json() : Promise.reject(r.status)))
                .then(data => {
                    fromServer = true;
                    return groupsFromServer(data.groups || []);
                })
                .catch(() => pageGroups())
            : Promise.resolve(pageGroups());
        els.spinner.hidden = false;
        return load.then(list => {
            if (!root) return;
            els.spinner.hidden = true;
            applyGroups(list, keep);
            if (!multi()) fromServer = false;
            syncGalleryParts();
            show(index);
        });
    }

    function startSlideshow(fromStart) {
        if (!root || !multi()) return;
        setPlaying(true);
        enterStories(fromStart).then(() => {
            if (!root || !playing) return;
            startFill();
            runClock();
        });
    }

    function stopSlideshow() {
        if (!root || !playing) return;
        stopClock();
        setPlaying(false);
        const item = items[index];
        els.live.textContent = `${position(index)}. ${item ? item.caption : ''}`;
    }

    const toggleSlideshow = () => (playing ? stopSlideshow() : startSlideshow(false));

    // Press and hold: a pause that lasts as long as the press.
    function setHeld(on) {
        if (!root || held === on) return;
        held = on;
        root.classList.toggle('pv--held', on);
        if (on) stopClock();
        else runClock();
    }

    document.addEventListener('visibilitychange', () => {
        if (!root) return;
        if (document.hidden) stopClock();
        else runClock();
    });

    /* ── Zoom and pan ───────────────────────────────────────────────── */

    // The picture's box (the <img> fills it, object-fit: contain) and the
    // size the picture is drawn at inside it, before zooming.
    function geometry() {
        const img = els.img;
        const stage = els.stage.getBoundingClientRect();
        const bw = img.offsetWidth;
        const bh = img.offsetHeight;
        const nw = img.naturalWidth || bw;
        const nh = img.naturalHeight || bh;
        const fit = Math.min(bw / nw, bh / nh) || 1;
        return {
            left: stage.left, width: stage.width,
            cx: stage.left + img.offsetLeft + bw / 2,
            cy: stage.top + img.offsetTop + bh / 2,
            bw, bh, dw: nw * fit, dh: nh * fit,
        };
    }

    function clampPan() {
        const g = geometry();
        const maxX = Math.max(0, (g.dw * view.s - g.bw) / 2);
        const maxY = Math.max(0, (g.dh * view.s - g.bh) / 2);
        view.x = clamp(view.x, -maxX, maxX);
        view.y = clamp(view.y, -maxY, maxY);
    }

    function applyView(animate) {
        const img = els.img;
        img.style.transition = animate && !reduceMotion.matches ? 'transform .22s ease' : 'none';
        img.style.transform = view.s === 1 && !view.x && !view.y ? '' : `translate(${view.x}px, ${view.y}px) scale(${view.s})`;
        const zoomed = view.s > 1.01;
        root.classList.toggle('pv--zoomed', zoomed);
        els.zoomOut.disabled = !zoomed;
        els.zoomIn.disabled = view.s >= MAX_ZOOM - 0.01;
    }

    // Zoom to scale s keeping the point (px, py) of the screen still.
    function zoomTo(s, px, py, animate) {
        const g = geometry();
        if (px === undefined) { px = g.cx; py = g.cy; }
        const next = clamp(s, 1, MAX_ZOOM);
        const lx = (px - g.cx - view.x) / view.s;
        const ly = (py - g.cy - view.y) / view.s;
        view = { s: next, x: px - g.cx - next * lx, y: py - g.cy - next * ly };
        if (next === 1) view = { s: 1, x: 0, y: 0 };
        clampPan();
        applyView(animate);
        // Looking closely at a photo: it should not move on.
        if (next > 1) stopSlideshow();
    }

    function resetZoom(animate) {
        view = { s: 1, x: 0, y: 0 };
        applyView(animate);
    }

    /* ── Pointer: tap zones, hold, swipe, pan, pinch ────────────────── */

    const pointers = new Map();
    let gesture = null;
    let holdTimer = null;

    function startGesture(e) {
        const [a, b] = [...pointers.values()];
        clearTimeout(holdTimer);
        if (b) {
            setHeld(false);
            gesture = { type: 'pinch', s: view.s, dist: Math.hypot(a.x - b.x, a.y - b.y) || 1 };
            return;
        }
        gesture = {
            type: view.s > 1.01 ? 'pan' : 'swipe',
            x0: a.x, y0: a.y, vx: view.x, vy: view.y, t0: performance.now(),
            moved: false, axis: null, held: false,
        };
        if (gesture.type === 'swipe' && stories) {
            const g = gesture;
            holdTimer = setTimeout(() => {
                if (gesture !== g || g.moved) return;
                g.held = true;
                setHeld(true);
            }, HOLD_MS);
        }
    }

    function onPointerDown(e) {
        if (e.button > 0 || e.target.closest('button, a')) return;
        els.stage.setPointerCapture(e.pointerId);
        pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
        if (pointers.size > 2) return;
        startGesture(e);
    }

    function onPicture(px, py) {
        const g = geometry();
        return Math.abs(px - g.cx - view.x) <= g.dw * view.s / 2 && Math.abs(py - g.cy - view.y) <= g.dh * view.s / 2;
    }

    function cursorAt(x, y) {
        if (view.s > 1.01) return 'grab';
        if (!stories) return onPicture(x, y) ? 'zoom-in' : 'zoom-out';
        if (!multi()) return 'default';
        const g = geometry();
        return x < g.left + g.width * BACK_ZONE ? 'w-resize' : 'e-resize';
    }

    function onPointerMove(e) {
        if (e.pointerType === 'mouse' && !pointers.size) els.stage.style.cursor = cursorAt(e.clientX, e.clientY);
        if (!pointers.has(e.pointerId) || !gesture) return;
        pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });

        if (gesture.type === 'pinch') {
            const [a, b] = [...pointers.values()];
            if (!b) return;
            const dist = Math.hypot(a.x - b.x, a.y - b.y);
            zoomTo(gesture.s * dist / gesture.dist, (a.x + b.x) / 2, (a.y + b.y) / 2, false);
            return;
        }
        const dx = e.clientX - gesture.x0;
        const dy = e.clientY - gesture.y0;
        if (!gesture.moved && Math.hypot(dx, dy) > 8) {
            gesture.moved = true;
            clearTimeout(holdTimer);
        }
        if (!gesture.moved) return;

        if (gesture.type === 'pan') {
            els.stage.style.cursor = 'grabbing';
            view.x = gesture.vx + dx;
            view.y = gesture.vy + dy;
            clampPan();
            applyView(false);
            return;
        }
        gesture.axis = gesture.axis || (Math.abs(dx) > Math.abs(dy) ? 'x' : 'y');
        els.img.style.transition = 'none';
        if (gesture.axis === 'x' && multi()) {
            els.img.style.transform = `translateX(${dx}px)`;
        } else if (gesture.axis === 'y' && dy > 0) {
            els.img.style.transform = `translateY(${dy}px) scale(${1 - Math.min(dy, 400) / 2000})`;
            root.style.setProperty('--pv-fade', String(1 - Math.min(dy, 400) / 500));
        }
    }

    function onPointerUp(e) {
        if (!pointers.has(e.pointerId)) return;
        pointers.delete(e.pointerId);
        clearTimeout(holdTimer);
        const g = gesture;
        if (!g) return;

        if (g.type === 'pinch') {
            if (view.s < 1.05) resetZoom(true);
            // One finger still down: carry on panning from where it is.
            gesture = null;
            if (pointers.size === 1) startGesture(e);
            return;
        }
        gesture = null;
        setHeld(false);
        root.style.removeProperty('--pv-fade');
        if (e.type === 'pointercancel') { applyView(true); return; }

        const dx = e.clientX - g.x0;
        const dy = e.clientY - g.y0;
        const dt = Math.max(1, performance.now() - g.t0);
        if (g.moved) {
            if (g.type === 'swipe' && g.axis === 'x' && multi() && (Math.abs(dx) > 60 || Math.abs(dx) / dt > 0.5)) {
                go(dx < 0 ? 1 : -1);
            } else if (g.type === 'swipe' && g.axis === 'y' && (dy > 110 || dy / dt > 0.6)) {
                close();
            } else {
                applyView(true);
            }
            return;
        }
        // A hold only paused; letting go is not a tap.
        if (g.held) return;
        if (stories) onStoryTap(e.clientX);
        else onTap(e.clientX, e.clientY, e.pointerType);
    }

    // Plain viewer. One tap waits a moment in case it becomes a double tap
    // (zoom).
    let lastTap = null;
    let tapTimer = null;

    function onTap(x, y, pointerType) {
        const now = performance.now();
        if (lastTap && now - lastTap.t < 300 && Math.hypot(x - lastTap.x, y - lastTap.y) < 30) {
            clearTimeout(tapTimer);
            lastTap = null;
            if (view.s > 1.01) resetZoom(true);
            else if (onPicture(x, y)) zoomTo(TAP_ZOOM, x, y, true);
            return;
        }
        lastTap = { t: now, x, y };
        const picture = onPicture(x, y);
        tapTimer = setTimeout(() => {
            lastTap = null;
            if (!root) return;
            // Outside the photo: close. On it, a finger shows or hides the
            // controls; a mouse has the cursor and the hover for that.
            if (!picture) close();
            else if (pointerType !== 'mouse') root.classList.toggle('pv--bare');
        }, 280);
    }

    // Stories: left edge back, anywhere else forward, at once. Zoomed in:
    // back to the whole photo first.
    function onStoryTap(x) {
        if (view.s > 1.01) {
            resetZoom(true);
            return;
        }
        if (!multi()) return;
        const g = geometry();
        go(x < g.left + g.width * BACK_ZONE ? -1 : 1);
    }

    function onWheel(e) {
        e.preventDefault();
        const delta = e.deltaY * (e.deltaMode === 1 ? 40 : 1);
        zoomTo(view.s * Math.exp(-delta * 0.0015), e.clientX, e.clientY, false);
    }

    /* ── Controls that hide while the mouse is still ────────────────── */

    function wake(e) {
        if (!root) return;
        root.classList.remove('pv--bare');
        clearTimeout(idleTimer);
        // Not while the pointer is over a control or a key put focus on one.
        if (e && e.target.closest && e.target.closest('.pv__top, .pv__bottom, .pv__nav')) return;
        if (root.querySelector(':focus-visible')) return;
        idleTimer = setTimeout(() => root && root.classList.add('pv--bare'), IDLE_MS);
    }

    /* ── Full screen ────────────────────────────────────────────────── */

    function toggleFullscreen() {
        if (!fullscreenEnabled) return;
        if (document.fullscreenElement) document.exitFullscreen();
        else root.requestFullscreen().catch(() => {});
    }

    function onFullscreenChange() {
        if (!els.fs) return;
        const on = document.fullscreenElement === root;
        const label = on ? L.exitFullscreen : L.fullscreen;
        els.fs.innerHTML = svg(on ? 'exitFullscreen' : 'fullscreen');
        els.fs.setAttribute('aria-label', label);
        els.fs.title = label;
    }

    /* ── Keyboard ───────────────────────────────────────────────────── */

    function onKey(e) {
        if (!root || e.altKey || e.ctrlKey || e.metaKey) return;
        wake();
        const onControl = e.target.closest && e.target.closest('button, a');
        switch (e.key) {
        case 'Escape':
            e.preventDefault();
            if (view.s > 1.01) resetZoom(true);
            else close();
            break;
        case 'ArrowRight':
        case 'ArrowLeft':
            if (!multi()) return;
            e.preventDefault();
            go(e.key === 'ArrowRight' ? 1 : -1);
            break;
        case 'Home':
        case 'End':
            if (!multi()) return;
            e.preventDefault();
            show(e.key === 'Home' ? 0 : items.length - 1, e.key === 'Home' ? -1 : 1);
            break;
        case '+':
        case '=':
            e.preventDefault();
            zoomTo(view.s * 1.5, undefined, undefined, true);
            break;
        case '-':
            e.preventDefault();
            zoomTo(view.s / 1.5, undefined, undefined, true);
            break;
        case '0':
            resetZoom(true);
            break;
        case ' ':
            if (onControl || !multi()) return;
            e.preventDefault();
            toggleSlideshow();
            break;
        case 'f':
        case 'F':
            toggleFullscreen();
            break;
        case 'Tab':
            trapTab(e);
            break;
        default:
        }
    }

    function trapTab(e) {
        const focusable = [...root.querySelectorAll('button, a[href], [tabindex]:not([tabindex="-1"])')]
            .filter(el => !el.disabled && el.getClientRects().length);
        if (!focusable.length) return;
        const first = focusable[0];
        const last = focusable[focusable.length - 1];
        const inside = root.contains(document.activeElement) && document.activeElement !== root;
        if (e.shiftKey && (!inside || document.activeElement === first)) {
            e.preventDefault();
            last.focus();
        } else if (!e.shiftKey && (!inside || document.activeElement === last)) {
            e.preventDefault();
            first.focus();
        }
    }

    /* ── Wiring ─────────────────────────────────────────────────────── */

    function bindDialog() {
        root.addEventListener('click', e => {
            const t = e.target;
            if (t.closest('.pv__close')) close();
            else if (t.closest('.pv__nav--prev')) go(-1);
            else if (t.closest('.pv__nav--next')) go(1);
            else if (t.closest('.pv__play')) toggleSlideshow();
            else if (t.closest('.pv__zoom-in')) zoomTo(view.s * 1.5, undefined, undefined, true);
            else if (t.closest('.pv__zoom-out')) zoomTo(view.s / 1.5, undefined, undefined, true);
            else if (t.closest('.pv__fs')) toggleFullscreen();
            else if (t.closest('.pv__thumb')) {
                const i = Number(t.closest('.pv__thumb').dataset.index);
                if (i !== index) show(i, Math.sign(i - index));
            }
        });
        const stage = els.stage;
        stage.addEventListener('pointerdown', onPointerDown);
        stage.addEventListener('pointermove', onPointerMove);
        stage.addEventListener('pointerup', onPointerUp);
        stage.addEventListener('pointercancel', onPointerUp);
        stage.addEventListener('wheel', onWheel, { passive: false });
        // A long press on a phone would open the image's menu.
        stage.addEventListener('contextmenu', e => e.preventDefault());
        root.addEventListener('mousemove', wake);
        // The size the picture is drawn at changes with the window.
        window.addEventListener('resize', onResize);
    }

    function onResize() {
        if (!root) return;
        clampPan();
        applyView(false);
        // As many segments as the new width holds.
        if (stories) keepingFill(renderSegments);
    }

    // Redraw the segments with ``redraw``; the current photo's segment
    // picks up its fill where it was.
    function keepingFill(redraw) {
        const fill = currentFill();
        const filling = !!(fill && fill.style.animationName);
        const elapsed = slideMs() - remaining + (slideStart !== null ? performance.now() - slideStart : 0);
        redraw();
        const again = currentFill();
        if (again && filling) {
            again.style.animation = `pv-progress ${slideMs()}ms linear ${-elapsed}ms forwards`;
            again.style.animationPlayState = slideStart !== null ? 'running' : 'paused';
        }
    }

    function lockScroll(on) {
        const body = document.body;
        if (on) {
            const scrollbar = window.innerWidth - document.documentElement.clientWidth;
            if (scrollbar > 0) body.style.paddingRight = `${scrollbar}px`;
        } else {
            body.style.paddingRight = '';
        }
        // The theme's class: overflow hidden on <body>.
        body.classList.toggle('lightbox-open', on);
    }

    /* opts.play: true opens the slideshow (stories) mode, playing; the
       gallery's Slideshow button passes it. Without it, the plain viewer. */
    function open(img, opts = {}) {
        if (!img) return;
        if (!root) {
            const active = document.activeElement;
            opener = active && active !== document.body ? active : (img.closest('a') || img);
            build();
            document.body.appendChild(root);
            document.addEventListener('keydown', onKey);
            document.addEventListener('fullscreenchange', onFullscreenChange);
            lockScroll(true);
            try {
                history.pushState(Object.assign({}, history.state, { photoViewer: true }), '');
                inHistory = true;
            } catch (err) { inHistory = false; }
        }
        collect(img);
        openedAt = index;
        held = false;
        stories = false;
        groups = [];
        fromServer = false;
        root.classList.remove('pv--stories');
        setPlaying(false);
        syncGalleryParts();
        resetZoom(false);
        show(index);
        root.focus({ preventScroll: true });
        wake();
        if (opts.play) startSlideshow(true);
    }

    function teardown() {
        if (!root) return;
        stopClock();
        clearTimeout(spinnerTimer);
        clearTimeout(idleTimer);
        clearTimeout(holdTimer);
        clearTimeout(tapTimer);
        if (document.fullscreenElement === root) document.exitFullscreen().catch(() => {});
        document.removeEventListener('keydown', onKey);
        document.removeEventListener('fullscreenchange', onFullscreenChange);
        window.removeEventListener('resize', onResize);
        root.remove();
        lockScroll(false);
        // Back to the photo the reader ended on, if it moved; that also
        // scrolls the page to it after a long slideshow.
        const current = items[index] && items[index].el;
        const target = galleryEl && (index !== openedAt || stories) && current && current.isConnected
            ? (current.closest('a') || current) : opener;
        root = null;
        els = {};
        items = [];
        galleryEl = null;
        playing = false;
        stories = false;
        groups = [];
        fromServer = false;
        held = false;
        waitingForMore = false;
        pointers.clear();
        gesture = null;
        if (target && target.isConnected && target.focus) target.focus({ preventScroll: target === opener });
        opener = null;
    }

    function close() {
        if (!root) return;
        teardown();
        if (inHistory) {
            inHistory = false;
            history.back();
        }
    }

    // Back button (or a phone's back gesture) closes the viewer.
    window.addEventListener('popstate', () => {
        if (!root || !inHistory) return;
        inHistory = false;
        teardown();
    });

    // Re-read the open gallery (infinite scroll appended a page of photos);
    // the current photo keeps its place.
    function refresh() {
        if (!root || !galleryEl) return;
        if (stories) {
            // The stories keep their own order; only tie the new thumbnails.
            const onPage = new Map();
            galleryEl.querySelectorAll('img').forEach(img => onPage.set(sourceOf(img), img));
            items.forEach(item => { item.el = onPage.get(item.src) || item.el; });
            return;
        }
        const current = items[index] && items[index].src;
        items = [...galleryEl.querySelectorAll('img')].map(itemOf);
        index = Math.max(0, items.findIndex(item => item.src === current));
        keepingFill(syncGalleryParts);
        updateMeta();
    }

    window.splentLightbox = {
        open,
        close,
        next: () => show(index + 1, 1),
        prev: () => show(index - 1, -1),
        refresh,
    };

    // Capture phase on window: runs before the theme's listener on
    // document, which then never hears of the click.
    window.addEventListener('click', e => {
        if (e.defaultPrevented || e.button !== 0 || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
        const target = e.target;
        if (!target.closest || target.closest('.pv')) return;
        let img = target.closest(IMAGES);
        const link = target.closest('a[href]');
        // Enter on a gallery link: the click lands on the <a>.
        if (!img && link) {
            const inner = link.querySelector('img');
            if (inner && inner.matches(IMAGES)) img = inner;
        }
        if (!img) return;
        const wrapping = img.closest('a');
        // An image that links somewhere else keeps its link.
        if (wrapping && !IMAGE_HREF.test(wrapping.getAttribute('href') || '')) return;
        e.preventDefault();
        e.stopPropagation();
        open(img);
    }, true);
})();
