/* The homepage hero's stages, in one place that slides from one to the next
 * (templates/editions/hooks/home_hero.html; homepage only, see hooks.py):
 *
 * 1. The countdown, until the first event starts.
 * 2. InnoNews: once the countdown reaches zero (the event has started), the
 *    counter slides left and a news-style panel slides in from the right, the
 *    next event large on top, the ones after it in a carousel below.
 * 3. The thank-you: once the last event (the closing ceremony) is over,
 *    whatever is showing slides out and "¡Muchas (inno)gracias!" comes in,
 *    with a carousel of the edition's photos, confetti, and the hero's
 *    "See the programme" turned into "See the photos" (farewell.py). A page
 *    loaded after the ceremony gets it from the server already.
 *
 * The events come in a JSON block with their local start time. Which ones
 * are still ahead, and the "in 2 hours / tomorrow / in 3 days" labels, are
 * worked out here and refreshed every 30 seconds, so a page left open keeps
 * up. Labels come from Intl.RelativeTimeFormat in the page's language.
 *
 * Page loaded with the counter already at zero: the switch happens after a
 * short pause, so the 00:00:00 is seen. Counter reaching zero with the page
 * open: the switch plus confetti (confetti.js). With reduced motion there is
 * no slide, only the swap.
 */
(() => {
    const stage = document.querySelector('.innonews-stage');
    if (!stage) return;
    const countdown = stage.querySelector('.countdown[data-target]');
    const news = stage.querySelector('[data-news]');
    const thanks = stage.querySelector('[data-thanks]');
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const SWAP_MS = 1600;
    const timeOf = value => {
        const time = new Date(value || '').getTime();
        return Number.isNaN(time) ? null : time;
    };

    const el = (tag, className, text) => {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (text) node.textContent = text;
        return node;
    };

    /* ── Carousel ─────────────────────────────────────────────────────── */

    // A carousel scrolls on its own, as a news ticker, and loops: the items
    // are repeated once (hidden from screen readers and the keyboard) and
    // the scroll jumps back by one round when it reaches the copies. It stops
    // under the mouse, with focus inside, with the pause button, for a few
    // seconds after the reader scrolls it, and never moves with reduced
    // motion. Returns reset(), to call once the items are in place and the
    // rail is on screen.
    const SPEED = 45; // px per second
    function carousel(rail) {
        const track = rail.querySelector('[data-track]');
        const pauseButton = rail.querySelector('[data-pause]');
        let round = 0;
        let position = 0;
        let hovered = false;
        let focused = false;
        let held = false;
        let restUntil = 0;
        let ticking = false;

        const reset = () => {
            track.querySelectorAll('[data-copy]').forEach(node => node.remove());
            track.scrollLeft = 0;
            position = 0;
            round = 0;
            const items = [...track.children];
            if (reduced || !items.length || track.scrollWidth <= track.clientWidth) {
                pauseButton.hidden = true;
                return;
            }
            pauseButton.hidden = false;
            for (const item of items) {
                const copy = item.cloneNode(true);
                copy.dataset.copy = '';
                copy.setAttribute('aria-hidden', 'true');
                copy.querySelectorAll('a').forEach(a => a.setAttribute('tabindex', '-1'));
                track.append(copy);
            }
            round = track.children[items.length].offsetLeft - items[0].offsetLeft;
            if (!ticking) {
                ticking = true;
                requestAnimationFrame(tick);
            }
        };
        const wrap = () => {
            if (!round) return;
            if (track.scrollLeft >= round) track.scrollLeft -= round;
            position = track.scrollLeft;
        };
        const rest = () => { restUntil = performance.now() + 4000; };

        let previous = 0;
        const tick = now => {
            const step = previous ? Math.min(now - previous, 100) / 1000 : 0;
            previous = now;
            const still = !round || hovered || focused || held || document.hidden || now < restUntil;
            if (still) {
                position = track.scrollLeft;
            } else {
                // Kept as a float: scrollLeft may round small steps away.
                position += SPEED * step;
                if (position >= round) position -= round;
                track.scrollLeft = position;
            }
            requestAnimationFrame(tick);
        };
        rail.addEventListener('mouseenter', () => { hovered = true; });
        rail.addEventListener('mouseleave', () => { hovered = false; wrap(); });
        rail.addEventListener('focusin', () => { focused = true; });
        rail.addEventListener('focusout', event => {
            if (!rail.contains(event.relatedTarget)) { focused = false; wrap(); }
        });
        track.addEventListener('touchstart', rest, { passive: true });
        track.addEventListener('wheel', rest, { passive: true });
        pauseButton.addEventListener('click', () => {
            held = !held;
            pauseButton.setAttribute('aria-pressed', String(held));
            pauseButton.innerHTML = held ? '&#9654;' : '&#10073;&#10073;';
        });
        rail.querySelectorAll('[data-step]').forEach(button => {
            button.addEventListener('click', () => {
                const item = track.querySelector('.innonews__item');
                const step = item ? item.getBoundingClientRect().width + 16 : track.clientWidth;
                const direction = Number(button.dataset.step);
                rest();
                // Round the loop first, so both arrows always have room.
                if (round && direction < 0 && track.scrollLeft < step) track.scrollLeft += round;
                if (round && direction > 0 && track.scrollLeft >= round) track.scrollLeft -= round;
                track.scrollBy({ left: direction * step, behavior: reduced ? 'auto' : 'smooth' });
            });
        });
        return reset;
    }

    /* ── Switching stages ─────────────────────────────────────────────── */

    // The countdown slides left while the news panel enters from the right. The
    // stage's height goes from one to the other, so what comes after it (the
    // hero's buttons) slides instead of jumping. `fill` puts `to`'s content
    // in once it is displayed, before its height is measured.
    function swap(from, to, fill) {
        const before = stage.offsetHeight;
        const padding = from ? before - from.offsetHeight : 0;
        const sliding = !reduced && from && !from.hidden;
        if (sliding) {
            // Commit the current height before revealing the taller panel.
            // Otherwise its first layout can briefly push everything down.
            stage.style.height = `${before}px`;
            stage.classList.add('is-switching');
            void stage.offsetHeight;
        }
        to.hidden = false;
        if (fill) fill();
        if (!sliding) {
            if (from) from.hidden = true;
            to.classList.add('is-on');
            return;
        }
        const after = to.offsetHeight + padding;
        // Next frame, so `to` starts to the right and slides in.
        requestAnimationFrame(() => requestAnimationFrame(() => {
            stage.style.height = `${after}px`;
            from.classList.remove('is-on');
            from.classList.add('is-leaving');
            to.classList.add('is-on');
        }));
        setTimeout(() => {
            from.hidden = true;
            from.classList.remove('is-leaving');
            stage.style.height = '';
            stage.classList.remove('is-switching');
        }, SWAP_MS);
    }

    const visible = () => [countdown, news, thanks].find(node => node && !node.hidden) || null;

    /* ── 3. The thank-you ─────────────────────────────────────────────── */

    const thanksAt = thanks ? timeOf(thanks.dataset.at) : null;
    const thanksRail = thanks && thanks.querySelector('.innonews__rail');
    const resetPhotos = thanksRail ? carousel(thanksRail) : () => {};
    let thanked = Boolean(thanks && !thanks.hidden);
    const thanksDue = () => thanksAt !== null && Date.now() >= thanksAt;

    // The hero as the server renders it after the ceremony: registration
    // gone, "See the programme" now "See the photos".
    function thankButtons() {
        const hero = stage.closest('.hero--edition');
        if (!hero) return;
        hero.querySelectorAll('[data-thanks-hide]').forEach(node => node.remove());
        hero.querySelectorAll('.hero-actions [data-thanks-href]').forEach(link => {
            link.href = link.dataset.thanksHref;
            link.textContent = link.dataset.thanksLabel;
            link.classList.replace('btn-ghost', 'btn-primary');
        });
    }

    function thank(live) {
        if (thanked || !thanks) return;
        thanked = true;
        if (live && window.innosoftConfetti) window.innosoftConfetti();
        thankButtons();
        swap(visible(), thanks, resetPhotos);
    }

    if (thanked) resetPhotos();

    /* ── 2. InnoNews ──────────────────────────────────────────────────── */

    function newsPanel() {
        let events = [];
        try {
            events = JSON.parse(news.querySelector('[data-events]').textContent)
                .map(e => ({ ...e, at: new Date(e.starts).getTime(), end: new Date(e.ends).getTime() }))
                .filter(e => !Number.isNaN(e.at))
                .sort((a, b) => a.at - b.at);
        } catch (error) {
            return null;
        }
        const lang = document.documentElement.lang || 'es';
        // "auto" gives "tomorrow" and "now"; "always" gives "in 2 days" where
        // Spanish "auto" would say "pasado mañana".
        const auto = new Intl.RelativeTimeFormat(lang, { numeric: 'auto' });
        const always = new Intl.RelativeTimeFormat(lang, { numeric: 'always' });
        const lead = news.querySelector('[data-lead]');
        const rail = news.querySelector('.innonews__rail');
        const track = rail.querySelector('[data-track]');
        const resetRail = carousel(rail);
        const CAROUSEL = 12;

        const midnight = time => {
            const d = new Date(time);
            d.setHours(0, 0, 0, 0);
            return d.getTime();
        };
        // Same day: in N hours (N minutes under an hour), red. Tomorrow,
        // yellow. In N days, green.
        const TONES = ['soon', 'tomorrow', 'later'];
        const when = (at, now) => {
            const days = Math.round((midnight(at) - midnight(now)) / 86400000);
            let text;
            let tone;
            if (days > 0) {
                text = (days === 1 ? auto : always).format(days, 'day');
                tone = days === 1 ? 'tomorrow' : 'later';
            } else {
                const minutes = Math.max(0, Math.round((at - now) / 60000));
                if (minutes < 1) text = auto.format(0, 'second');
                else if (minutes < 60) text = always.format(minutes, 'minute');
                else text = always.format(Math.round(minutes / 60), 'hour');
                tone = 'soon';
            }
            return { text: text.charAt(0).toLocaleUpperCase(lang) + text.slice(1), tone };
        };
        const label = (node, now) => {
            const { text, tone } = when(Number(node.dataset.at), now);
            node.textContent = text;
            for (const t of TONES) node.classList.toggle(`innonews__when--${t}`, t === tone);
        };
        const chip = (at, now, className) => {
            const node = el('p', `innonews__when ${className || ''}`.trim());
            node.dataset.at = at;
            label(node, now);
            return node;
        };
        const meta = e => [e.time, e.room].filter(Boolean).join(' · ');
        const link = e => {
            const a = el('a', null, e.title);
            a.href = e.url;
            return a;
        };

        let shown = null;
        return () => {
            const now = Date.now();
            const ahead = events.filter(e => e.at > now);
            // With nothing left to start, the one still running (the closing
            // ceremony), "Happening now", rather than "no more events".
            const live = ahead.length ? null
                : events.filter(e => e.at <= now && e.end > now).pop() || null;
            const key = live ? `live ${live.url}` : ahead.map(e => e.url).join(' ');
            if (key === shown) {
                // Same events: only the labels move on.
                news.querySelectorAll('[data-at]').forEach(node => label(node, now));
                return;
            }
            shown = key;
            lead.replaceChildren();
            track.replaceChildren();
            if (live) {
                const title = el('h3', 'innonews__headline');
                title.append(link(live));
                lead.append(el('p', 'innonews__when innonews__when--lead innonews__when--live', news.dataset.live),
                    title, el('p', 'innonews__meta', meta(live)));
                rail.hidden = true;
                return;
            }
            if (!ahead.length) {
                lead.append(el('p', 'innonews__empty', news.dataset.empty));
                rail.hidden = true;
                return;
            }
            const [first, ...rest] = ahead;
            const title = el('h3', 'innonews__headline');
            title.append(link(first));
            lead.append(chip(first.at, now, 'innonews__when--lead'), title, el('p', 'innonews__meta', meta(first)));

            rail.hidden = !rest.length;
            for (const e of rest.slice(0, CAROUSEL)) {
                const item = el('li', 'innonews__item');
                const name = el('p', 'innonews__title');
                name.append(link(e));
                item.append(chip(e.at, now), name, el('p', 'innonews__meta', meta(e)));
                track.append(item);
            }
            resetRail();
        };
    }

    const target = countdown ? timeOf(countdown.dataset.target) : null;
    const render = news && target !== null ? newsPanel() : null;
    let newsQueued = false;
    let newsTimer = null;
    function showNews() {
        if (thanked) return;
        swap(countdown, news, render);
        newsTimer = setInterval(render, 30000);
    }
    // The pause shows the 00:00:00 before it goes.
    function queueNews(live) {
        newsQueued = true;
        if (live && window.innosoftConfetti) window.innosoftConfetti();
        setTimeout(showNews, reduced ? 0 : 1400);
    }

    /* ── Timeline ─────────────────────────────────────────────────────── */

    if (thanksDue()) {
        // The browser's clock is past the ceremony while the server's was
        // not yet: straight to the thank-you, without the news first.
        thank(false);
    } else if (render && target <= Date.now()) {
        queueNews(false);
    }
    const waitingNews = () => render && !newsQueued;
    const waitingThanks = () => thanks && !thanked;
    if (!waitingNews() && !waitingThanks()) return;
    const watch = setInterval(() => {
        if (waitingThanks() && thanksDue()) {
            clearInterval(watch);
            clearInterval(newsTimer);
            thank(true);
            return;
        }
        if (waitingNews() && Date.now() >= target) queueNews(true);
        if (!waitingNews() && !waitingThanks()) clearInterval(watch);
    }, 1000);
})();
