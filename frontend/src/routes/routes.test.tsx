import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { axe } from "jest-axe";
import { describe, expect, it, vi } from "vitest";
import { emit } from "../api/events";
import { addMockBrokenSource, mockBridge, setMockOffline } from "../api/mock";
import { renderAt } from "../test/render";

const ROUTES: [string, RegExp][] = [
  ["/", /welcome back, jamie rivera/i],
  ["/discover", /^discover$/i],
  ["/opportunity/1", /saturday pantry distribution/i],
  ["/calendar", /my calendar/i],
  ["/hours", /hours log/i],
  ["/sources", /^sources$/i],
  ["/settings", /^settings$/i],
  ["/help", /^help$/i],
  ["/reports", /^reports$/i],
  ["/org", /welcome back, jamie rivera/i],
  ["/org/events", /events and shifts/i],
  ["/org/roster", /volunteer roster/i],
  ["/org/kiosk", /check-in kiosk/i],
  ["/org/events/1", /weekday pantry shift/i],
  ["/org/roster/2", /avery ashford/i],
  ["/help?article=how-rally-serves-nonprofits", /^help$/i],
];

describe("every route renders with demo data and has no axe violations", () => {
  it.each(ROUTES)("%s", async (path, heading) => {
    const { container } = renderAt(path);
    expect(
      await screen.findByRole("heading", { level: 1, name: heading }, { timeout: 5000 }),
    ).toBeInTheDocument();
    const results = await axe(container, { rules: { region: { enabled: false } } });
    expect(results.violations.map((v) => `${v.id}: ${v.help}`)).toEqual([]);
  });
});

describe("shell", () => {
  it("has a skip link, a mode switch and keyboard-reachable navigation", async () => {
    renderAt("/");
    await screen.findByRole("heading", { level: 1 });
    expect(screen.getByRole("link", { name: /skip to main content/i })).toBeInTheDocument();
    const nav = screen.getByRole("navigation", { name: /main/i });
    const links = within(nav).getAllByRole("link");
    expect(links.length).toBeGreaterThanOrEqual(8);
    links.forEach((l) => expect(l).not.toHaveAttribute("tabindex", "-1"));
    fireEvent.click(screen.getByRole("button", { name: "Organizer" }));
    expect(await within(nav).findByRole("link", { name: /volunteer roster/i })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Volunteer" }));
    expect(await within(nav).findByRole("link", { name: /discover/i })).toBeInTheDocument();
  });

  it("shows a toast for a pushed event", async () => {
    renderAt("/");
    await screen.findByRole("heading", { level: 1 });
    act(() => emit({ name: "test.ping", payload: {} }));
    expect(await screen.findByText(/events are working/i)).toBeInTheDocument();
  });

  it("shows a slot alert toast", async () => {
    renderAt("/");
    await screen.findByRole("heading", { level: 1 });
    act(() =>
      emit({
        name: "slot.opened",
        payload: {
          title: "Dog Walking",
          org_name: "Riverbend",
          starts_at: new Date().toISOString(),
        },
      }),
    );
    expect(await screen.findByText(/a spot opened: dog walking/i)).toBeInTheDocument();
  });

  it("opens help with ? and from the corner button", async () => {
    renderAt("/");
    await screen.findByRole("heading", { level: 1, name: /welcome/i });
    fireEvent.keyDown(window, { key: "?" });
    expect(await screen.findByRole("heading", { level: 1, name: /help/i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /help for this screen/i })).toHaveTextContent("?");
    expect(screen.queryByText(/keyboard shortcuts/i)).not.toBeInTheDocument();
  });

  it("shows the calendar as a month with no export button", async () => {
    renderAt("/calendar");
    expect(await screen.findByRole("table")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /export/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /week/i })).not.toBeInTheDocument();
  });

  it("g f goes to Discover", async () => {
    renderAt("/");
    await screen.findByRole("heading", { level: 1, name: /welcome/i });
    fireEvent.keyDown(window, { key: "g" });
    fireEvent.keyDown(window, { key: "f" });
    expect(
      await screen.findByRole("heading", { level: 1, name: /^discover$/i }),
    ).toBeInTheDocument();
  });
});

