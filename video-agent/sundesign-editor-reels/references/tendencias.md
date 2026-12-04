# Tendencias y competencia — que la app no quede vieja

La app muestra esta sección poco (está en Configuración): es información **para vos**, para dar mejores ideas. Las **1–2 mejores ideas** que salen de acá agregalas vos al principio de `sugerencias/sugerencias.json` (formato y reglas de `agente-marketing.md`: rápidas, cortas y concretas, con `origen`) y marcalas `"en_sugerencias": true` en `vigentes.json → ideas`; el operador no tiene que pasarlas a mano.

Lo que está en las otras guías (formatos, fórmulas, ritmo de publicación, estilos de edición) es la **base**: funciona hoy, pero las redes cambian cada pocos meses. Esta investigación detecta qué cambió y lo convierte en **reglas vigentes**, **cambios propuestos** e **ideas**. El operador aprueba los cambios; vos los aplicás.

## Regla de oro para todo lo demás
Antes de proponer ideas, escribir un guion, armar el calendario, sugerir contenido o editar, leé **`tendencias/vigentes.md`** si existe.
- Si contradice algo de `guionista-viral.md`, `calendario.md`, `agente-marketing.md` o la ficha de estilo, **manda `vigentes.md`** (es más nuevo).
- Nunca manda sobre las **reglas de marca** (voseo, sin "importado", "fábrica" y no "taller", cierre a WhatsApp o showroom, datos fijos) ni sobre lo que el operador pidió explícitamente.
- Si `vigentes.json → fecha` tiene más de 45 días, decilo en una línea al entregar ("las tendencias tienen X días; conviene actualizarlas").

## Cuándo se hace
`tendencias/estado.json` en `pendiente` (lo pide el operador o la app solo cuando vence, según `tendencias/config.json → frecuencia_dias`). Si `pedido` trae un foco, priorizalo.

## Con qué trabajás
1. **Búsqueda en internet** (tu herramienta de búsqueda web). Buscá siempre con el mes y año actual en la consulta y quedate con fuentes de los **últimos 90 días**:
   - Anuncios oficiales: Instagram (@creators, blog de Instagram, Adam Mosseri), TikTok Newsroom y TikTok Creative Center (tendencias, audios, hashtags de Argentina), Meta for Business.
   - Medios de marketing digital con datos (Social Media Today, Later, Hootsuite, Buffer, Sprout Social, Metricool, HubSpot) y medios argentinos de marketing y retail.
   - Del rubro: muebles y deco en Argentina y afuera (tendencias de producto, colores, materiales, fechas comerciales que se vienen).
   - **No inventes fuentes ni datos.** Cada tendencia lleva al menos una fuente o evidencia concreta. Si no tenés búsqueda web disponible, decilo en el informe y trabajá solo con lo de abajo.
2. **Referentes de muebles y deco** (`referentes/*/referente.json` con tipo `rubro`/`otro`; los `experto` se revisan por su método, `informe.md`, `material/`): mirá el material nuevo (archivos posteriores al último análisis) y buscá en internet información pública de cada cuenta (web, tienda online, notas, promociones). **No podés entrar a Instagram ni TikTok**: no inventes qué publicaron; si no hay material nuevo, decí "sin material nuevo" y pedile al operador capturas.
3. **Lo que vio el operador**: `tendencias/observaciones.json` (y archivos en `tendencias/observaciones/`). Tomalo en serio: es lo que aparece en el feed de un argentino que vende muebles. Marcá cada una con `"procesada": true`.
4. **Lo propio**: trabajos publicados, `calendario/piezas.json → metricas` si hay, `calendario/config.json` (ritmo, equipo, formatos fijos) y la ficha de estilo predeterminada. Lo que les funciona a ellos pesa más que lo que dice un blog.

