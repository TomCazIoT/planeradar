import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import StackedBarChart, { type ChartBar, type ChartSeries } from "./StackedBarChart";

const SERIES: ChartSeries[] = [
  { key: "jet", label: "Jet", color: "#257de0" },
  { key: "piston", label: "Piston", color: "#00b894" },
  { key: "other", label: "Autre", color: "#6a4ce2" },
];

const BARS: ChartBar[] = [
  {
    key: "a",
    label: "01/12",
    detailLabel: "mardi 1 décembre",
    values: { jet: 3, piston: 1 },
    total: 4,
    note: "9 h de collecte",
  },
  { key: "b", label: "02/12", detailLabel: "mercredi 2 décembre", values: {}, total: null },
  {
    key: "c",
    label: "03/12",
    detailLabel: "jeudi 3 décembre",
    values: {},
    total: 0,
    note: "24 h de collecte",
  },
];

function renderChart() {
  render(
    <StackedBarChart
      title="Passages par jour"
      series={SERIES}
      bars={BARS}
      valueLabel="Passages"
      bucketLabel="Tranche"
      integer
    />,
  );
}

describe("StackedBarChart", () => {
  it("dessine une barre par tranche avec un résumé accessible", () => {
    renderChart();

    expect(screen.getByRole("img", { name: /Passages par jour : 3 tranches/ })).toBeInTheDocument();
    expect(screen.getAllByTestId("chart-bar")).toHaveLength(3);
    expect(screen.getAllByTestId("chart-bar-uncollected")).toHaveLength(1);
  });

  it("légende seulement les catégories présentes et les tranches non collectées", () => {
    renderChart();

    const legend = screen.getByRole("list", { name: "Légende" });
    expect(
      within(legend)
        .getAllByRole("listitem")
        .map((item) => item.textContent),
    ).toEqual(["Jet", "Piston", "Non collecté"]);
  });

  it("propose un tableau équivalent, sans présenter une absence de collecte comme un zéro", () => {
    renderChart();

    fireEvent.click(screen.getByRole("button", { name: "Afficher les données" }));

    const table = screen.getByRole("table", { name: "Passages par jour" });
    const rows = within(table).getAllByRole("row");
    expect(rows[1]).toHaveTextContent("mardi 1 décembre314");
    expect(rows[1]).toHaveTextContent("9 h de collecte");
    expect(rows[2]).toHaveTextContent("Non collecté");
    expect(within(rows[2]).getAllByText("—")).toHaveLength(3);
    expect(rows[3]).toHaveTextContent("jeudi 3 décembre000");
  });

  it("ne dessine rien pour une tranche à venir et ouvre le détail au clic", () => {
    const onBarClick = vi.fn();
    const bars: ChartBar[] = [
      ...BARS.slice(0, 1),
      {
        key: "d",
        label: "04/12",
        detailLabel: "vendredi 4 décembre",
        values: {},
        total: null,
        future: true,
      },
    ];
    const { container } = render(
      <StackedBarChart
        title="Passages par jour"
        series={SERIES}
        bars={bars}
        valueLabel="Passages"
        bucketLabel="Tranche"
        onBarClick={onBarClick}
        clickHint="Cliquer pour voir le jour"
      />,
    );

    expect(screen.queryByTestId("chart-bar-uncollected")).not.toBeInTheDocument();
    expect(screen.queryByText("Non collecté")).not.toBeInTheDocument();
    const hits = container.querySelectorAll(".chart-hit");
    fireEvent.mouseEnter(hits[0]);
    expect(screen.getByText("Cliquer pour voir le jour")).toBeInTheDocument();
    fireEvent.click(hits[0]);
    fireEvent.click(hits[1]);
    expect(onBarClick).toHaveBeenCalledTimes(1);
    expect(onBarClick).toHaveBeenCalledWith(0);
  });

  it("n'ouvre pas une tranche marquée comme non cliquable", () => {
    const onBarClick = vi.fn();
    const { container } = render(
      <StackedBarChart
        title="Passages par heure"
        series={SERIES}
        bars={[{ ...BARS[0], clickable: false }]}
        valueLabel="Passages"
        bucketLabel="Heure"
        onBarClick={onBarClick}
        clickHint="Cliquer pour voir le journal"
      />,
    );

    const hit = container.querySelector(".chart-hit")!;
    fireEvent.mouseEnter(hit);
    fireEvent.click(hit);

    expect(screen.queryByText("Cliquer pour voir le journal")).not.toBeInTheDocument();
    expect(onBarClick).not.toHaveBeenCalled();
  });
});
