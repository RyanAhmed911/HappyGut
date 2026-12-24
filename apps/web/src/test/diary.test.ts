import { describe, expect, it } from "vitest";
import bn from "../locales/bn.json";
import en from "../locales/en.json";
import { initialForm, takeWaiting, waitingIds } from "../lib/diary";
import type { DiaryDay, DiaryFood } from "../lib/schemas";
import { pageTitle, titleKey } from "../lib/title";

const food = (id: string, name = id): DiaryFood => ({ id, name, time_of_day: "noon", source: "meal_check", reactions: [] });
const day = (over: Partial<DiaryDay> = {}): DiaryDay => ({
  date: "2026-12-23", today: "2026-12-23", editable: true, entry: null, prefill: [],
  usual: { index: 1, bedtime: "23:30", medication: "taken", foods: [] }, tags: [], doses: null, ...over,
});

describe("diary form", () => {
  it("takes a meal added while it was open, once, and not one the person removed", () => {
    const start = initialForm(day({ prefill: [food("a")] }));
    let shown = waitingIds([food("a")]);
    const next = takeWaiting(start, shown, [food("a"), food("b")]);
    expect(next.form.foods.map((f) => f.id)).toEqual(["a", "b"]);
    shown = next.shown;
    const removed = { ...next.form, foods: [] };
    expect(takeWaiting(removed, shown, [food("a"), food("b")]).form).toBe(removed);
  });

  it("never says doses were taken when they weren't ticked", () => {
    expect(initialForm(day({ doses: { due: 2, taken: 0 } })).medication).toBeNull();
    expect(initialForm(day({ doses: { due: 2, taken: 2 } })).medication).toBe("taken");
    expect(initialForm(day({ usual: { index: null, bedtime: null, medication: "na", foods: [] } })).medication).toBe("na");
  });
});

describe("page titles", () => {
  it("exist in both languages for every page", () => {
    const look = (table: object, key: string): unknown => key.split(".").reduce<unknown>((o, k) => (o as Record<string, unknown>)?.[k], table);
    for (const path of ["/", "/check", "/diary/2026-12-20", "/care", "/patterns", "/patterns/story", "/patterns/test", "/ask", "/gut", "/foods", "/history/x", "/report", "/settings", "/about", "/about/ai", "/docs", "/docs/admin"]) {
      const key = titleKey(path);
      expect(key, path).not.toBeNull();
      for (const table of [en, bn]) expect(look(table, key!), `${path} ${key}`).toEqual(expect.any(String));
    }
    expect(pageTitle("Diary")).toBe("Diary · HappyGut");
    expect(pageTitle(null)).toBe("HappyGut");
  });
});
