import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "$hawn Intelligent AI Payments",
    short_name: "$hawn",
    description: "Voice-first AI financial assistant for schools, councils, utilities, and businesses.",
    start_url: "/",
    display: "standalone",
    background_color: "#061311",
    theme_color: "#10b981",
  };
}
