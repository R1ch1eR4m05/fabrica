import { test } from "node:test";
import assert from "node:assert/strict";
import { revisarGancho, FORMULAS } from "../core/gancho.js";

test("los ejemplos de cada fórmula pasan", () => {
  for (const [k, f] of Object.entries(FORMULAS)) {
    const ej = f.match(/«(.+?)»/)[1], r = revisarGancho(ej);
    assert.ok(r.ok, `${k}: ${ej} → ${r.avisos}`);
  }
});
test("las frases-sentencia avisan", () => {
  for (const g of ["Lo que toleras se repite.", "Nadie va a venir a rescatarte.", "Tu enojo es el negocio de otros.", "Todo cambia, incluso la noche."])
    assert.equal(revisarGancho(g).ok, false, g);
});
