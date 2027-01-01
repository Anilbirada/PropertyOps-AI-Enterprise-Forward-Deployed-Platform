# PropertyOps AI — 3D Product Explainer Storyboard & Script

## Implementation Approach (Honest Capability Note)
`blender` and `ffmpeg` are not installed in this Windows workspace, so offline MP4/WebM export cannot be executed directly here. Instead, the homepage integrates:
1. **Live Real-Time Three.js WebGL 3D Hero Loop (`Hero3DCanvas.tsx`):** Seamless translucent glass property towers, central crystalline AI hub, 5 orbiting LangGraph specialist agent satellites, optical cyan/indigo connectors, warm amber approval ring, `prefers-reduced-motion` support, and studio poster fallback (`/media/propertyops-3d-poster.jpg`).
2. **Interactive 90-Second (9-Scene) 3D Product Explainer Player (`ExplainerPlayer.tsx`):** Dynamically transforms the live 3D scene across all 9 storyboard chapters with Play/Pause, Replay, scene scrubber, optional English Web Speech API voiceover, synced animated captions, downloadable WebVTT subtitle track (`/media/explainer-captions.vtt`), full transcript, keyboard navigation (`Space` / `ArrowLeft` / `ArrowRight` / `Esc`), and fullscreen mode.
3. **Studio-Rendered 16:9 Launch Poster (`/media/propertyops-3d-poster.jpg`):** 561 KB high-resolution white/blue/indigo/amber 3D isometric enterprise key visual.

## 9-Scene Storyboard (0:00 – 1:30)
| Scene | Time | Headline | Focus |
|---|---|---|---|
| 1 | 0:00–0:10 | Business Operations Are More Complex Than Ever. | Disconnected systems & manual triage |
| 2 | 0:10–0:19 | Meet PropertyOps AI. | Unified multi-tenant platform |
| 3 | 0:19–0:34 | Specialized AI Agents. One Intelligent Platform. | All 5 LangGraph agents orbiting supervisor |
| 4 | 0:34–0:44 | Your Business Knowledge. Instantly Searchable. | Upload → Chunk → Embed → Cited RAG |
| 5 | 0:44–0:55 | From Manual Tasks to Intelligent Automation. | Visual React Flow DAG workflows |
| 6 | 0:55–1:04 | Human Control. AI-Powered Execution. | Warm amber approval ring & HITL review |
| 7 | 1:04–1:13 | Connect Your Existing Business Systems. | 7 connectors (Sandbox-ready for live OAuth) |
| 8 | 1:13–1:22 | Complete Visibility. Better Business Decisions. | Observability, Prometheus, Evals & Alerts |
| 9 | 1:22–1:30 | PropertyOps AI | Final reveal & CTA |

## Optional Offline MP4/WebM Master Drop-In
When rendered offline in Blender / After Effects / Cinema 4D, upload `hero-loop.mp4` / `explainer-90s.mp4` (and `.webm`) to your CDN or `frontend/public/media/` using the synced caption track `frontend/public/media/explainer-captions.vtt`.
