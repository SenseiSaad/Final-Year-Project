import { ImageResponse } from "next/og";

export const alt = "DocuTrust AI — Every answer has a source";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function OpenGraphImage() {
  return new ImageResponse(
    (
      <div
        style={{
          height: "100%",
          width: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          background: "#0a0a0b",
          color: "#f3f3f1",
          padding: "72px",
          fontFamily: "sans-serif",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "18px", fontSize: "30px" }}>
          <div
            style={{
              display: "flex",
              width: "56px",
              height: "56px",
              borderRadius: "14px",
              background: "#f3f3f1",
              color: "#0a0a0b",
              alignItems: "center",
              justifyContent: "center",
              fontSize: "24px",
              fontWeight: 600,
            }}
          >
            {"{ }"}
          </div>
          <span>DocuTrust AI</span>
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
          <div style={{ fontSize: "78px", lineHeight: 1.05, letterSpacing: "-0.03em", fontFamily: "Georgia, serif" }}>
            Every answer has a source.
          </div>
          <div style={{ fontSize: "30px", color: "#a8a8ad", lineHeight: 1.35, maxWidth: "900px" }}>
            Private document answers with the passage attached.
          </div>
        </div>
        <div style={{ display: "flex", justifyContent: "space-between", fontSize: "24px", color: "#808087" }}>
          <span>Local · Gemini · Hosted</span>
          <span>docutrust</span>
        </div>
      </div>
    ),
    { ...size },
  );
}
