# Modo volumen — más videos, menos perfección

Decisión del dueño (diciembre 2026): Sundesign tardaba demasiado en producir porque buscaba el video perfecto. Pasamos a **volumen**: muchos videos simples y rápidos, y pocos cuidados. Lo dice `calendario/config.json → produccion` (`modo`: `volumen` | `mixto` | `calidad`, `cuidados_por_semana`). Si no hay `produccion`, asumí `volumen`.

## Por qué funciona (y lo que no hay que creer)
- Cada video se le muestra primero a un grupo chico; si retiene, la red lo empuja. **No se sabe de antemano cuál va a funcionar**: más videos son más tiros al arco y más datos para aprender qué gancho sirve.
- Los creadores que publican mucho (Fran Castro, Beltrán Briones, Álvaro Voltra) lo hacen así. Pero **ellos son el producto**; Sundesign vende muebles caros: el video rápido tiene que mostrar bien el mueble y generar confianza. Volumen sí, desprolijo no.
- Lo que más pesa en los resultados es **el gancho y el tema**, no la producción. La perfección va al gancho, no a la iluminación.

## Velocidad (lo dice Álvaro Voltra)
"El marketing moderno consiste en **velocidad y volumen**, no en perfección. [...] Lo que me lleva a hacer 20 videos, capaz me lleva a hacer un video bueno. Yo prefiero los 20." (short de @voltra, dic-2026).
- **Velocidad** = publicar **mientras el tema está caliente**, no días después: si pasa algo (una fecha, una noticia, un tema del que todos hablan, una consulta que se repite esta semana), el video rápido sale **el mismo día**. Para eso está el % reactivo del calendario: no se planifica, se aprovecha.
- **Volumen** = grabar "así nomás, como salga", sin guion de una hora ni luces. Para Sundesign, siempre con el piso de calidad de abajo (el mueble se ve bien).
- **Una cara**: los que dominan las redes tienen alguien que da la cara. Proponé que una persona de Sundesign (dueño, vendedor o el de la fábrica) aparezca seguido: genera confianza y es lo más rápido de filmar.

## Mezcla
- `volumen`: por semana, `cuidados_por_semana` videos 🎬 (lanzamientos, productos estrella, anuncios pagos) y **el resto ⚡ rápidos**. Ritmo de arranque: 5 reels por semana; si el equipo lo sostiene 4 semanas, subir a 1 por día; después, 2 por día.
- `mixto`: mitad y mitad. `calidad`: como antes (guion + plan de rodaje + storyboard para todos).
- Además: **cada video se publica en Instagram, TikTok, YouTube Shorts y Facebook** (ver `metodo-fran-castro.md`).

## Video rápido ⚡ — presupuesto de tiempo
| Paso | Tiempo máximo | Cómo |
|---|---|---|
| Idea | 0 | Sale del calendario o de Sugerencias con gancho y "cómo filmar" en 1 línea |
| Filmar | 15 min | Celular, 1–2 tomas, luz del showroom, sin guion escrito (solo el gancho) |
| Editar | Claude, sin aprobación | Directo, sin storyboard |
| Revisar y publicar | 10 min | El operador mira la versión, elige gancho y publica en el día |

### Piso de calidad (lo único que no se negocia)
1. El mueble se ve bien (encuadre, foco) y el audio se entiende.
2. Gancho en texto en el primer segundo.
3. Subtítulos si alguien habla.
4. Reglas de marca y cierre (WhatsApp o showroom).
5. `verify_reel` sin errores (formato, volumen, sin repeticiones).
Todo lo demás (transiciones, stickers, efectos, color fino, música elegida a mano) es opcional en un rápido.

### Cómo editar un rápido
- Sin storyboard ni aprobación (`pedido.rapido`). Limpieza (clean_takes), gancho en texto, subtítulos del estilo, logo, cierre. Una sola transición simple o ninguna. Música de `musica/` baja o el audio original.
- **Sacá 2 versiones con distinto gancho** (`_v1` y `_v2`: cambia el texto del primer segundo y, si hay, el primer plano). En `resumen.md` decí cuál recomendás y por qué. Dejá `salida/evaluacion_viral.json` (`control-viral.md`) con el puntaje del gancho recomendado y del cierre.
- `caption.md` corto, con la pregunta o el llamado a la acción.
- Si el material no alcanza el piso de calidad (fuera de foco, audio inentendible), no lo maquilles: decilo en `resumen.md` y proponé cómo refilmarlo en 5 minutos.

## Formatos rápidos que sirven para muebles (filmables en 15 min)
- **Llegó / está listo**: un mueble recién llegado o terminado en la fábrica, una vuelta y el precio o el "escribinos".
- **Respondo una pregunta real**: una consulta de WhatsApp o comentario, respondida mostrando el mueble ("¿entra por un ascensor chico?").
- **Antes y después en una toma**: el sofá cama se abre, la mesa se extiende.
- **POV / día en el showroom**: "POV: venís a probar sofás un sábado".
- **Detalle que nadie mira**: costura, estructura, tela antimanchas, de cerca y en 10 s.
- **Entrega o armado**: el mueble en la casa del cliente (con permiso).
- **Comparación**: dos opciones lado a lado, "¿cuál elegís?" (genera comentarios).
- **Tendencia del momento** adaptada (ver `tendencias/vigentes.md`).
- **Recorte de un video cuidado**: un fragmento con otro gancho (no requiere filmar).

## Al planificar (calendario y sugerencias)
- Cada pieza lleva `"produccion": "rapida"` o `"cuidada"`. Las rápidas llevan `como_filmar` (1 línea) y gancho; las cuidadas siguen el flujo completo.
- Agrupá las rápidas para filmar **varias en la misma sesión** (ej. 5 rápidas en 1 hora un lunes).
- Medí: cada 4 semanas compará rápidos vs cuidados (vistas, guardados, envíos, consultas). Si los rápidos rinden igual o mejor, mantené la mezcla o subí el ritmo; si caen las consultas, subí un cuidado por semana. Decilo con números, no con impresiones.
