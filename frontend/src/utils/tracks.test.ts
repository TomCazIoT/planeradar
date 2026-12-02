import { describe, expect, it } from "vitest";

import type { TrackPointData } from "../api/tracks";
import { resolveCssColor } from "./categories";
import { densityStyle, splitTrack } from "./tracks";

function point(longitude: number, interpolated = false): TrackPointData {
  return { latitude: 44.8, longitude, observed_at: "2026-12-01T10:00:00+01:00", interpolated };
}

describe("splitTrack", () => {
  it("regroupe les tronçons mesurés et isole les tronçons estimés", () => {
    const segments = splitTrack([point(0), point(1), point(2, true), point(3), point(4)]);

    expect(segments).toEqual([
      {
        estimated: false,
        points: [
          [44.8, 0],
          [44.8, 1],
        ],
      },
      {
        estimated: true,
        points: [
          [44.8, 1],
          [44.8, 2],
          [44.8, 3],
        ],
      },
      {
        estimated: false,
        points: [
          [44.8, 3],
          [44.8, 4],
        ],
      },
    ]);
  });

  it("ne produit aucun segment pour moins de deux points", () => {
    expect(splitTrack([])).toEqual([]);
    expect(splitTrack([point(0)])).toEqual([]);
  });
});

describe("resolveCssColor", () => {
  it("lit la valeur d'un token CSS et garde une couleur déjà concrète", () => {
    document.documentElement.style.setProperty("--chart-jet", "#257de0");

    expect(resolveCssColor("var(--chart-jet)")).toBe("#257de0");
    expect(resolveCssColor("var(--inconnu)")).toBe("#9aa5b5");
    expect(resolveCssColor("#123456")).toBe("#123456");
  });
});

describe("densityStyle", () => {
  it("rend les tracés plus fins et transparents quand ils sont nombreux", () => {
    expect(densityStyle(10)).toEqual({ weight: 3, opacity: 0.85 });
    expect(densityStyle(400)).toEqual({ weight: 2, opacity: 0.3 });
    expect(densityStyle(3600)).toEqual({ weight: 1.5, opacity: 0.12 });
  });
});
