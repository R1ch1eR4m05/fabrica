# Problemas frecuentes de la fase 3D

Para la instalación de la skill, el plan, el render del vídeo y el sonido, `references/problemas.md`. Aquí, lo del
3D. Los registros de cada lanzamiento de Blender están en `<PROYECTO>/tresd/registros/` (el último, al final de la
salida de `rb.py`); los del ensayo, en `tresd/registros/ensayo/`.

## Blender y la gráfica

| Qué pasa | Por qué | Qué se hace |
|---|---|---|
| `[rb] no encuentro Blender 5.2` | No está instalado, o el que hay es de otra versión | `blender.py --comprobar`; con el sí del usuario, `blender.py --instalar`. No uses un Blender de otra versión: cambia la interfaz de Python |
| `--instalar` falla al bajar o «llegó dañado» | Red, o la descarga se cortó | Se relanza: reintenta y comprueba la huella. Si la red del usuario no deja, que lo baje él de blender.org (la versión exacta que dice `--comprobar`), lo descomprima donde quiera y se use con `BLENDER=<ruta al ejecutable>` en el entorno |
| `[rb] la gráfica está ocupada… espero mi turno` | Hay otro render en marcha (la cola, otra prueba, otra sesión) | Nada: es normal, espera. `lanzar.py estado` dice qué está corriendo |
| Espera eterna y no hay ningún Blender abierto | Un cerrojo huérfano de un proceso que murió a medio escribir | Se limpia solo a los 20 segundos; si no, borra `grafica.cerrojo` de la carpeta propia de la skill (solo si de verdad no hay ningún Blender corriendo) |
| `LA GRÁFICA NO RESPONDE` y la cola se para | La tarjeta se ha caído (calor, alimentación, controlador). Pasó con dos renders a la vez | No relances nada. Díselo al usuario: suele hacer falta reiniciar el equipo, y eso lo decide él. Después, `lanzar.py seguir`: no se pierde nada |
| El equipo se reinició solo en mitad de la cola | Lo mismo, más grave | Al volver: `lanzar.py estado` (dirá «cortado»), comprobar la gráfica y `lanzar.py seguir`. Si se repite con un solo render a la vez, el problema es del equipo: baja la carga (`COLA_EXTRA="--muestras 32"`), deja descansar la tarjeta y avisa al usuario |
| Va a más de 2,5 s por fotograma | Escena demasiado pesada o gráfica justa | Mira qué familia es (el parte `cola.json` lo dice por plano): menos polígonos (instancias), menos volumen de bruma, menos luces con sombra, `MUESTRAS = 32` en ese módulo. Si es todo el vídeo, la gráfica no llega: díselo al usuario con el plazo real |
| Blender se cierra sin error a mitad de una toma | Memoria gráfica agotada | Lo mismo: aligerar la escena. Las texturas pintadas, a 2K como mucho. Cierra lo que use la gráfica (un navegador con vídeo, un juego) |
| En Mac, la primera toma tarda mucho en arrancar | Compila los sombreadores la primera vez | Esperar; las siguientes arrancan antes |

## Construyendo piezas

