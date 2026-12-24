/** The translation key of each page's name, for the browser tab. Longest path first where one starts with another. */
const TITLES: [prefix: string, key: string][] = [
  ["/patterns/story", "story.title"],
  ["/patterns/test", "foodtest.title"],
  ["/patterns", "nav.patterns"],
  ["/about/ai", "aipage.title"],
  ["/about", "about.title"],
  ["/docs/admin", "docs_admin.title"],
  ["/docs", "docs.title"],
  ["/check", "nav.check"],
  ["/diary", "diary.title"],
  ["/care", "nav.care"],
  ["/ask", "nav.ask"],
  ["/gut", "nav.gut"],
  ["/foods", "nav.foods"],
  ["/history", "nav.history"],
  ["/report", "nav.report"],
  ["/settings", "nav.settings"],
];

export function titleKey(pathname: string): string | null {
  if (pathname === "/") return "nav.today";
  return TITLES.find(([prefix]) => pathname === prefix || pathname.startsWith(`${prefix}/`))?.[1] ?? null;
}

export function pageTitle(name: string | null): string {
  if (!name) return "HappyGut";
  return name.includes("HappyGut") ? name : `${name} · HappyGut`;
}