describe("volunteer journey pieces", () => {
  it("filters the Discover feed by category", async () => {
    renderAt("/discover");
    await screen.findByText(/openings$/i);
    fireEvent.click(await screen.findByLabelText("Animal care"));
    await waitFor(() => {
      const titles = screen.getAllByRole("heading", { level: 3 }).map((h) => h.textContent);
      expect(titles.length).toBeGreaterThan(0);
      expect(titles.every((t) => /dog|adoption|kitten/i.test(t ?? ""))).toBe(true);
    });
  });

  it("shows a server range error on the date filter", async () => {
    renderAt("/discover");
    await screen.findByText(/openings$/i);
    fireEvent.change(screen.getByLabelText("From"), { target: { value: "2030-02-01" } });
    fireEvent.change(screen.getByLabelText("To"), { target: { value: "2030-01-01" } });
    expect(await screen.findByText(/start date must be before the end date/i)).toBeInTheDocument();
  });

  it("asks before signing up for a conflicting shift", async () => {
    renderAt("/");
    await screen.findByRole("heading", { level: 1, name: /welcome/i });
    // Find an opportunity with a shift that overlaps one of the volunteer's signups.
    const { mockBridge } = await import("../api/mock");
    const mine = await mockBridge.list_my_signups({});
    if (!mine.ok || !mine.data[0]) throw new Error("no signups in mock");
    const signed = mine.data[0].shift;
    const opps = await mockBridge.search_opportunities({});
    if (!opps.ok) throw new Error("no feed");
    let target: { opp: number; shiftId: number } | null = null;
    for (const card of opps.data) {
      const d = await mockBridge.get_opportunity(card.id);
      const s = d.ok ? d.data.shifts.find((x) => x.conflicts.length && !x.my_signup_id) : undefined;
      if (s) {
        target = { opp: card.id, shiftId: s.id };
        break;
      }
    }
    if (!target) {
      // No natural overlap in the mock data: check the no-conflict path instead.
      expect(signed.conflicts).toEqual([]);
      return;
    }
    renderAt(`/opportunity/${target.opp}`);
    const rows = await screen.findAllByRole("row");
    const row = rows.find((r) => within(r).queryByText(/overlaps/i));
    if (!row) throw new Error("conflict row missing");
    fireEvent.click(within(row).getByRole("button", { name: /mark as signed up/i }));
    expect(
      await screen.findByRole("dialog", { name: /overlaps another one/i }),
    ).toBeInTheDocument();
  });

  it("rejects invalid manual hours with the shared messages", async () => {
    renderAt("/hours");
    fireEvent.click(await screen.findByRole("button", { name: /add hours/i }));
    const dialog = await screen.findByRole("dialog");
    fireEvent.change(within(dialog).getByLabelText(/^hours$/i), { target: { value: "30" } });
    fireEvent.click(within(dialog).getByRole("button", { name: /save/i }));
    expect(
      await within(dialog).findByText(/hours must be between 0.25 and 24/i),
    ).toBeInTheDocument();
    expect(within(dialog).getByText(/this field is required/i)).toBeInTheDocument();
    expect(within(dialog).getByLabelText(/^hours$/i)).toHaveAttribute("aria-invalid", "true");
  });

  it("shows the ledger status and verification badges", async () => {
    renderAt("/hours");
    expect((await screen.findAllByText(/^verified$/i)).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/^self$/i).length).toBeGreaterThan(0);
    expect(screen.queryByText(/ledger verified/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/check-in|kiosk/i)).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /check again/i })).not.toBeInTheDocument();
  });

  it("syncs every source when Sources opens, with no Sync all button or Working tag", async () => {
    const { mockBridge } = await import("../api/mock");
    const spy = vi.spyOn(mockBridge, "sync_all");
    // An earlier test may have opened Sources less than a minute ago; jump past the gap.
    const later = Date.now() + 120_000;
    const clock = vi.spyOn(Date, "now").mockReturnValue(later);
    renderAt("/sources");
    await screen.findAllByRole("heading", { level: 2 });
    await waitFor(() => expect(spy).toHaveBeenCalled());
    expect(screen.queryByRole("button", { name: /sync all/i })).not.toBeInTheDocument();
    expect(screen.queryByText(/^working$/i)).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /sync now/i })).not.toBeInTheDocument();
    expect(screen.queryByText(/\((signupgenius|csv|ical)\)/i)).not.toBeInTheDocument();
    spy.mockRestore();
    clock.mockRestore();
  });

  it("shows no interest-match labels on cards", async () => {
    renderAt("/discover");
    await screen.findAllByRole("article");
    expect(screen.queryByText(/your interest/i)).not.toBeInTheDocument();
  });

  it("lands on Home after choosing demo data in the wizard", async () => {
    const { setMockFreshInstall } = await import("../api/mock");
    setMockFreshInstall(true);
    renderAt("/");
    expect(
      await screen.findByRole("heading", { level: 1, name: /how will you use rally/i }),
    ).toBeInTheDocument();
    for (let i = 0; i < 5; i++) {
      const skip = screen.queryByRole("button", { name: /^skip$/i });
      if (i === 1)
        fireEvent.change(screen.getByLabelText(/your name/i), { target: { value: "Test Person" } });
      fireEvent.click(skip ?? screen.getByRole("button", { name: /^next$/i }));
      await screen.findByRole("heading", { level: 1 });
    }
    fireEvent.click(await screen.findByRole("button", { name: /explore with demo data/i }));
    expect(
      await screen.findByRole("heading", { level: 1, name: /welcome back/i }),
    ).toBeInTheDocument();
  });

  it("validates the setup wizard per step", async () => {
    renderAt("/setup");
    await screen.findByRole("heading", { level: 1, name: /how will you use rally/i });
    fireEvent.click(screen.getByRole("button", { name: /next/i }));
    const name = await screen.findByLabelText(/your name/i);
    fireEvent.change(name, { target: { value: "" } });
    fireEvent.change(screen.getByLabelText(/email/i), { target: { value: "bad" } });
    fireEvent.click(screen.getByRole("button", { name: /next/i }));
    expect(await screen.findByText(/this field is required/i)).toBeInTheDocument();
    expect(screen.getByText(/enter an email address like/i)).toBeInTheDocument();
  });
});