| Qué pasa | Por qué | Qué se hace |
|---|---|---|
| `ModuleNotFoundError: p_<familia>` | Falta el módulo de esa familia | Escribirlo, o dejar ese plano en 2D (`familias.json` → `fuera`) |
| `estas familias no tienen todavía pieza(e, f0)` al montar una racha | Una racha solo se rueda entera cuando todas sus familias cumplen el contrato | Probar el plano suelto (sin `--sec`) y acabar la familia que falta |
| Error de Python con una función de Blender que «debería existir» | Se está usando la interfaz de una versión anterior | Usar lo de `comun.py` (motor, compositor, curvas por capas ya están resueltos ahí); si hace falta algo nuevo, probarlo en un guion pequeño con `rb.py --guion` |
| `[aviso] falta la tipografía …` y el texto sale con otra letra | `mundo.json` no tiene las fuentes del vídeo o el archivo no está en `fuentes/` | `fuentes.py --proyecto … --familia "…:400,700"`, mirar cómo se llaman los archivos y apuntarlos en `tresd/mundo.json` |
| `pinta … falló` | El pintor (`pinta_<modulo>.py`) tiene un error, o falta la función | El mensaje trae el error de Python. Se prueba fuera de Blender: `"$PY" <PROYECTO>/tresd/pinta.py modulo.funcion '{"texto": "…"}'` |
| La textura no cambia aunque cambie el pintor | Se guarda por la huella de los DATOS, no del código | Borra el PNG de `tresd/tex/` o pasa `_repinta=True` una vez |
| El plano sale negro o casi | La pieza no cuelga de `raiz` (se quedó en el origen mientras la estación está en otro sitio), o las claves no llevan `f0` | Todo colgado de UNA raíz; todas las claves en `f0 + …` |
| En una racha, una pieza aparece antes de tiempo o no aparece | Claves en fotograma local en vez de `f0 + f` | `F = lambda t: seg(t, ini=1 + f0)` para todo |
| El texto entra antes de que se diga | Se repartió a ojo | El segundo exacto está en `e["cuando"]` o, palabra a palabra, en `e["voz"]` |
| `expo.py`: LECHOSO | La bruma o un relleno levantan los negros | Bruma más fina o más baja; menos relleno. No se arregla con exposición |
| `expo.py`: APAGADO | No hay nada que brille | Un acento: un canto que coja luz, un práctico pequeño, la palabra clave con `mat_letra_clave()` |
| `expo.py`: DEMASIADA LUZ / QUEMADO | Un papel o una pantalla expuestos como una sábana | Bajar la emisión (1-6) o la luz que le cae; un papel blanco es gris claro |
| Fotogramas casi negros en mitad de un viaje entre dos piezas | El barrido cruza superficie sin luz | El compositor ya lo evita (barrido con corte y luz de viaje). Si pasa, la pieza tiene `llegada`/`despedida` muy largas para su duración: acórtalas |
| Geometría cortada, cruzada o duplicada que solo se ve a tamaño real | El atrezo pisa la pieza, el borde del cuadro o a otro objeto; caras a la misma altura | `recortes.py`. Agrandar la `caja` de la pieza, quitar ese objeto o separar las caras (unas décimas de milímetro). Si no se arregla bien, se quita |

## Enlaces, cola y montaje

