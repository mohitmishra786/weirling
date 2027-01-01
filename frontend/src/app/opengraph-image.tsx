import { ImageResponse } from "next/og";

// The picture shown when a Weirling link is shared. Drawn once at build time.
export const alt = "Weirling: your feeds, in ten minutes";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

const PICKS = [
  ["4 min", "The fastest query was the one we stopped running"],
  ["3 min", "What a quiet feed can tell you"],
  ["3 min", "Make the next step easy to find"],
];

export default function OpenGraphImage() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          padding: 72,
          color: "#fff",
          background: "linear-gradient(115deg, #050505 45%, #3a1c08)",
        }}
      >
        <div style={{ display: "flex", fontSize: 34, color: "#f08a24" }}>Weirling</div>
        <div style={{ display: "flex", flexDirection: "column" }}>
          <div style={{ display: "flex", fontSize: 76, letterSpacing: -2 }}>Your feeds, in ten minutes.</div>
          <div style={{ display: "flex", marginTop: 16, fontSize: 32, color: "#d6d3d1" }}>
            One short daily digest, ranked by how you read.
          </div>
        </div>
        <div style={{ display: "flex", flexDirection: "column", borderTop: "2px solid #57534e", paddingTop: 20 }}>
          {PICKS.map(([minutes, title]) => (
            <div key={title} style={{ display: "flex", marginTop: 8, fontSize: 28 }}>
              <div style={{ display: "flex", width: 120, color: "#f08a24" }}>{minutes}</div>
              <div style={{ display: "flex", color: "#e7e5e4" }}>{title}</div>
            </div>
          ))}
        </div>
      </div>
    ),
    size,
  );
}
