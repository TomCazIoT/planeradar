import { describe, expect, it } from "vitest";

import { formatAltitude, formatDuration } from "./format";

describe("formatDuration", () => {
  it("affiche les secondes, minutes et heures", () => {
    expect(formatDuration(0)).toBe("0 s");
    expect(formatDuration(45)).toBe("45 s");
    expect(formatDuration(125)).toBe("2 min 5 s");
    expect(formatDuration(3725)).toBe("1 h 02 min");
  });

  it("signale une durée indisponible sans l'inventer", () => {
    expect(formatDuration(null)).toBe("—");
    expect(formatDuration(-5)).toBe("—");
  });
});

describe("formatAltitude", () => {
  it("arrondit au mètre", () => {
    expect(formatAltitude(812.6)).toBe("813 m");
    expect(formatAltitude(0)).toBe("0 m");
  });

  it("signale une altitude indisponible", () => {
    expect(formatAltitude(null)).toBe("—");
  });
});
