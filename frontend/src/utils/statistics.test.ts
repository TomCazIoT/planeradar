import { describe, expect, it } from "vitest";

import {
  bucketLabels,
  periodLabel,
  periodRange,
  periodStart,
  shiftDays,
  shiftPeriod,
  slotLabels,
  todayIso,
} from "./statistics";

describe("dates", () => {
  it("calcule les jours locaux sans dépendre du changement d'heure", () => {
    expect(todayIso(new Date("2026-12-01T23:30:00Z"))).toBe("2026-12-02");
    expect(shiftDays("2026-03-30", -1)).toBe("2026-03-29");
    expect(shiftDays("2026-12-31", 1)).toBe("2027-01-01");
  });
});

describe("périodes calendaires", () => {
  it("borne chaque vue sur sa période complète", () => {
    // Mercredi 2 décembre 2026.
    expect(periodRange("day", "2026-12-02")).toEqual(["2026-12-02", "2026-12-02"]);
    expect(periodRange("week", "2026-12-02")).toEqual(["2026-11-30", "2026-12-06"]);
    expect(periodRange("week", "2026-12-06")).toEqual(["2026-11-30", "2026-12-06"]);
    expect(periodRange("month", "2026-02-14")).toEqual(["2026-02-01", "2026-02-28"]);
    expect(periodRange("month", "2028-02-14")).toEqual(["2028-02-01", "2028-02-29"]);
    expect(periodRange("year", "2026-12-02")).toEqual(["2026-01-01", "2026-12-31"]);
  });

  it("navigue d'une période à l'autre sans dériver", () => {
    expect(shiftPeriod("day", "2026-12-01", -1)).toBe("2026-11-30");
    expect(shiftPeriod("week", "2026-12-02", 1)).toBe("2026-12-07");
    expect(shiftPeriod("month", "2026-01-31", 1)).toBe("2026-02-01");
    expect(shiftPeriod("month", "2026-01-15", -1)).toBe("2025-12-01");
    expect(shiftPeriod("year", "2026-06-15", -1)).toBe("2025-01-01");
    expect(periodStart("month", "2026-12-02")).toBe("2026-12-01");
  });

  it("nomme la période affichée", () => {
    expect(periodLabel("day", "2026-12-02")).toBe("mercredi 2 décembre 2026");
    expect(periodLabel("week", "2026-12-02")).toBe("Semaine du 30 nov. au 6 déc. 2026");
    expect(periodLabel("week", "2026-12-30")).toBe("Semaine du 28 déc. 2026 au 3 janv. 2027");
    expect(periodLabel("month", "2026-11-15")).toBe("novembre 2026");
    expect(periodLabel("year", "2026-11-15")).toBe("2026");
  });
});

describe("libellés", () => {
  it("lit l'heure locale de la tranche sans conversion", () => {
    expect(bucketLabels("2026-12-01T14:00:00+01:00", "day")).toEqual(["14 h", "14 h – 15 h"]);
    expect(bucketLabels("2026-11-30T00:00:00+01:00", "week")).toEqual([
      "lun. 30",
      "lundi 30 novembre",
    ]);
    expect(bucketLabels("2026-12-01T00:00:00+01:00", "month")).toEqual(["1", "mardi 1 décembre"]);
    expect(bucketLabels("2026-12-01T00:00:00+01:00", "year")[1]).toBe("décembre 2026");
  });

  it("nomme les créneaux des profils", () => {
    expect(slotLabels(9, "day")).toEqual(["9 h", "9 h – 10 h"]);
    expect(slotLabels(1, "week")).toEqual(["lun", "lundi"]);
    expect(slotLabels(7, "week")[1]).toBe("dimanche");
    expect(slotLabels(3, "year")[1]).toBe("mars");
  });
});
