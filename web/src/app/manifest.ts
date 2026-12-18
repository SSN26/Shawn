import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "$hawn Smart Payments",
    short_name: "$hawn",
    description: "Voice-first smart payments assistant for schools, councils, utilities, and businesses.",
    start_url: "/",
    display: "standalone",
    background_color: "#061311",
    theme_color: "#10b981",
  };
}