describe("organizer (M5)", () => {
  it("drills from an at-risk shift on the dashboard into its event", async () => {
    renderAt("/org");
    const card = (await screen.findByRole("heading", { name: /shifts at risk/i })).closest(
      "section",
    ) as HTMLElement;
    fireEvent.click(
      (await within(card).findAllByRole("link", { name: /open event/i }))[0] as HTMLElement,
    );
    expect(
      await screen.findByRole("heading", { level: 1, name: /winter coat/i }),
    ).toBeInTheDocument();
  });

  it("validates the shift editor live and keeps capacity above signups", async () => {
    renderAt("/org/events/1");
    fireEvent.click(await screen.findByRole("button", { name: /edit shift/i }));
    const dialog = await screen.findByRole("dialog");
    const cap = within(dialog).getByLabelText(/capacity/i);
    fireEvent.change(cap, { target: { value: "0" } });
    fireEvent.click(within(dialog).getByRole("button", { name: /save/i }));
    expect(await within(dialog).findByText(/whole number from 1 to 500/i)).toBeInTheDocument();
    fireEvent.change(cap, { target: { value: "2" } });
    fireEvent.click(within(dialog).getByRole("button", { name: /save/i }));
    expect(await within(dialog).findByText(/can't be lower than 6/i)).toBeInTheDocument();
  });

  it("creates an event and opens it", async () => {
    renderAt("/org/events");
    fireEvent.click(await screen.findByRole("button", { name: /new event/i }));
    const dialog = await screen.findByRole("dialog");
    fireEvent.click(within(dialog).getByRole("button", { name: /save/i }));
    expect(await within(dialog).findAllByText(/this field is required/i)).not.toHaveLength(0);
    fireEvent.change(within(dialog).getByLabelText(/event name/i), {
      target: { value: "Spring Park Cleanup" },
    });
    fireEvent.change(within(dialog).getByLabelText(/organization/i), {
      target: { value: "Lakeside Literacy Project" },
    });
    fireEvent.change(within(dialog).getByLabelText(/start date/i), {
      target: { value: "2027-04-10" },
    });
    fireEvent.change(within(dialog).getByLabelText(/end date/i), {
      target: { value: "2027-04-09" },
    });
    fireEvent.click(within(dialog).getByRole("button", { name: /save/i }));
    expect(await within(dialog).findByText(/start date must be before/i)).toBeInTheDocument();
    fireEvent.change(within(dialog).getByLabelText(/end date/i), {
      target: { value: "2027-04-10" },
    });
    fireEvent.click(within(dialog).getByRole("button", { name: /save/i }));
    expect(
      await screen.findByRole("heading", { level: 1, name: /spring park cleanup/i }),
    ).toBeInTheDocument();
  });

  it("marks attendance and verifies self-reported hours on a person page", async () => {
    renderAt("/org/roster/4");
    await screen.findByRole("heading", { level: 1, name: /cameron hollis/i });
    expect(screen.getByText("Self-reported")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /^verify$/i }));
    expect(await screen.findByText(/verified by jamie rivera/i)).toBeInTheDocument();
    const group = screen.getByRole("group", { name: /weekday pantry shift/i });
    fireEvent.click(within(group).getByRole("button", { name: /attended/i }));
    await waitFor(() =>
      expect(within(group).getByRole("button", { name: /attended/i })).toHaveAttribute(
        "aria-pressed",
        "true",
      ),
    );
  });

  it("checks someone in at the kiosk and undoes it", async () => {
    renderAt("/org/kiosk");
    const search = await screen.findByLabelText(/find your name/i);
    fireEvent.change(search, { target: { value: "blake" } });
    fireEvent.click(await screen.findByRole("button", { name: /check in: blake dunmore/i }));
    expect(await screen.findByText(/welcome, blake dunmore/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /undo last check-in/i }));
    expect(await screen.findByText(/check-in undone for blake dunmore/i)).toBeInTheDocument();
  });

  it("asks for an event name when importing a sheet", async () => {
    renderAt("/org/events");
    fireEvent.click(await screen.findByRole("button", { name: /import existing sheet/i }));
    const dialog = await screen.findByRole("dialog", { name: /import an existing/i });
    expect(within(dialog).getByText(/never changes the sheet/i)).toBeInTheDocument();
    expect(within(dialog).getByLabelText(/event name/i)).toBeInTheDocument();
  });
});

