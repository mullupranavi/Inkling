import type { Topic, Who, YearFilter } from "./types";

export const TOPICS: Record<Topic, string> = {
  courses: "Courses & electives",
  clubs: "Clubs & events",
  hackathons: "Hackathons",
  projects: "Projects",
  internships: "Internships",
  placements: "Placements",
  higher_studies: "Higher studies",
  gate: "GATE",
  other: "Other",
};

export const WHO: Record<Who, string> = { anyone: "Anyone", peers: "Same-year peers", seniors: "Seniors", alumni: "Alumni" };
export const YEARS: Record<YearFilter, string> = { "1": "1st year", "2": "2nd year", "3": "3rd year", "4": "4th year", graduated: "Graduated" };
