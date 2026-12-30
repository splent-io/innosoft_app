# Para el equipo que llega

Esta es la web de los InnoSoft Days. Lee esta página antes de tocar nada, son cinco minutos.

- [Las tres reglas](#las-tres-reglas)
- [Primer día](#primer-día)
- [Dónde va cada cambio](#dónde-va-cada-cambio)
- [Qué hay hecho aquí](#qué-hay-hecho-aquí)
- [Proponer un cambio](#proponer-un-cambio)
- [Publicar](#publicar)
- [Preparar una edición nueva](#preparar-una-edición-nueva)
- [Ideas pendientes](#ideas-pendientes)

## Las tres reglas

1. **Un solo repositorio.** El que cuenta es `splent-io/innosoft_app`. Si trabajas en una copia tuya, lo que hagas vuelve aquí con una propuesta de cambio. Producción sale siempre de una versión publicada de este repositorio.
2. **No copies plantillas ni parchees features.** Si algo de una feature no os sirve, cambiadla en su repositorio. Una copia deja de recibir arreglos el mismo día que se hace.
3. **Nada de nombres propios ni fechas en el código.** Un ponente, una mesa redonda o la hora de la clausura son contenido y se escriben en el panel.

## Primer día

Sigue el [README](README.md) para arrancar la web en tu ordenador. Después comprueba que todo está en verde.

```bash
splent product:validate
splent product:test
```

## Dónde va cada cambio

Hazte estas preguntas en orden y quédate con el primer sí.

| Pregunta | Dónde va |
| --- | --- |
| ¿Se puede poner desde el panel? | En el panel, sin código |
| ¿Es un ajuste de una feature? | `[tool.splent.config]` de `pyproject.toml` |
| ¿Le serviría a otra web con eventos, fotos o patrocinadores? | En la feature, con una propuesta en su repositorio |
| ¿Es solo de los InnoSoft Days? | Aquí, en `src/innosoft_app` |

Las versiones de las features no se tocan una a una. Este producto sigue la línea `cms_spl`, y cada lunes llega una propuesta con la versión nueva ya probada.

## Qué hay hecho aquí

Todo está en `src/innosoft_app`.

| Fichero | Qué hace |
| --- | --- |
| `programme.py` | El programa como calendario, con filtros por día, tipo y aula |
| `farewell.py` | El agradecimiento de la portada cuando acaba el último evento |
| `static/js/innonews.js` | InnoNews, los próximos eventos en la portada durante las jornadas |
| `viewer.py`, `stories.py`, `display.py` | El visor de fotos y las diapositivas por actividad |
| `media_folders.py` | Subir muchas fotos a la vez a una edición y una actividad |
| `content_i18n.py` | El contenido del panel en inglés |
| `seeders.py` | Los datos de ejemplo de una web recién creada |

Hay cuatro plantillas que sustituyen a la de una feature, porque aquí cambia la pantalla entera. Cuando esa feature cambie la suya, hay que revisarlas.

| Plantilla | Feature |
| --- | --- |
| `editions/_programme.html` | editions |
| `editions/hooks/home_hero.html` | editions |
| `media/admin.html` | media |
| `media/_gallery_items.html` | media |

## Proponer un cambio

Un cambio, una rama y una propuesta. Las pruebas se pasan solas y alguien la revisa antes de fusionarla.

No necesitas cuenta en `git.splent.io`. Puedes trabajar desde tu cuenta de GitHub, como explica [Contribuir](https://docs.splent.io/contributing).

## Publicar

Publica quien mantiene el producto, con `splent product:release`. No se construye nada a mano en el servidor.

## Preparar una edición nueva

1. En **Ediciones**, crea la edición con sus fechas y márcala como actual.
2. En **Eventos**, da de alta las actividades con su hora de inicio y de fin. De ahí salen el contador, InnoNews y la hora del agradecimiento.
3. En **Partners**, marca cada organización como patrocinadora o colaboradora.
4. Durante las jornadas, sube las fotos desde **Medios** eligiendo la edición y la actividad. Si no, el agradecimiento sale sin fotos.
5. Las traducciones al inglés del contenido están en `content_translations/en.json`. Se cargan con `scripts/load_content_translations.py`.

## Ideas pendientes

Las dejó apuntadas el equipo de 2026.

- Recordatorios por correo antes de cada actividad.
- Importar el programa desde una hoja de cálculo.
- Una prueba completa con lector de pantalla.
- Traducir el contenido desde el panel, sin tocar ficheros.
