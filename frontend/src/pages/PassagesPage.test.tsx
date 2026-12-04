import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import PassagesPage from "./PassagesPage";

const PASSAGE = {
  id: 7,
  site_id: 1,
  site_name: "Domicile",
  icao24: "abc123",
  callsign: "AFR123",
  started_at: "2026-12-01T09:00:00+00:00",
  ended_at: "2026-12-01T09:02:05+00:00",
  status: "INTERRUPTED",
  entry_time_estimated: false,
  exit_time_estimated: false,
  min_distance_m: 1234.4,
  duration_seconds: 125,
};

function jsonResponse(payload: unknown, status = 200): Response {
  return { ok: status < 300, status, json: async () => payload } as Response;
}

function stubApi(handler?: (url: string) => Response | undefined) {
  const fetchMock = vi.fn(async (url: string) => {
    const custom = handler?.(url);
    if (custom) return custom;
    if (url.startsWith("/api/sites/")) {
      return jsonResponse({ count: 0, next: null, previous: null, results: [] });
    }
    return jsonResponse({ count: 60, next: null, previous: null, results: [PASSAGE] });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function passageUrls(fetchMock: ReturnType<typeof stubApi>): string[] {
  return fetchMock.mock.calls.map(([url]) => url).filter((url) => url.startsWith("/api/passages/"));
}

function renderList() {
  render(
    <MemoryRouter initialEntries={["/passages"]}>
      <PassagesPage />
    </MemoryRouter>,
  );
}

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("Journal des passages (liste)", () => {
  it("affiche une page de 25 passages et pagine côté serveur", async () => {
    const fetchMock = stubApi();
    renderList();

    expect(await screen.findByRole("link", { name: "AFR123" })).toHaveAttribute(
      "href",
      "/passages/7",
    );
    expect(screen.getByText("60 passages")).toBeInTheDocument();
    expect(screen.getByText("Interrompu")).toBeInTheDocument();
    expect(screen.getByText("2 min 5 s")).toBeInTheDocument();
    expect(passageUrls(fetchMock)).toEqual(["/api/passages/?page=1&page_size=25"]);

    fireEvent.click(screen.getByRole("button", { name: "Suivant" }));

    await waitFor(() =>
      expect(passageUrls(fetchMock).at(-1)).toBe("/api/passages/?page=2&page_size=25"),
    );
    expect(screen.getByText("Page 2 sur 3")).toBeInTheDocument();
  });

  it("attend la fin de la frappe et revient à la première page", async () => {
    const fetchMock = stubApi();
    renderList();
    await screen.findByRole("link", { name: "AFR123" });
    fireEvent.click(screen.getByRole("button", { name: "Suivant" }));
    await waitFor(() => expect(passageUrls(fetchMock).at(-1)).toContain("page=2"));

    vi.useFakeTimers();
    const field = screen.getByLabelText("Indicatif");
    fireEvent.change(field, { target: { value: "D" } });
    fireEvent.change(field, { target: { value: "DLH" } });
    const before = passageUrls(fetchMock).length;
    await act(async () => {
      vi.advanceTimersByTime(399);
    });
    expect(passageUrls(fetchMock).length).toBe(before);
    await act(async () => {
      vi.advanceTimersByTime(1);
    });
    vi.useRealTimers();

    await waitFor(() =>
      expect(passageUrls(fetchMock).at(-1)).toBe("/api/passages/?page=1&page_size=25&callsign=DLH"),
    );
    expect(passageUrls(fetchMock).filter((url) => url.includes("callsign"))).toHaveLength(1);
  });

  it("affiche l'erreur de l'API puis la retire quand le filtre redevient valide", async () => {
    stubApi((url) =>
      url.includes("date_from=")
        ? jsonResponse(
            { date_to: ["La date de fin doit être postérieure à la date de début."] },
            400,
          )
        : undefined,
    );
    renderList();
    await screen.findByRole("link", { name: "AFR123" });

    fireEvent.change(screen.getByLabelText("Du"), { target: { value: "2026-12-05" } });
    expect(await screen.findByRole("alert")).toHaveTextContent("postérieure");

    fireEvent.change(screen.getByLabelText("Du"), { target: { value: "" } });
    await waitFor(() => expect(screen.queryByRole("alert")).not.toBeInTheDocument());
  });
});

describe("PassagesPage, filtres portés par l'URL", () => {
  it("reprend le jour, l'heure et le site, et ignore les valeurs invalides", async () => {
    const fetchMock = stubApi();

    render(
      <MemoryRouter
        initialEntries={["/passages?date_from=2026-12-02&date_to=nimporte&hour=0&site=1"]}
      >
        <PassagesPage />
      </MemoryRouter>,
    );

    await waitFor(() => expect(passageUrls(fetchMock).length).toBeGreaterThan(0));
    const url = passageUrls(fetchMock)[0];
    expect(url).toContain("date_from=2026-12-02");
    expect(url).toContain("hour=0");
    expect(url).toContain("site=1");
    expect(url).not.toContain("date_to");
    expect(screen.getByLabelText("Heure de début")).toHaveValue("0");
    expect(screen.getByText("Plus de filtres").closest("details")).toHaveAttribute("open");
  });
});