| Qué pasa | Por qué | Qué se hace |
|---|---|---|
| `[aviso] enlace … no cabe … se omite` | El plano es corto o la pieza deja poca `llegada`/`despedida` | Forzarlo con `"n": 12` (o 14, 16) en `enlaces_elegidos.json` y volver a lanzar `enlaces_plan.py`, o quitar ese enlace |
| El barrido de un enlace pasa por uno o varios fotogramas casi negros | Entre la pieza y el soporte hay tablero oscuro y la luz de viaje no llega | `"luz": 6` (o más) en ese enlace de `enlaces_elegidos.json`; si no mejora, la cámara cruza vacío: prueba `"lado"` al otro lado, o acéptalo si son uno o dos fotogramas |
| Un plano con enlace `entra` acaba en ocho o doce fotogramas negros | La limpieza de atrezo de la familia retiró el soporte del enlace (cuelga del mismo contenedor que el atrezo) | Las funciones que limpian (`despeja`, `sin_asomos`, `limpia_mitad` o las tuyas) no deben tocar los objetos `enlace_*`: fíltralos al listar el atrezo |
| Tras un corte de barrido asoma tres o cuatro fotogramas el atrezo de la estación anterior y desaparece de golpe | Antes el contenido de la estación que se deja aguantaba hasta el final del barrido | Ya lo hace `escena.py`: en un barrido con corte, lo de la estación anterior se apaga en el corte. Si lo ves, es una caja 3D antigua: copia `escena.py` de la skill |
| Bajo cada palabra subrayada o resaltada «a rotulador» sale un recuadro gris | La capa que dice CUÁNDO entra cada trazo (la caja de tiempos) es más ancha que la tinta, y la transparencia de la tinta no llega limpia al material | Pinta la capa de tiempos solo donde hay tinta (la tinta dilatada unos píxeles; fuera, «nunca») y cambia la versión de la textura para que se repinte |
| En un impreso se llegan a leer letras al azar | El texto mudo de relleno sale grande o poco emborronado | Barritas en vez de letras para todo lo que no se sabe qué dice. Lo que se lea, que sea verdad o que no esté |
| Un punto blanco nítido y suelto junto a una pantalla en penumbra | Un piloto del fondo cae a foco en el cuadro | Quita los pilotos que caigan en cuadro en ESE plano (con texto a un lado, los de la mitad libre ya se quitan) |
| Un rectángulo de luz de cantos duros al fondo (una ventana, una cortina encendida) cortado por el cuadro o por un monitor | Un plano emisivo sin fundido en los bordes | Funde la emisión hacia los cuatro bordes del plano (u·(1-u)·v·(1-v)); en redondo parece una luna |
| `enlace … el plano de al lado no es vídeo real` | El vecino es otro gráfico o un plano rehecho en 3D | Ese enlace no tiene sentido ahí: quítalo. `enlaces_plan.py --candidatos` lista los posibles |
| Se nota un salto de color justo en el corte con el clip | El fundido del extremo no se hizo | La cola lo hace sola; a mano: `"$PY" <PROYECTO>/tresd/lib/transiciones.py funde <carpeta de la toma> --donde final` (o `inicio`) y `post.py` |
| `AVISO … el clip 3D dura X y el plano Y` al sustituir | Cambió la voz o el plan después de renderizar | `encargos.py` y `cola.py --ids <esos> --pisa`. Por eso la voz se cierra antes de la cola |
| `montaje.json ya está sustituido` | Se lanzó `sustituye.py` o `enlaces_plan.py` sobre un montaje ya cambiado | `plan.py montar` primero. El orden es montar → sustituye → banda → render |
| Tras `plan.py montar`, el vídeo vuelve a salir con los gráficos planos | Montar reescribe el montaje | Pasar otra vez `sustituye.py` |
| Los gráficos 3D han perdido su sonido (el tecleo, el golpe) | No había foto de los sonidos del montaje original | `encargos.py` (rehace `tresd/original/eventos.json` con el montaje limpio) y sustituir otra vez |
| La cola da «saltado» y el plano sigue mal | Ya tenía todos sus fotogramas | `--pisa` con esos ids (si va en una racha, se rueda la racha entera) |
| La cola acabó con «parados» | Se pidió parar, o la gráfica dejó de responder | `lanzar.py estado` y, cuando proceda, `lanzar.py seguir` |
| La sesión se cortó con la cola en marcha | — | Si se lanzó con `lanzar.py`, sigue sola: `lanzar.py estado`. Si se lanzó a mano, murió con la sesión: relánzala con `lanzar.py`; reanuda |
| Un número o una letra grande PARPADEA (un fotograma claro, el siguiente gris) | Una luz que se mueve detrás de unas lamas o una rejilla: las franjas corren por la pieza a casi media franja por fotograma | Quitar las lamas o frenar la luz hasta menos de un décimo de franja por fotograma. Se confirma con una hoja de 12 a 16 fotogramas SEGUIDOS del plano, no con tres sueltos |
| Una pantalla del fondo parpadea o desaparece un fotograma (a veces medio rectángulo, en diagonal) | El plano de la imagen está a centésimas de milímetro del vidrio que tiene debajo y, de lejos, se pelean por salir delante | Separarlos al menos 0,4 mm (`atrezo.py`: monitor, portátil, móvil y tableta ya lo llevan) |
| El último fotograma de un macro sale negro antes del plano siguiente | El barrido con corte desplazaba la cámara 24 cm y sacaba la pieza entera del cuadro | Ya está limitado en `escena.py` (un tercio de la distancia de la cámara a lo que mira). Mira siempre los 3 fotogramas de cada lado de un corte dentro de una racha |
| Al cambiar una pieza de una racha, los planos de detrás salen con otro atrezo | El azar de la toma se reparte en orden: una estación menos mueve las semillas y el sitio de todas las siguientes | No quites la estación: `tresd/continuaciones.json` la deja de fantasma. Compara siempre dos o tres fotogramas de los planos siguientes con la versión anterior |
| La frase grande tapa el plano 3D | La capa `dice` está centrada | CSS en `estilo.css` para moverla (ejemplo en `ejemplos/crackas-3d/estilo_v2.css`) y `sustituye.py --frase-nitida` |
| El disco se llena | Los fotogramas: unos 2 MB cada uno | Los de planos ya pasados a clip y revisados se pueden borrar (`tresd/renders/<id>/`); pregunta antes. Las pruebas viejas de `tresd/pruebas/`, también |

## Lo que la revisión del 3D no ve

Ni `expo.py` ni el ensayo saben si un plano es bonito, si se entiende o si repite al anterior. Eso se mira: las
hojas de conjunto, seguidas; cada plano a tamaño real; el vídeo montado, con sonido si se puede. Y al usuario se le
dice lo que no se ha podido comprobar.