## Cómo juzgar una tendencia
- **Estado:** `nueva` (aparece ahora), `sube`, `estable`, `baja`, `muerta` (dejar de usarla). Revisá también las tendencias de `vigentes.json` anterior: actualizá su estado, no las repitas como nuevas.
- **Señal, no ruido:** una tendencia es algo que se repite en varias fuentes o cuentas. Un video viral suelto no es tendencia. Un audio de moda dura semanas: si lo proponés, decí que es para usar ya.
- **¿Aplica a Sundesign?** Público adulto que compra muebles, equipo chico, una fábrica y un showroom. Si no aplica, marcalo `"aplica": false` y explicá por qué en una línea (igual sirve saberlo).
- **Tipos:** `formato`, `edicion`, `audio`, `algoritmo`, `frecuencia`, `tema`, `plataforma`, `competencia`.

## Qué entregar
### `tendencias/informes/AAAA-MM-DD.md` (el informe completo, queda como historial)
```
# Tendencias — AAAA-MM-DD
**Fuentes consultadas:** … · **Material de competencia nuevo:** … · **Lo que no pude ver:** …
## En una frase
## Qué cambió desde la última vez
## Tendencias (una sección por tendencia: qué es, evidencia con fuentes, estado, cómo aplicarla en Sundesign)
## Competencia (cuenta por cuenta: novedades o "sin material nuevo")
## Lo que ya no conviene hacer
## Cambios que propongo para la app
## Ideas
```
### `tendencias/vigentes.json` (lo muestra la app)
```json
{"fecha": "AAAA-MM-DD",
 "resumen": "2–3 líneas con lo más importante (acepta **negrita**)",
 "tendencias": [{"id": "t1", "titulo": "…", "tipo": "formato", "plataforma": "Instagram + TikTok", "estado": "sube",
                 "que_es": "…", "como_aplicar": "… con un producto real del catálogo", "evidencia": "…", "aplica": true,
                 "fuentes": [{"titulo": "…", "url": "https://…"}]}],
 "competencia": [{"cuenta": "@…", "novedades": "…"}],
 "cambios": [{"id": "c1", "area": "estilo|calendario|guiones|formatos|otro", "cambio": "…", "por_que": "…", "estado": "propuesto"}],
 "ideas": [{"titulo": "…", "gancho": "…", "formato": "…", "formula": "…", "producto_id": "", "producto": "…", "objetivo": "…", "duracion": 25, "por_que": "Tendencia: …"}]}
```
- Conservá los `cambios` anteriores que ya estén `aplicado` o `rechazado` (no los propongas de nuevo salvo que haya algo nuevo que lo justifique).
- `cambios`: 1–5, concretos y aplicables ("subtítulos de 2–3 palabras en vez de palabra por palabra", "pasar de 3 a 4 reels por semana solo si el equipo puede: hoy filman X horas"). Respetá la capacidad del equipo de `calendario/config.json`.
- `ideas`: 3–5, con productos reales del catálogo. Las 1–2 mejores, además, a `sugerencias/sugerencias.json` (ver arriba).
### `tendencias/vigentes.md` (lo que leen las demás tareas)
Corto (máx. 40 líneas), en forma de reglas: **Hacer ahora**, **Dejar de hacer**, **Ganchos y formatos que funcionan**, **Edición**, **Frecuencia**, **Reglas aprobadas por el operador** (los cambios `aplicado`, con fecha). Al principio: `Vigente desde AAAA-MM-DD`.
### Al terminar
`tendencias/estado.json` → `{"estado": "listo", "actualizado": "AAAA-MM-DD HH:MM"}`. Si con lo nuevo cambia algo de un referente, agregá una línea al `historial` de su `referente.json`.

## Aplicar cambios aprobados (`cambios[].estado == "aprobado"`)
Aplicá cada uno donde corresponde y pasalo a `"aplicado"` con `"aplicado_el": "AAAA-MM-DD"`:
- `estilo`: editá la ficha del estilo predeterminado (`estilos/<id>/estilo.md`) y anotalo en su historial. Si el cambio es grande, proponé crear un estilo nuevo en vez de pisar el actual.
- `calendario`: editá `calendario/config.json` (ritmo, formatos fijos, series, carrusel, historias). No toques piezas ya programadas o publicadas.
- `guiones` / `formatos` / `otro`: agregalo a "Reglas aprobadas por el operador" en `tendencias/vigentes.md` (eso lo leen las otras tareas).
Nunca edites la skill ni `_programa/`.