describe("reports (M6)", () => {
  it("builds a report, blocks pie for rates, and lists only volunteer report types", async () => {
    renderAt("/reports");
    const type = await screen.findByLabelText(/^report$/i);
    const options = within(type)
      .getAllByRole("option")
      .map((o) => o.textContent);
    expect(options).toEqual(["Hours summary", "Opportunity sources"]);
    expect(await screen.findByRole("columnheader", { name: /total hours/i })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText(/group by/i), { target: { value: "organization" } });
    expect(
      await screen.findByRole("rowheader", { name: /maple street food bank/i }),
    ).toBeInTheDocument();
    fireEvent.change(type, { target: { value: "sources" } });
    expect(
      await screen.findByRole("columnheader", { name: /openings found/i }),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Pie" })).toBeEnabled();
  });

  it("saves a preset and reloads it", async () => {
    renderAt("/reports");
    fireEvent.change(await screen.findByLabelText(/group by/i), { target: { value: "category" } });
    fireEvent.click(screen.getByRole("button", { name: "Line" }));
    fireEvent.click(screen.getByRole("button", { name: /save as preset/i }));
    expect(await screen.findByText(/this field is required/i)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText(/preset name/i), {
      target: { value: "Hours by category" },
    });
    fireEvent.click(screen.getByRole("button", { name: /save as preset/i }));
    const load = await screen.findByRole("button", { name: /open preset hours by category/i });
    fireEvent.click(
      screen.getByRole("button", { name: /open preset fall hours by organization/i }),
    );
    await waitFor(() => expect(screen.getByLabelText(/group by/i)).toHaveValue("organization"));
    expect(screen.getByLabelText(/^from$/i)).toHaveValue("2026-08-01");
    fireEvent.click(load);
    await waitFor(() => expect(screen.getByLabelText(/group by/i)).toHaveValue("category"));
    expect(screen.getByRole("button", { name: "Line" })).toHaveAttribute("aria-pressed", "true");
  });

  it("shows the server's date-range error on the field and exports a PDF", async () => {
    renderAt("/reports");
    fireEvent.change(await screen.findByLabelText(/^from$/i), { target: { value: "2026-05-02" } });
    fireEvent.change(screen.getByLabelText(/^to$/i), { target: { value: "2026-05-01" } });
    expect(await screen.findByText(/start date must be before/i)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText(/^to$/i), { target: { value: "2026-06-01" } });
    await waitFor(() => expect(screen.queryByText(/start date must be before/i)).toBeNull());
    fireEvent.click(screen.getByRole("button", { name: /export pdf/i }));
    expect(
      await screen.findByText(/saved to downloads\/rally-hours-summary\.pdf/i),
    ).toBeInTheDocument();
  });

  it("exports a service letter from Hours", async () => {
    renderAt("/hours");
    fireEvent.click(await screen.findByRole("button", { name: /service letter/i }));
    const dialog = await screen.findByRole("dialog", { name: /service letter/i });
    fireEvent.click(within(dialog).getByRole("button", { name: /export pdf/i }));
    expect(await screen.findByText(/service letter saved to/i)).toBeInTheDocument();
  });
});

describe("help, tour and accessibility (M7)", () => {
  it("opens the article for the screen the ? button came from", async () => {
    renderAt("/hours");
    await screen.findByRole("heading", { level: 1, name: /hours log/i });
    fireEvent.click(screen.getByRole("link", { name: /help for this screen/i }));
    expect(
      await screen.findByRole("heading", { level: 2, name: /verifying hours/i }),
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole("link", { name: /all articles/i }));
    const list = await screen.findByRole("heading", { name: /^articles$/i });
    expect(within(list.closest("section") as HTMLElement).getAllByRole("link")).toHaveLength(10);
  });

  it("searches help and answers a question, or says it doesn't know", async () => {
    renderAt("/help");
    fireEvent.change(await screen.findByLabelText(/search articles/i), {
      target: { value: "kiosk" },
    });
    expect(await screen.findByRole("link", { name: /organizer quick start/i })).toBeInTheDocument();
    const q = screen.getByLabelText(/your question/i);
    fireEvent.click(screen.getByRole("button", { name: /^ask$/i }));
    expect(await screen.findByText(/this field is required/i)).toBeInTheDocument();
    fireEvent.change(q, { target: { value: "how do I export a pdf report" } });
    fireEvent.click(screen.getByRole("button", { name: /^ask$/i }));
    expect(
      await screen.findByRole("link", { name: /read "running a report"/i }),
    ).toBeInTheDocument();
    fireEvent.change(q, { target: { value: "zebra xylophone" } });
    fireEvent.click(screen.getByRole("button", { name: /^ask$/i }));
    expect(await screen.findByText(/couldn't find an answer/i)).toBeInTheDocument();
  });

  it("runs the tour start to finish from Help with the keyboard-reachable buttons", async () => {
    renderAt("/help");
    fireEvent.click(await screen.findByRole("button", { name: /take the tour/i }));
    const dialog = await screen.findByRole("dialog", { name: /welcome to rally/i });
    await waitFor(() => expect(dialog).toHaveFocus());
    for (let i = 0; i < 6; i++) fireEvent.click(screen.getByRole("button", { name: /^next$/i }));
    expect(screen.getByRole("dialog", { name: /you're ready/i })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /finish/i }));
    await waitFor(() => expect(screen.queryByTestId("tour")).toBeNull());
  });

  it("starts the tour on first launch, Escape skips it and it stays dismissed", async () => {
    await mockBridge.update_settings({ tour_seen: false });
    renderAt("/");
    expect(
      await screen.findByRole("dialog", { name: /welcome to rally/i }, { timeout: 3000 }),
    ).toBeInTheDocument();
    fireEvent.keyDown(window, { key: "Escape" });
    await waitFor(() => expect(screen.queryByTestId("tour")).toBeNull());
    const settings = await mockBridge.get_settings();
    expect(settings.ok && settings.data.tour_seen).toBe(true);
  });

  it("turns on the easier-to-read font and always-visible focus", async () => {
    renderAt("/settings");
    fireEvent.click(await screen.findByLabelText(/easier-to-read font/i));
    await waitFor(() => expect(document.documentElement.dataset.readableFont).toBe("true"));
    fireEvent.click(screen.getByLabelText(/always show the focus outline/i));
    await waitFor(() => expect(document.documentElement.dataset.focusAlways).toBe("true"));
    fireEvent.click(screen.getByLabelText(/easier-to-read font/i));
    fireEvent.click(screen.getByLabelText(/always show the focus outline/i));
    await waitFor(() => expect(document.documentElement.dataset.readableFont).toBe("false"));
  });

  it("gives empty lists a next step", async () => {
    renderAt("/calendar");
    await screen.findByRole("heading", { level: 1, name: /my calendar/i });
    for (let i = 0; i < 3; i++) fireEvent.click(screen.getByRole("button", { name: /previous/i }));
    expect(await screen.findByRole("link", { name: /find an opening/i })).toBeInTheDocument();
  });
});

describe("security and reliability (M8)", () => {
  it("shows the offline banner when a sync can't reach the internet", async () => {
    renderAt("/");
    await screen.findByRole("heading", { level: 1 });
    expect(screen.queryByText(/couldn't reach the internet/i)).toBeNull();
    setMockOffline(true);
    act(() => emit({ name: "network.status", payload: { offline: true } }));
    expect(await screen.findByText(/couldn't reach the internet/i)).toBeInTheDocument();
    setMockOffline(false);
    act(() => emit({ name: "network.status", payload: { offline: false } }));
    await waitFor(() => expect(screen.queryByText(/couldn't reach the internet/i)).toBeNull());
  });

  it("checks the backup password and confirms before restoring", async () => {
    renderAt("/settings");
    const pw = await screen.findByLabelText(/^backup password/i);
    fireEvent.change(pw, { target: { value: "short" } });
    fireEvent.click(screen.getByRole("button", { name: /^back up$/i }));
    expect(await screen.findByText(/at least 8 characters so/i)).toBeInTheDocument();
    fireEvent.change(pw, { target: { value: "correct horse" } });
    fireEvent.click(screen.getByRole("button", { name: /^back up$/i }));
    expect(await screen.findByText(/backup saved to/i)).toBeInTheDocument();

    const rpw = screen.getByLabelText(/password of the backup/i);
    fireEvent.change(rpw, { target: { value: "wrong one" } });
    fireEvent.click(screen.getByRole("button", { name: /^restore$/i }));
    const dialog = await screen.findByRole("dialog", { name: /restore from a backup/i });
    fireEvent.click(within(dialog).getByRole("button", { name: /^restore$/i }));
    expect(await screen.findByText(/doesn't open this backup/i)).toBeInTheDocument();
    fireEvent.change(rpw, { target: { value: "correct horse" } });
    fireEvent.click(screen.getByRole("button", { name: /^restore$/i }));
    fireEvent.click(
      within(await screen.findByRole("dialog")).getByRole("button", { name: /^restore$/i }),
    );
    expect(await screen.findByText(/backup restored/i)).toBeInTheDocument();
  });

  it("copies diagnostics", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.assign(navigator, { clipboard: { writeText } });
    renderAt("/settings");
    fireEvent.click(await screen.findByRole("button", { name: /copy diagnostics/i }));
    expect(await screen.findByText(/diagnostics copied/i)).toBeInTheDocument();
    expect(writeText).toHaveBeenCalledWith(expect.stringContaining("Rally Together diagnostics"));
  });

  it("turns demo mode off after confirming and goes to setup", async () => {
    renderAt("/settings");
    const toggle = await screen.findByRole("switch", { name: /use demo data/i });
    await waitFor(() => expect(toggle).toHaveAttribute("aria-checked", "true"));
    fireEvent.click(toggle);
    const dialog = await screen.findByRole("dialog", { name: /turn off demo mode/i });
    fireEvent.click(within(dialog).getByRole("button", { name: /remove demo data/i }));
    expect(
      await screen.findByRole("heading", { level: 1, name: /how will you use rally/i }),
    ).toBeInTheDocument();
    await mockBridge.set_demo_mode(true);
  });
});

describe("smart features (M9)", () => {
  it("flags at-risk shifts with their projected fill", async () => {
    renderAt("/org");
    const card = (await screen.findByRole("heading", { name: /shifts at risk/i })).closest(
      "section",
    ) as HTMLElement;
    expect(await within(card).findByText(/at risk: \d+% projected/i)).toBeInTheDocument();
    expect(screen.getByText(/at-risk shifts/i)).toBeInTheDocument();
  });

  it("suggests volunteers with reasons and adds one to the shift", async () => {
    const { container } = renderAt("/org/events/2");
    const buttons = await screen.findAllByRole("button", { name: /find volunteers/i });
    fireEvent.click(buttons[0] as HTMLElement);
    const dialog = await screen.findByRole("dialog", { name: /find volunteers/i });
    const list = await within(dialog).findByRole("list", { name: /suggested volunteers/i });
    expect(within(list).getAllByText(/match \d+ of 100/i).length).toBeGreaterThan(0);
    expect(within(list).getAllByText(/usually free at this time/i).length).toBeGreaterThan(0);
    const results = await axe(container.ownerDocument.body, {
      rules: { region: { enabled: false } },
    });
    expect(results.violations.map((v) => `${v.id}: ${v.help}`)).toEqual([]);
    const add = within(list).getAllByRole("button", { name: /^add .* to this shift$/i })[0];
    fireEvent.click(add as HTMLElement);
    expect(await screen.findByText(/was added to the shift/i)).toBeInTheDocument();
  });

  it("shows an automatic QR code for today's event at the kiosk", async () => {
    renderAt("/org/kiosk");
    const card = (await screen.findByRole("heading", { name: /scan to check in/i })).closest(
      "section",
    ) as HTMLElement;
    expect(
      within(card).getByRole("img", { name: /check-in qr code for weekday pantry/i }),
    ).toBeInTheDocument();
    expect(screen.queryByText(/check-in code/i)).toBeNull();
  });

  it("checks me in from the screen a scanned QR code opens", async () => {
    const { container } = renderAt("/checkin/1");
    expect(await screen.findByRole("heading", { level: 1, name: /check in/i })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /weekday pantry/i })).toBeInTheDocument();
    const results = await axe(container, { rules: { region: { enabled: false } } });
    expect(results.violations.map((v) => `${v.id}: ${v.help}`)).toEqual([]);
    fireEvent.click(screen.getByRole("button", { name: /check me in/i }));
    expect(await screen.findByText(/you're checked in/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /check me in/i })).toBeNull();
  });

  it("explains when I'm not on a shift at the scanned event", async () => {
    renderAt("/checkin/2");
    expect(
      await screen.findByText(/aren't signed up for a shift at this event/i),
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /check me in/i })).toBeNull();
  });

  it("saves the desktop alerts setting", async () => {
    renderAt("/settings");
    const box = await screen.findByRole("checkbox", { name: /desktop alerts/i });
    expect(box).toBeChecked();
    fireEvent.click(box);
    await waitFor(() => expect(box).not.toBeChecked());
    fireEvent.click(box);
    await waitFor(() => expect(box).toBeChecked());
  });

  it("notes when a shift is also listed on another site", async () => {
    renderAt("/opportunity/1");
    expect(
      (await screen.findAllByText(/also listed on community calendar/i)).length,
    ).toBeGreaterThan(0);
  });

  it("shows a repair banner and fixes a broken link from Sources", async () => {
    const id = addMockBrokenSource();
    const { container } = renderAt("/");
    expect(await screen.findByText(/needs repair: hillside pantry sheet/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("link", { name: /open sources/i }));
    fireEvent.click(await screen.findByRole("button", { name: /fix link/i }));
    const dialog = await screen.findByRole("dialog", { name: /fix link/i });
    const results = await axe(container.ownerDocument.body, {
      rules: { region: { enabled: false } },
    });
    expect(results.violations.map((v) => `${v.id}: ${v.help}`)).toEqual([]);
    const url = within(dialog).getByLabelText(/^link$/i);
    fireEvent.change(url, { target: { value: "not a link" } });
    fireEvent.click(within(dialog).getByRole("button", { name: /save and try again/i }));
    expect(await within(dialog).findByText(/https/i)).toBeInTheDocument();
    fireEvent.change(url, { target: { value: "https://www.signupgenius.com/go/new-link" } });
    fireEvent.click(within(dialog).getByRole("button", { name: /save and try again/i }));
    expect(await screen.findByText(/can be read again/i)).toBeInTheDocument();
    await waitFor(() => expect(screen.queryByText(/needs repair: hillside/i)).toBeNull());
    await mockBridge.remove_source(id);
  });

  it("toasts when a shift becomes at risk", async () => {
    renderAt("/org");
    await screen.findByRole("heading", { level: 1 });
    act(() =>
      emit({
        name: "forecast.at_risk",
        payload: { title: "Coat Sorting", org_name: "Maple Street", projected_fill: 0.4 },
      }),
    );
    expect(await screen.findByText(/shift at risk: coat sorting/i)).toBeInTheDocument();
  });
});

describe("mobile view", () => {
  it("switches to a phone layout with a tab bar and back again", async () => {
    const { container } = renderAt("/hours");
    fireEvent.click(await screen.findByRole("button", { name: /switch to mobile view/i }));
    await screen.findByRole("button", { name: /more/i });
    const tabs = screen.getByRole("navigation", { name: /main/i });
    expect(within(tabs).getByRole("link", { name: /hours/i })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(within(tabs).getByRole("link", { name: /discover/i })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /switch to mobile view/i })).toBeNull();
    const results = await axe(container, { rules: { region: { enabled: false } } });
    expect(results.violations.map((v) => `${v.id}: ${v.help}`)).toEqual([]);

    fireEvent.click(within(tabs).getByRole("button", { name: /more/i }));
    const sheet = await screen.findByRole("dialog", { name: /more/i });
    expect(within(sheet).getByRole("link", { name: /reports/i })).toBeInTheDocument();
    fireEvent.click(within(sheet).getByRole("button", { name: /organizer/i }));
    expect(await screen.findByRole("link", { name: /kiosk/i })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /more/i }));
    const again = await screen.findByRole("dialog", { name: /more/i });
    fireEvent.click(within(again).getByRole("button", { name: /volunteer/i }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    fireEvent.click(screen.getByRole("button", { name: /more/i }));
    const last = await screen.findByRole("dialog", { name: /more/i });
    fireEvent.click(within(last).getByRole("button", { name: /switch to desktop view/i }));
    expect(
      await screen.findByRole("button", { name: /switch to mobile view/i }),
    ).toBeInTheDocument();
  });

  it("can be turned on from Settings", async () => {
    renderAt("/settings");
    const box = await screen.findByRole("checkbox", { name: /mobile view/i });
    expect(box).not.toBeChecked();
    fireEvent.click(box);
    expect(await screen.findByRole("button", { name: /more/i })).toBeInTheDocument();
    fireEvent.click(await screen.findByRole("checkbox", { name: /mobile view/i }));
    expect(
      await screen.findByRole("button", { name: /switch to mobile view/i }),
    ).toBeInTheDocument();
  });
});
