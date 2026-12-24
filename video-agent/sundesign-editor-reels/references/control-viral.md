# Control viral — gancho, retención y cierre (obligatorio)

Ningún guion, storyboard ni video se entrega sin este control. Es lo que la app le muestra al operador como **🔥 Control viral**. Si algo no llega al mínimo, **lo arreglás antes de entregar**. Si no se puede arreglar con el material que hay, lo decís claro.

## 1. El gancho no es el comienzo de la historia
El error más común es arrancar por la **primera escena** (llega un mensaje, alguien entra a la casa, se ve el living, el producto quieto). Eso es **planteo**, no gancho: nadie sabe todavía por qué quedarse.

**Prueba de los 2 segundos:** alguien que no nos conoce ve solo los primeros 2 s, **sin sonido**. ¿Siente una tensión o una promesa que *necesita* ver resolver? Si la respuesta es "todavía no pasa nada", no es un gancho.

**No son ganchos:** un mensaje de chat sin contexto, una persona caminando, un plano general del showroom, el logo, "Hola, les quiero mostrar…", el producto quieto, un texto que describe ("Sofá cama Alaska").

**Cómo convertir el planteo en gancho** (usá el material que ya existe cuando se pueda):
- **Arrancar por el clímax (flash-forward):** 1–1,5 s del momento más fuerte (el sofá abriéndose en cama, la mesa estirándose) con el texto del conflicto, y recién después "volvemos" a la historia.
- **Conflicto en el texto + cara:** «Mi mamá llega en 2 horas y no tengo dónde hacerla dormir 😱» sobre la cara de pánico del actor.
- **Visual imposible:** el cambio sucede en el primer cuadro, sin explicación.
- **Pregunta de identificación:** «¿Vivís en un 2 ambientes y te vienen a visitar?»
- **Desafío o número:** «De living a cuarto de huéspedes en 10 segundos».

El gancho trabaja en **3 canales a la vez**: lo que se ve en el primer cuadro + el texto grande en pantalla (máx. ~8 palabras) + la primera frase dicha. Movimiento en el primer segundo.

## 2. Retención (que miren hasta el final)
- Algo cambia cada 1,5–3 s. Nada de planos quietos de más de 3 s.
- Un **"loop abierto"**: la promesa del gancho se cumple recién al final (el payoff), no a la mitad.
- Sin relleno: cada toma empuja la historia o muestra un beneficio.
- El final engancha con el principio (loop) cuando se puede.

## 3. Cierre (CTA) con motivo
Un CTA débil es una **orden sin motivo**. No sirven solos: «Escribinos por WhatsApp y te asesoramos», «Consultanos», «Seguinos», «Link en bio», «Visitanos».

Un CTA fuerte tiene **acción fácil + motivo concreto + algo específico**:
- **Palabra clave:** «Escribí **ALASKA** por WhatsApp y te mandamos medidas, colores y precio» · «Comentá **CAMA** y te lo mandamos por mensaje».
- **Guardar o compartir:** «Guardalo para cuando te visiten» · «Mandáselo a quien vive en un 2 ambientes».
- **Showroom con algo para hacer:** «Vení a Caballito y abrilo vos: tarda 10 segundos».
- **Pregunta para comentar:** «¿Vos dónde harías dormir a tu mamá? 👇»

Lo ideal: **1 CTA de interacción** (comentar, guardar o compartir) + **1 de venta** (WhatsApp o showroom), en pantalla y dicho. Sin inventar promos, precios ni plazos de entrega.

## 4. Puntaje y archivo `evaluacion_viral.json`
Puntuá del 1 al 10, siendo exigente (un 10 es un gancho que vos frenarías a mirar):

```json
{
  "fecha": "2026-12-24 10:00",
  "sobre": "guion | storyboard | video v3",
  "gancho":    {"puntaje": 4, "que_se_ve": "chat de la mamá (0-2 s)", "por_que": "Es el planteo, no hay tensión todavía", "mejora": "Abrir con el sofá abriéndose (toma 4) + texto «Mi mamá se queda a dormir y no tengo cama 😱»"},
  "retencion": {"puntaje": 7, "por_que": "…", "mejora": "…"},
  "cierre":    {"puntaje": 3, "que_dice": "Escribinos por WhatsApp y te asesoramos", "por_que": "Orden sin motivo", "mejora": "«Escribí ALASKA por WhatsApp y te mandamos medidas y colores»"},
  "veredicto": "Una frase: está para publicar / hay que cambiar X antes",
  "pedido_del_operador": "Si un cambio que pidió el operador baja el puntaje, decilo acá con respeto y proponé la alternativa"
}
```

- **Mínimo para entregar: 7 en gancho y 7 en cierre.** Si da menos, reescribilo (guion) o reeditalo (video) antes de entregar. Si el material filmado no alcanza, entregá igual, con el puntaje real y en `mejora` qué habría que hacer o filmar.
- Si el operador **pidió** algo que baja el puntaje (por ejemplo, un cierre débil), hacelo como lo pidió, pero avisalo en `pedido_del_operador` y proponé la versión fuerte. **Nunca te calles un problema de retención.**
- Dónde va:
  - guion: `preproduccion/evaluacion_viral.json`, junto con `guion_viral.md`;
  - storyboard y video: `salida/evaluacion_viral.json`, sobre lo que **realmente** se ve en los primeros 2 s del video exportado (miralo en la hoja de revisión, no en el guion).
  - Cada entrega lo reescribe.
- En modo volumen (video rápido) también: evaluá las 2 variantes de gancho y en `veredicto` decí cuál publicar.
