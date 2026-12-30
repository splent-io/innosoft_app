/* The admin's "upload to a folder" form (templates/media/admin.html, see
   media_folders.py).

   - The activity field suggests the chosen edition's activities so far, so
     a new photo joins one with exactly the same title.
   - The files go one per request, with a progress bar: a batch of camera
     photos sent at once would pass the request size limit. The last request
     carries the batch's count so the server can leave the message the
     reloaded page shows. Without JavaScript the form posts them all at once. */
(() => {
    'use strict';
    const form = document.querySelector('form[data-upload-folder]');
    if (!form) return;

    const edition = form.querySelector('[name="edition_id"]');
    const list = document.getElementById('upload-activities');
    const fileInput = form.querySelector('[name="files"]');
    const progress = form.querySelector('[data-upload-progress]');
    const status = form.querySelector('[data-upload-status]');
    const submit = form.querySelector('[type="submit"]');
    let activities = {};
    try { activities = JSON.parse(form.dataset.activities || '{}'); } catch (err) { /* none */ }

    function suggest() {
        list.replaceChildren(...(activities[edition.value] || []).map(title => {
            const option = document.createElement('option');
            option.value = title;
            return option;
        }));
    }
    edition.addEventListener('change', suggest);
    suggest();

    form.addEventListener('submit', async event => {
        const files = [...fileInput.files];
        if (!files.length || !window.fetch || !window.FormData) return;
        event.preventDefault();
        submit.disabled = true;
        progress.hidden = false;
        progress.max = files.length;
        let done = 0;
        let failed = 0;
        for (const [i, file] of files.entries()) {
            status.textContent = form.dataset.progressLabel
                .replace('{n}', i + 1).replace('{total}', files.length);
            const data = new FormData(form);
            data.delete('files');
            data.append('files', file, file.name);
            if (i === files.length - 1) {
                data.append('batch_done', done);
                data.append('batch_failed', failed);
            }
            try {
                const response = await fetch(form.action, {
                    method: 'POST',
                    body: data,
                    headers: { 'X-Requested-With': 'fetch' },
                    credentials: 'same-origin',
                });
                if (response.ok) done += 1;
                else failed += 1;
            } catch (err) {
                failed += 1;
            }
            progress.value = i + 1;
        }
        // The last request left the batch's message for the reloaded page.
        // If nothing went up (the server failed, the network dropped), there
        // may be no message: say so here and keep the form as it was.
        if (!done) {
            status.textContent = form.dataset.failedLabel;
            progress.hidden = true;
            submit.disabled = false;
            return;
        }
        window.location.reload();
    });
})();
