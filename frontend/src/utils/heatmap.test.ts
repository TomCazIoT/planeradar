import { describe, expect, it } from "vitest";

import { heatLegend, heatLevel, heatScale } from "./heatmap";

describe("classes des cartes de chaleur", () => {
  it("répartit des comptages en classes entières", () => {
    const scale = heatScale(10, true);

    expect([0, 1, 3, 4, 10].map((value) => heatLevel(value, scale))).toEqual([0, 1, 1, 2, 4]);
    expect(heatLegend(10, scale)).toEqual(["0", "1 à 3", "4 à 6", "7 à 9", "10 à 12"]);
  });

  it("n'annonce que les classes utiles pour de petits comptages", () => {
    expect(heatLegend(2, heatScale(2, true))).toEqual(["0", "1", "2"]);
    expect(heatLegend(0, heatScale(0, true))).toEqual(["0"]);
  });

  it("répartit des moyennes en quatre classes égales", () => {
    const scale = heatScale(2, false);

    expect([0, 0.01, 0.5, 0.51, 2].map((value) => heatLevel(value, scale))).toEqual([
      0, 1, 1, 2, 4,
    ]);
    expect(heatLegend(2, scale)).toEqual(["0", "plus de 0 à 0,5", "0,5 à 1", "1 à 1,5", "1,5 à 2"]);
  });
});
