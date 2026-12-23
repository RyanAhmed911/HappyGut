import type { DiaryBody, DiaryDay, DiaryFood } from "./schemas";

/** The diary while it is being filled in. ``medication: null``: not answered yet (it must be before saving). */
export type DiaryForm = Omit<DiaryBody, "medication"> & { medication: DiaryBody["medication"] | null };

const idsOf = (foods: DiaryFood[]): string[] => foods.flatMap((f) => (f.id ? [f.id] : []));

/** What the dose question starts on: what was ticked, when the day has scheduled doses. Never "Taken" for doses
 * that weren't ticked: the person answers instead. */
function startingMedication(day: DiaryDay): DiaryForm["medication"] {
  if (day.doses) return day.doses.taken >= day.doses.due ? "taken" : null;
  return day.usual.medication === "na" ? "na" : "taken";
}

export function initialForm(day: DiaryDay): DiaryForm {
  if (day.entry) {
    const { foods, stool, pain, wellbeing, medication, notes, sleep, stress, signs } = day.entry;
    return { foods: [...foods, ...day.prefill], stool, pain, wellbeing, medication, notes, sleep, stress, signs };
  }
  return {
    foods: day.prefill,
    stool: { count: 1, night_count: 0, bristol: null, blood: "none", mucus: false, urgency: "none" },
    pain: 0,
    wellbeing: 0,
    medication: startingMedication(day),
    notes: "",
    sleep: { bedtime: day.usual.bedtime, wake_time: null, quality: null },
    stress: null,
    signs: { fever: false, vomiting: false, no_stool_or_gas: false, dizzy_or_little_urine: false },
  };
}

/** Put meals added from a check into an open form, once each. ``shown`` are the ids of the waiting meals it has already
 * had, so one the person removed doesn't come back. Returns the same objects when nothing is new. */
export function takeWaiting(form: DiaryForm, shown: string[], waiting: DiaryFood[]): { form: DiaryForm; shown: string[] } {
  const fresh = waiting.filter((f) => f.id && !shown.includes(f.id));
  if (!fresh.length) return { form, shown };
  const have = new Set(idsOf(form.foods));
  return { form: { ...form, foods: [...form.foods, ...fresh.filter((f) => !have.has(f.id!))] }, shown: [...shown, ...idsOf(fresh)] };
}

export const waitingIds = idsOf;
