/* Confetti when the page loads with a countdown already at zero: the event
 * has started. The editions feature stops rendering the countdown once the
 * edition is over, so this only fires during the event. Loaded through the
 * layout.scripts hook (see hooks.py).
 *
 * Pixel squares in the arcade skin's colours, on a canvas that ignores the
 * pointer and is gone after a few seconds. Nothing at all for readers who
 * ask for reduced motion.
 *
 * window.innosoftConfetti() fires it again: innonews.js calls it when the
 * countdown reaches zero with the page already open.
 */
(() => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
        window.innosoftConfetti = () => {};
        return;
    }
    window.innosoftConfetti = burst;
    const started = [...document.querySelectorAll('.countdown[data-target]')].some(el => {
        const target = new Date(el.dataset.target).getTime();
        return !Number.isNaN(target) && target <= Date.now();
    });
    if (started) burst();

    function burst() {
        const COLORS = ['#EAA903', '#1E63BD', '#0B1320', '#E4572E', '#2BA84A', '#FAFCE6'];
        const DURATION = 4500;
        const canvas = document.createElement('canvas');
        canvas.setAttribute('aria-hidden', 'true');
        canvas.style.cssText = 'position:fixed;inset:0;width:100%;height:100%;pointer-events:none;z-index:9999';
        document.body.appendChild(canvas);
        const ctx = canvas.getContext('2d');
        const ratio = window.devicePixelRatio || 1;
        let width = 0;
        let height = 0;
        const resize = () => {
            width = window.innerWidth;
            height = window.innerHeight;
            canvas.width = width * ratio;
            canvas.height = height * ratio;
            ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
        };
        resize();
        window.addEventListener('resize', resize);

        // Two bursts from the bottom corners, aimed up and towards the middle.
        const pieces = [];
        const count = Math.min(160, Math.round(width / 6));
        for (let i = 0; i < count; i++) {
            const left = i % 2 === 0;
            const angle = (left ? -60 : -120) * Math.PI / 180 + (Math.random() - 0.5) * 0.9;
            const speed = height * (0.012 + Math.random() * 0.012);
            pieces.push({
                x: left ? 0 : width,
                y: height,
                vx: Math.cos(angle) * speed,
                vy: Math.sin(angle) * speed,
                size: 6 + Math.random() * 6,
                spin: Math.random() * Math.PI,
                spinSpeed: (Math.random() - 0.5) * 0.3,
                color: COLORS[i % COLORS.length],
                delay: Math.random() * 300,
            });
        }

        const begin = performance.now();
        let previous = begin;
        const frame = now => {
            const elapsed = now - begin;
            const step = Math.min((now - previous) / 16.7, 3);
            previous = now;
            ctx.clearRect(0, 0, width, height);
            // Fade out over the last second.
            ctx.globalAlpha = Math.max(0, Math.min(1, (DURATION - elapsed) / 1000));
            for (const p of pieces) {
                if (elapsed < p.delay) continue;
                p.vy += 0.35 * step;
                p.vx *= 0.99;
                p.x += p.vx * step;
                p.y += p.vy * step;
                p.spin += p.spinSpeed * step;
                ctx.save();
                ctx.translate(p.x, p.y);
                ctx.rotate(p.spin);
                ctx.fillStyle = p.color;
                // Square pieces that flip as they spin: pixel confetti.
                ctx.fillRect(-p.size / 2, -p.size / 2, p.size, p.size * Math.abs(Math.cos(p.spin)));
                ctx.restore();
            }
            if (elapsed < DURATION) {
                requestAnimationFrame(frame);
            } else {
                window.removeEventListener('resize', resize);
                canvas.remove();
            }
        };
        requestAnimationFrame(frame);
    }
})();
