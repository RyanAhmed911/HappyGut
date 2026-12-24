import { describe, expect, it } from "vitest";
import { addable, alreadyListed, suggest } from "@/lib/ingredients";
import { DishVerdict, Estimate } from "@/lib/schemas";

const item = (id: string, name_en: string, name_bn: string, aliases: string[] = []) => ({ id, name_en, name_bn, aliases, main: true });
const all = [item("coconut_milk", "Coconut milk", "নারকেল দুধ"), item("milk", "Milk", "দুধ"), item("beef", "Beef", "গরুর মাংস", ["steak"])];

describe("ingredient search", () => {
  it("puts the exact name first and finds words inside a name", () => {
    expect(suggest(all, "milk", []).map((i) => i.id)).toEqual(["milk", "coconut_milk"]);
  });
  it("works in Bangla and with other names", () => {
    expect(suggest(all, "গরু", [])[0]?.id).toBe("beef");
    expect(suggest(all, " Steak ", [])[0]?.id).toBe("beef");
  });
  it("leaves out what is already listed, and shows nothing for an empty search", () => {
    expect(suggest(all, "beef", [{ id: "beef", name: "Beef", main: true }])).toEqual([]);
    expect(suggest(all, "  ", [])).toEqual([]);
  });
  it("recognises what is already on the list, in either language", () => {
    const butter = item("butter", "Butter or margarine", "মাখন বা মার্জারিন");
    const rows = [{ id: "butter", name: "Butter or margarine", main: false }];
    expect(alreadyListed([...all, butter], "মাখন", rows)?.id).toBe("butter");
    expect(alreadyListed([...all, butter], "Butter", rows)?.id).toBe("butter");
    expect(alreadyListed([...all, butter], "milk", rows)).toBeUndefined();
  });
  it("adds an unknown ingredient once", () => {
    expect(addable("dragon fruit", [])).toBe(true);
    expect(addable("Dragon Fruit", [{ id: null, name: "dragon fruit", main: true }])).toBe(false);
    expect(addable("d", [])).toBe(false);
  });
});

describe("estimate schema", () => {
  it("keeps an ingredient we don't know", () => {
    expect(Estimate.parse({ confirmed: false, preparation: "other", ingredients: [{ id: null, name: "x", main: false }] }).ingredients[0]?.id).toBeNull();
  });
  it("is optional on a dish, so saved checks from before still load", () => {
    expect(DishVerdict.shape.estimate.safeParse(undefined).success).toBe(true);
  });
});
