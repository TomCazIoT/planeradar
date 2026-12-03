import { describe, expect, it } from "vitest";

import { calendarDays } from "./calendar";

function bucket(date: string, total = 0, collected_hours = 0) {
  return { start: `${date}T00:00:00+01:00`, total, counts: {}, collected_hours };
}

describe("calendarDays", () => {
  it("range les jours par semaine commençant le lundi", () => {
    // Le 1er janvier 2026 est un jeudi.
    const buckets = ["01", "02", "03", "04", "05"].map((day) => bucket(`2026-01-${day}`));

    const calendar = calendarDays(buckets, "2026-12-31");

    expect(calendar.days.map((day) => [day.row, day.column])).toEqual([
      [3, 0],
      [4, 0],
      [5, 0],
      [6, 0],
      [0, 1],
    ]);
    expect(calendar.columns).toBe(2);
    expect(calendar.months.map((month) => month.column)).toEqual([0]);
  });

  it("distingue non collecté, zéro passage et jour à venir", () => {
    const calendar = calendarDays(
      [bucket("2026-12-01"), bucket("2026-12-02", 0, 5), bucket("2026-12-03")],
      "2026-12-02",
    );

    expect(calendar.days.map((day) => [day.value, day.future])).toEqual([
      [null, false],
      [0, false],
      [null, true],
    ]);
  });
});
