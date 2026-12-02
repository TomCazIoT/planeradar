import { describe, expect, it } from "vitest";

import { labelStep, niceScale, roundedTopRectPath, scaleTicks } from "./chart";

describe("niceScale", () => {
  it("arrondit la borne haute à une graduation lisible", () => {
    expect(niceScale(10)).toEqual({ max: 10, step: 2.5 });
    expect(niceScale(37)).toEqual({ max: 40, step: 10 });
    expect(niceScale(1.67)).toEqual({ max: 2, step: 0.5 });
    expect(niceScale(0.32)).toEqual({ max: 0.4, step: 0.1 });
  });

  it("impose des graduations entières pour les comptages", () => {
    expect(niceScale(2, 4, true)).toEqual({ max: 2, step: 1 });
    expect(niceScale(10, 4, true)).toEqual({ max: 12, step: 3 });
  });

  it("donne une échelle par défaut sans donnée", () => {
    expect(niceScale(0)).toEqual({ max: 1, step: 1 });
    expect(niceScale(Number.NaN)).toEqual({ max: 1, step: 1 });
  });
});

describe("scaleTicks", () => {
  it("liste les graduations de 0 à la borne haute", () => {
    expect(scaleTicks({ max: 2, step: 0.5 })).toEqual([0, 0.5, 1, 1.5, 2]);
  });
});

describe("labelStep", () => {
  it("espace les étiquettes quand les barres sont nombreuses", () => {
    expect(labelStep(7, 600)).toBe(1);
    expect(labelStep(744, 600)).toBe(68);
  });
});

describe("roundedTopRectPath", () => {
  it("limite l'arrondi à la hauteur de la barre", () => {
    expect(roundedTopRectPath(0, 10, 20, 2, 4)).toBe("M0,12 V12 Q0,10 2,10 H18 Q20,10 20,12 V12 Z");
  });
});
