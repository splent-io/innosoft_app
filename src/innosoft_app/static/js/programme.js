/* Progressive enhancement: the full chronological programme works without JS. */
(() => {
    const normalize = value => value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase();
    document.querySelectorAll('[data-programme]').forEach(calendar => {
        if (calendar.dataset.ready) return;
        calendar.dataset.ready = 'true';
        const panels = [...calendar.querySelectorAll('[data-panel]')];
        const events = [...calendar.querySelectorAll('[data-event]')];
        const search = calendar.querySelector('input[data-search]');
        const kind = calendar.querySelector('select[data-kind]');
        const room = calendar.querySelector('select[data-room]');
        const dayButtons = [...calendar.querySelectorAll('button[data-day]')];
        const viewButtons = [...calendar.querySelectorAll('[data-view]')];
        const counter = calendar.querySelector('[data-count]');
        calendar.querySelectorAll('.is-calendar__scroll').forEach(scroller => {
            let target = 0;
            let frame = null;
            let previousTime = 0;
            const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
            const stop = () => {
                if (frame !== null) cancelAnimationFrame(frame);
                frame = null;
            };
            const animate = time => {
                if (calendar.classList.contains('is-list') || !scroller.getClientRects().length) {
                    stop();
                    return;
                }
                target = Math.max(0, Math.min(target, scroller.scrollWidth - scroller.clientWidth));
                const remaining = target - scroller.scrollLeft;
                const elapsed = Math.min(time - previousTime, 50);
                previousTime = time;
                if (Math.abs(remaining) < 1) {
                    scroller.scrollLeft = target;
                    frame = null;
                    return;
                }
                // Time-based easing stays consistent across display refresh rates.
                const before = scroller.scrollLeft;
                scroller.scrollLeft += remaining * (1 - Math.exp(-elapsed / 65));
                // Some browsers round offsets to pixels; finish instead of stalling.
                if (scroller.scrollLeft === before) {
                    scroller.scrollLeft = target;
                    frame = null;
                    return;
                }
                frame = requestAnimationFrame(animate);
            };
            scroller.addEventListener('pointerdown', stop);
            scroller.addEventListener('wheel', event => {
                if (calendar.classList.contains('is-list') || event.ctrlKey
                    || scroller.scrollWidth <= scroller.clientWidth) return;
                const delta = Math.abs(event.deltaX) > Math.abs(event.deltaY)
                    ? event.deltaX : event.deltaY;
                if (!delta) return;
                // Keep the page still over the grid, including at either edge.
                event.preventDefault();
                const unit = event.deltaMode === 1 ? 16
                    : event.deltaMode === 2 ? scroller.clientWidth : 1;
                const distance = delta * unit;
                if (reducedMotion.matches) {
                    stop();
                    scroller.scrollLeft += distance;
                    return;
                }
                // Accumulate wheel ticks; reverse immediately when direction changes.
                if (frame === null || Math.sign(distance) !== Math.sign(target - scroller.scrollLeft)) {
                    target = scroller.scrollLeft;
                }
                target = Math.max(0, Math.min(target + distance, scroller.scrollWidth - scroller.clientWidth));
                if (frame === null) {
                    previousTime = performance.now();
                    frame = requestAnimationFrame(animate);
                }
            }, { passive: false });
        });
        events.forEach(event => { event.dataset.column = event.style.gridColumn; });
        let day = panels[0].dataset.panel;
        const view = value => {
            calendar.classList.toggle('is-list', value === 'list');
            viewButtons.forEach(button => button.setAttribute('aria-pressed', String(button.dataset.view === value)));
        };
        const update = () => {
            const query = normalize(search.value.trim());
            events.forEach(event => {
                event.hidden = Boolean((kind.value && event.dataset.kind !== kind.value)
                    || (room.value && event.dataset.room !== room.value)
                    || (query && !normalize(event.dataset.search).includes(query)));
            });
            panels.forEach(panel => {
                panel.hidden = (day !== 'all' && panel.dataset.panel !== day)
                    || ![...panel.querySelectorAll('[data-event]')].some(event => !event.hidden);
                const grid = panel.querySelector('[data-columns]');
                if (!grid) return;
                const headings = [...grid.querySelectorAll('[data-grid-room]')];
                const selected = headings.find(heading => heading.dataset.gridRoom === room.value);
                grid.style.setProperty('--calendar-columns', selected ? selected.dataset.span : grid.dataset.columns);
                headings.forEach(heading => {
                    heading.hidden = Boolean(room.value && heading !== selected);
                    heading.style.gridColumn = `${selected ? 2 : heading.dataset.column} / span ${heading.dataset.span}`;
                });
                grid.querySelectorAll('[data-event]').forEach(event => {
                    event.style.gridColumn = selected ? Number(event.dataset.column) - Number(selected.dataset.column) + 2 : event.dataset.column;
                });
            });
            dayButtons.forEach(button => button.setAttribute('aria-pressed', String(button.dataset.day === day)));
            const count = events.filter(event => !event.hidden && !event.closest('[data-panel]').hidden).length;
            counter.textContent = `${count} ${counter.dataset.label}`;
            calendar.querySelector('[data-empty]').hidden = count > 0;
        };
        dayButtons.forEach(button => button.addEventListener('click', () => { day = button.dataset.day; update(); }));
        viewButtons.forEach(button => button.addEventListener('click', () => view(button.dataset.view)));
        search.addEventListener('input', update);
        kind.addEventListener('change', update);
        room.addEventListener('change', update);
        calendar.querySelector('[data-reset]').addEventListener('click', () => {
            search.value = kind.value = room.value = '';
            day = 'all';
            update();
        });
        view(window.matchMedia('(max-width: 700px)').matches ? 'list' : 'grid');
        update();
        calendar.querySelector('.is-calendar__controls').hidden = false;
    });
})();
