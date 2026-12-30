/* Enhance registration links without rewriting the stored event description. */
(() => {
    const template = document.getElementById('eventbrite-button-template');
    if (!template) return;
    for (const link of document.querySelectorAll('.event-detail .prose a[href]')) {
        if (link.classList.contains('eventbrite-button')) continue;
        let url;
        try { url = new URL(link.href, document.baseURI); }
        catch { continue; }
        const host = url.hostname.toLowerCase();
        const eventbrite = ['eventbrite.es', 'eventbrite.com'].some(
            domain => host === domain || host.endsWith(`.${domain}`)
        );
        if (!eventbrite || !['https:', 'http:'].includes(url.protocol)) continue;
        const button = template.content.querySelector('a').cloneNode(true);
        button.setAttribute('href', link.getAttribute('href'));
        if (link.id) button.id = link.id;
        link.replaceWith(button);
    }
})();
