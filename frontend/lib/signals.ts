import type { Signal } from "./api";

/** Each kind of company update has one colour and one plain-English label, used everywhere. */
export const SIGNAL: Record<Exclude<Signal, "news">, { label: string; plural: string; hex: string }> = {
  hiring: { label: "Hiring", plural: "Hiring updates", hex: "#94E6B8" },
  internship: { label: "Internships", plural: "Internship updates", hex: "#FFE066" },
  layoff: { label: "Layoffs", plural: "Layoff reports", hex: "#FFA8BF" },
};
