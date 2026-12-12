// Ganchos de Monarca (5 dic 2026). Los Shorts se quedaban en ~200 vistas: casi todos abrían con una
// «frase de taza» que ya da la respuesta («Lo que toleras se repite», «Nadie va a venir a rescatarte»).
// Una sentencia así no deja nada pendiente: quien la lee ya entendió y se va. El gancho tiene que ABRIR
// una pregunta que el video cierra al final.
// revisarGancho solo AVISA (no bloquea): es una ayuda para quien escribe el guion, no un juez.

export const FORMULAS = {
  escena: "Escena a media acción: algo que está pasando en tu casa, sin la conclusión («Tu hijo azotó la puerta. Tienes diez segundos…»).",
  error: "El error que casi todos cometen («Si tu hijo te contesta, no lo castigues.»).",
  historia: "Historia real con un detalle que no cuadra («Le torcían la pierna. Epicteto solo le advirtió.»), solo con anécdotas verificadas.",
  pregunta: "Pregunta concreta que el espectador contesta en su cabeza («¿Tu papá alguna vez te dijo te quiero?»).",
  lista: "Número + promesa concreta («3 cosas que un papá estoico nunca dice.»).",
  contradiccion: "Contradicción que pide explicación («El hijo más obediente debería preocuparte más.»).",
};

export const GANCHO_MONARCA = `Gancho (regla del 5 dic 2026: los ganchos-sentencia dejaron los Shorts en ~200 vistas):
- El gancho ABRE una pregunta que el video cierra al final; nunca da la respuesta en la primera frase. Prohibido el gancho-sentencia o «frase de taza» («Lo que toleras se repite», «Nadie va a venir a rescatarte», «Tu mente va primero»).
- Usa una de estas fórmulas y no repitas la misma en dos videos seguidos:
${Object.values(FORMULAS).map((f) => `  · ${f}`).join("\n")}
- 4 a 9 palabras dichas en 2 s o menos, en segunda persona o con una persona concreta; nada de saludos ni «hoy te voy a contar».
- La última frase contesta al gancho (cierra el círculo: dan ganas de volver a verlo).
- Escribe además en "ganchosPrueba" 2 ganchos alternos con fórmulas distintas, para probarlos como reels de prueba.`;

const minus = (s) => String(s || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");

// devuelve { ok, formula, avisos[] }
export function revisarGancho(texto) {
  const t = String(texto || "").replace(/\*/g, "").trim(), m = minus(t);
  const avisos = [];
  if (!t) return { ok: false, formula: null, avisos: ["No hay gancho."] };
  const palabras = t.split(/\s+/).filter(Boolean).length;
  const primera = t.split(/(?<=[.!?…])\s+/)[0] || t, palabras1 = primera.split(/\s+/).length;
  let formula = null;
  const filosofo = /\b(epicteto|seneca|marco aurelio|socrates|diogenes|buda|confucio|lao|frankl|musashi|ali|bentham|tracy)\b/.test(m);
  if (/[¿?]/.test(t)) formula = "pregunta";
  else if (/^(\d+|dos|tres|cuatro|cinco|siete|diez)\b/.test(m)) formula = "lista";
  else if (filosofo && !/^(como|segun|dijo|decia)\b/.test(m)) formula = "historia";
  else if (/^(si|cuando)\b/.test(m) && /\b(no|nunca|deja|para)\b/.test(m)) formula = "error";
  else if (/(\.\.\.|…)$/.test(t) || /\b(acaba de|torcian|dijiste|prometiste|azoto|grito|llego|dijo|se fue|cerro|rompio|estaba|estaban|le estaban)\b/.test(m)) formula = /\b(epicteto|seneca|marco aurelio|socrates|diogenes|buda|confucio|lao)\b/.test(m) ? "historia" : "escena";
  else if (/\b(el|la|lo|los|las)( \w+)? mas\b/.test(m) || /\bno es\b.*\bes\b/.test(m)) formula = "contradiccion";
  else if (/\b(tu|tus)( \w+)? (hijo|bebe|hija|hijos|papa|mama|pareja|esposa|esposo|suegra|suegro|hermano|hermana|amigo|jefe)\b/.test(m) || /^(llevas|llegas|le |te dijo|te grito)/.test(m)) formula = "escena";
  // sentencia cerrada: afirmación corta y general, sin persona concreta, sin pregunta, sin número, sin escena
  const general = /^(lo que|todo|nadie|nada|la vida|el que|quien|la mente|tu mente|el dolor|el miedo|la calma|ser |estar |amar |sentir )/.test(m);
  if (!formula && (general || palabras1 <= 7)) avisos.push("Parece frase-sentencia: da la respuesta de entrada. Ábrelo con una escena, una pregunta, un error común, una historia o un número.");
  if (palabras1 > 9) avisos.push(`La primera frase tiene ${palabras1} palabras: déjala en 9 o menos (≤ 2 s de voz).`);
  if (/^(hola|hoy te|te voy a|en este video|bienvenid)/.test(m)) avisos.push("No abras con saludo ni anuncio: entra directo.");
  return { ok: avisos.length === 0, formula, palabras, avisos };
}
