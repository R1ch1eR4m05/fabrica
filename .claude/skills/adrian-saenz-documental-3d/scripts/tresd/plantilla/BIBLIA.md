# Biblia 3D de «TÍTULO DEL VÍDEO»

<!-- Esta es la biblia de producción del 3D de ESTE vídeo. Rellénala al diseñar el mundo (references/3d-mundo.md de la
     skill explica cómo decidir cada cosa) y mantenla al día: es el encargo que recibe quien construye cada familia de
     planos, junto con references/3d-pieza.md. Lo que aquí no se decide, se improvisa plano a plano y el vídeo deja de
     parecer UN mundo. Borra estos comentarios cuando esté escrita. Como ejemplo de una biblia terminada (de otro vídeo,
     con otro mundo): ejemplos/crackas-3d/BIBLIA.md. -->

Documental de N minutos, 24 fps, 1920x1080. Los gráficos se hacen en 3D con Blender (EEVEE) desde Python, plano a plano,
con los tiempos de la voz. Son N planos («encargos», `tresd/encargos.json`) y N segundos.

Referencia de oficio (luz, densidad de detalle, cámara; no sus objetos): …

## 1. El mundo

<!-- Dónde ocurre todo: QUÉ superficie (de qué está hecha, a qué escala se mira), a qué hora, qué hay encima. Sale de
     la historia: quiénes son, qué tocan, dónde trabajan. Dos o tres frases que un modelador pueda ver. -->

Los ambientes (`escenario.AMBIENTES`; `tresd/ambientes.json` y `mundo.json` dicen cuál toca en cada plano):

| Ambiente | Cuándo | Luz |
|---|---|---|
| `…` | quién protagoniza, qué momento | de dónde viene la luz cálida, de dónde la fría, qué brilla al fondo |

Paleta (en `tresd/mundo.json`; en el código, `PAL["acento"]`…): fondo `#…`, texto `#…`, **acento `#…`** (lo que se
nombra), **corte `#…`** (solo lo que se rompe, se cierra o se tacha), cálida `#…`, fría `#…`.
Tipografías: titular …, mono …, texto ….
Motivo que se repite: …

## 2. Los registros visuales (y ninguno más)

<!-- Dos o tres maneras de enseñar las cosas, cada una atada a un bando o a un tipo de contenido de ESTA historia, con
     su lista de objetos. Y la lista de lo que queda FUERA aunque apetezca. -->

1. **…** — de quién o de qué es; en qué objetos vive el texto; cómo se anima; cuál es el listón.
2. **…** — …

Fuera: …

## 3. Los recursos que no se repiten

<!-- Los dispositivos con mucha personalidad (el que más guste será el que más se quiera repetir): en qué planos van,
     tres o cuatro como mucho y nunca seguidos. Y las puestas alternativas para lo que sale muchas veces (una lista de
     cosas que se nombran, una cifra, una cita). -->

## 4. Lo que es de este vídeo en el código

- `tresd/lib/escenario.py`: la superficie, los ambientes, el atrezo y los soportes de los enlaces.
- Familias (`tresd/lib/p_<familia>.py`) y quién las lleva: …
- Pintores de texturas (`tresd/pinta_<modulo>.py`): …
- Presupuesto: N s por fotograma como mucho a tamaño completo (medido en este ordenador: N s en una escena normal).

## 5. Órdenes del usuario sobre el 3D (mandan sobre todo lo anterior)

<!-- Lo que diga al ver las pruebas, con sus palabras y la fecha. Cada corrección suya es una regla para TODO el
     vídeo, no solo para el plano que señaló. -->

## 6. Fallos vistos y que hay que cazar en todos los planos

<!-- Lo que se encuentre al revisar a tamaño completo (references/3d-mundo.md, «Los fallos de geometría»): qué era y
     cómo se arregló, para que no vuelva a salir en otra familia. -->
