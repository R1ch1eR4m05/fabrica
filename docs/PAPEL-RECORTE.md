# Papel y recorte: lo que se midió y cómo quedó

Referencia: estilo «Smooth» de RUSH (@santi.siciliano), video de 48 s, en `referencias/smooth-doom` de la laptop. Se toma la forma; nunca sus imágenes, textos, personajes ni marca.

## Medido en el original
| Medida | Valor |
|---|---|
| Formato | 1080×1920 a 60 cuadros |
| Ritmo | 27 cortes detectados, 1.78 s por pantalla |
| Corte | La pantalla nueva llega ampliada (~2.2x) y frena en ~0.45 s, con lente y desenfoque |
| Salida | Papel: se quema a blanco. Oscuras: se amplían y se deforman. Últimos 0.13-0.20 s |
| Letras | Una cada ~0.03 s, de desenfocada a nítida |
| Fondo | Papel con grabado de billete, círculo punteado que se dibuja solo, trama de imprenta |
| Sujetos | Varios son video recortado, no foto; 2 a 4 piezas alrededor |
| Audio | -15.7 LUFS |

## Cómo se resolvió
| Qué | Dónde |
|---|---|
| Tiempos, claves y colores | `estilos/papel-recorte/pantallas.js` |
| Dibujo y cámara (2D + shader) | `estilos/papel-recorte/plantilla.html` |
| Recorte de fotos y clips | `core/recortes.js`, `core/recorte.js` |
| Voz en una sola toma | `core/voz.js` (`vozSeguida`) |
| Golpes y música por tramos | `core/audio.js`, `core/sfx.js` |
| Imágenes y animación | Flow, igual que Historia en tinta (`animarMax`: 4) |

## Diferencias a propósito con la referencia
- El título baja al área segura (y 250 en adelante): arriba lo tapan los botones de TikTok y Reels.
- Deriva lenta en lugar de temblor.
- Sin tráilers, entrevistas ni famosos: imágenes propias.
- El quemado a blanco no pasa de uno por corte (más de 3 destellos por segundo es un riesgo para personas fotosensibles).

## Pendiente
- Versión 16:9 (pide otra composición).
- Ajustar volúmenes con voz y efectos reales; los valores están en `estilo.json` → `sonido`.
