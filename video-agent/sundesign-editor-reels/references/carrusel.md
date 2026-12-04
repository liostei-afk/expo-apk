# Carruseles, fotos para el feed e historias

En la app, cada pieza tiene un tipo (`pedido.json → pieza`, o `formato` en `calendario/piezas.json`):
`reel` (video), `carrusel`, `post` (una foto para el feed) o `historia`. Lo que no es `reel` **no se filma**: se arma con fotos.
La app le muestra al operador pasos distintos según el tipo, así que **no le pidas "filmar"** algo que es un carrusel.

## Al planificar (calendario e ideas)
- En el calendario, poné `"formato": "carrusel" | "post" | "historia"` en la pieza y en `como_filmar` explicá **cómo armarlo** en una línea
  ("fotos del Alaska abierto y cerrado + 3 placas de texto"), no cómo filmarlo.
- `gancho` es el texto de la **portada** (carrusel) o de la imagen (post).
- Siempre `resumen` (4–5 renglones): qué placas lleva y por qué sirve.

## De dónde salen las fotos (en este orden)
1. `trabajos/<id>/brutos/` (lo que subió el operador).
2. Si no subió nada: las fotos del producto (`productos/<producto_id>/fotos/` o las que figuren en `producto.json`), y si la pieza habla de
   otro producto del catálogo, las de ese producto.
3. Placas sin foto (tipo `texto`) para los puntos que no necesitan imagen.
Si no hay ninguna foto que sirva, no inventes: dejá el trabajo en `bloqueado` con un mensaje corto
("Necesito 3 fotos del Alaska: abierto, cerrado y un detalle de la tela").

## Cómo armarlo
1. Escribí `salida/placas_v1.json` con el plan (formato del script):
   - **Carrusel:** 5 a 8 placas. 1 `portada` (foto + título que frena el dedo, máx. 8 palabras) → una placa por idea (`punto` con número,
     título corto y 1–2 renglones de texto) → 1 `cierre` (llamado a la acción: "Escribinos por WhatsApp" y/o "Showroom en Caballito").
     Pensado para **guardar y compartir**: información útil, no publicidad.
   - **Post:** 1 placa (`portada`), o 2 si la segunda es el cierre.
   - **Historia:** 1–3 placas en `"formato": "historia"` (1080x1920). Si el operador subió un video vertical corto, editalo como un reel
     rápido de 5–15 s sin variantes (sale `historia_v1.mp4`) en lugar de placas.
2. Corré: `python scripts/carrusel.py salida/placas_v1.json salida --prefijo carrusel_v1` (o `foto_v1` / `historia_v1`).
   Las rutas de `foto` son relativas a `base` (poné la carpeta del trabajo o la raíz de la carpeta de trabajo).
3. Mirá cada PNG: que el texto se lea, que no tape la cara de nadie ni el mueble, que el título no quede cortado. Si algo falla, cambiá la
   foto o acortá el texto y volvé a correr.
4. `salida/caption.md`: texto de la publicación (voz de la marca, voseo, cierre a WhatsApp o showroom). En carrusel, invitá a guardar.
5. `salida/resumen.md`: qué placas armaste y de dónde salió cada foto (2–4 renglones).
6. Estado `listo`.

Las imágenes finales se llaman `<prefijo>_v<N>_<NN>.png`: la app las muestra en orden como una galería.
En una corrección, hacé `placas_v2.json` y `carrusel_v2_*.png` (no pises la versión anterior).

## Reglas
- Reglas de marca de siempre: voseo, nunca "importado", "fábrica" y no "taller", datos fijos sin inventar (precios solo si están en la ficha).
- Texto en las placas: corto. Si no entra, el script achica la letra; mejor acortá vos.
- No uses flechas ni emojis dentro de las placas (la tipografía de la marca no los tiene).
