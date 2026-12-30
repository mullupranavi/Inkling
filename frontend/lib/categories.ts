import type { Category } from "./api";

/** Each category gets its own highlighter colour, used everywhere that category appears. */
export const CATEGORY_STYLE: Record<Category, { hl: string; short: string; hex: string }> = {
  "AI/ML": { hl: "bg-hl-ai", short: "AI/ML", hex: "#C3B3FF" },
  "Web Dev": { hl: "bg-hl-web", short: "Web", hex: "#8FD8FF" },
  "DSA & Interviews": { hl: "bg-hl-dsa", short: "DSA", hex: "#FFE066" },
  "Careers & Hiring": { hl: "bg-hl-career", short: "Careers", hex: "#94E6B8" },
  "Open Source": { hl: "bg-hl-oss", short: "Open source", hex: "#FFBE80" },
  "Cloud/DevOps": { hl: "bg-hl-cloud", short: "Cloud", hex: "#A9C1FF" },
  Security: { hl: "bg-hl-security", short: "Security", hex: "#FFA8BF" },
  Startups: { hl: "bg-hl-startup", short: "Startups", hex: "#DDF27A" },
};

export const CATEGORIES = Object.keys(CATEGORY_STYLE) as Category[];

export function styleFor(cat: Category | null) {
  return cat ? CATEGORY_STYLE[cat] : { hl: "bg-grid", short: "Tech", hex: "#D6DFEB" };
}
