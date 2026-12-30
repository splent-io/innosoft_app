"""Load the bundled translations into a database that already has content.

Run it by hand in the running web container, after a deploy:

    docker compose exec innosoft_app_web_deploy \
        python /workspace/innosoft_app/scripts/load_content_translations.py

It only writes to content_translation; no other table is touched, and running
it again just refreshes the same rows. Unlike `splent db:seed` it does not
create the site's content. See src/innosoft_app/content_i18n.py.
"""

from innosoft_app import create_app
from innosoft_app.content_i18n import import_bundled

app = create_app()
with app.app_context():
    for locale, report in import_bundled().items():
        for entity, (loaded, wanted) in report.items():
            print(f"{locale} {entity}: {loaded}/{wanted}")
