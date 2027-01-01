"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  Captions,
  Maximize2,
  Minimize2,
  Pause,
  Play,
  RotateCcw,
  Volume2,
  VolumeX,
  X,
  FileText,
} from "lucide-react";
import { Hero3DCanvas } from "./Hero3DCanvas";
import { EXPLAINER_DURATION_SEC, EXPLAINER_SCENES, getSceneAtTime } from "./explainer-scenes";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";

interface ExplainerPlayerProps {
  open: boolean;
  onClose: () => void;
}

export function ExplainerPlayerModal({ open, onClose }: ExplainerPlayerProps) {
  const [playing, setPlaying] = useState(true);
  const [currentSec, setCurrentSec] = useState(0);
  const [muted, setMuted] = useState(false);
  const [showCaptions, setShowCaptions] = useState(true);
  const [showTranscript, setShowTranscript] = useState(false);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const wrapperRef = useRef<HTMLDivElement | null>(null);
  const lastSpokenSceneRef = useRef<number>(-1);

  const scene = getSceneAtTime(currentSec);

  const stopSpeech = useCallback(() => {
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
  }, []);

  const speakScene = useCallback(
    (text: string, sceneId: number) => {
      if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
      if (muted || !playing || lastSpokenSceneRef.current === sceneId) return;
      stopSpeech();
      lastSpokenSceneRef.current = sceneId;
      const utter = new SpeechSynthesisUtterance(text);
      utter.rate = 0.98;
      utter.pitch = 1.0;
      utter.lang = "en-US";
      window.speechSynthesis.speak(utter);
    },
    [muted, playing, stopSpeech]
  );

  // Reset on open
  useEffect(() => {
    if (open) {
      setCurrentSec(0);
      setPlaying(true);
      lastSpokenSceneRef.current = -1;
    } else {
      stopSpeech();
    }
    return () => stopSpeech();
  }, [open, stopSpeech]);

  // Playback timer
  useEffect(() => {
    if (!open || !playing) return;
    const id = window.setInterval(() => {
      setCurrentSec((prev) => {
        if (prev >= EXPLAINER_DURATION_SEC) {
          setPlaying(false);
          return EXPLAINER_DURATION_SEC;
        }
        return +(prev + 0.25).toFixed(2);
      });
    }, 250);
    return () => window.clearInterval(id);
  }, [open, playing]);

  // Trigger voiceover when scene changes
  useEffect(() => {
    if (!open || !playing || muted) {
      if (muted || !playing) stopSpeech();
      return;
    }
    speakScene(scene.voiceover, scene.id);
  }, [open, playing, muted, scene, speakScene, stopSpeech]);

  // Keyboard accessibility
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (e.key === " ") {
        e.preventDefault();
        setPlaying((p) => !p);
      }
      if (e.key === "ArrowRight") {
        lastSpokenSceneRef.current = -1;
        setCurrentSec((s) => Math.min(EXPLAINER_DURATION_SEC, s + 5));
      }
      if (e.key === "ArrowLeft") {
        lastSpokenSceneRef.current = -1;
        setCurrentSec((s) => Math.max(0, s - 5));
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  const toggleFullscreen = async () => {
    if (!wrapperRef.current) return;
    if (!document.fullscreenElement) {
      await wrapperRef.current.requestFullscreen?.();
      setIsFullscreen(true);
    } else {
      await document.exitFullscreen?.();
      setIsFullscreen(false);
    }
  };

  if (!open) return null;

  const progressPct = Math.min(100, (currentSec / EXPLAINER_DURATION_SEC) * 100);
  const formatTime = (s: number) => {
    const mins = Math.floor(s / 60);
    const secs = Math.floor(s % 60);
    return `${mins}:${secs.toString().padStart(2, "0")}`;
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/75 backdrop-blur-sm p-3 sm:p-6"
      role="dialog"
      aria-modal="true"
      aria-label="PropertyOps AI 90-Second 3D Product Explainer"
    >
      <div
        ref={wrapperRef}
        className="relative flex w-full max-w-6xl flex-col overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-2xl"
      >
        {/* Top Bar */}
        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3.5 bg-white">
          <div className="flex items-center gap-3">
            <Badge variant="indigo">90-Second 3D Product Tour</Badge>
            <span className="text-sm font-bold text-slate-900 hidden sm:inline">
              {scene.label}
            </span>
          </div>
          <div className="flex items-center gap-2">
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setShowTranscript((v) => !v)}
              aria-label="Toggle transcript"
            >
              <FileText className="h-4 w-4 mr-1" />
              Transcript
            </Button>
            <Button variant="ghost" size="sm" onClick={onClose} aria-label="Close product tour">
              <X className="h-5 w-5" />
            </Button>
          </div>
        </div>

        {/* Main 16:9 Live 3D Stage */}
        <div className="relative aspect-video w-full bg-gradient-to-br from-slate-50 via-white to-blue-50/80 overflow-hidden">
          <Hero3DCanvas mode={scene.mode} className="h-full w-full" />

          {/* Floating Enterprise Headline Overlay */}
          <div className="pointer-events-none absolute top-5 left-5 right-5 flex flex-col sm:flex-row sm:items-start justify-between gap-3">
            <div className="max-w-xl rounded-2xl border border-white/80 bg-white/85 backdrop-blur-md px-5 py-3.5 shadow-lg shadow-blue-900/5">
              <p className="text-[11px] font-bold uppercase tracking-widest" style={{ color: scene.accentColor }}>
                {scene.label}
              </p>
              <h3 className="mt-0.5 text-lg sm:text-2xl font-extrabold tracking-tight text-slate-900">
                {scene.headline}
              </h3>
              <p className="mt-1 text-xs sm:text-sm text-slate-600">{scene.subline}</p>
            </div>

            <div className="flex flex-wrap gap-1.5 justify-start sm:justify-end max-w-xs">
              {scene.calloutTags.map((tag) => (
                <span
                  key={tag}
                  className="rounded-full border border-blue-200/80 bg-white/90 px-3 py-1 text-[11px] font-bold text-slate-700 shadow-xs backdrop-blur-sm"
                >
                  {tag}
                </span>
              ))}
            </div>
          </div>

          {/* Synced Animated Captions */}
          {showCaptions && (
            <div className="pointer-events-none absolute bottom-4 left-4 right-4 flex justify-center">
              <p className="max-w-3xl rounded-xl bg-slate-900/80 px-4 py-2 text-center text-xs sm:text-sm font-medium text-white shadow-lg backdrop-blur-sm">
                {scene.voiceover}
              </p>
            </div>
          )}
        </div>

        {/* Timeline & Controls */}
        <div className="border-t border-slate-100 bg-white px-5 py-3.5 space-y-3">
          {/* Interactive Scene Scrubber */}
          <div className="flex flex-wrap items-center gap-1.5">
            {EXPLAINER_SCENES.map((s) => (
              <button
                key={s.id}
                onClick={() => {
                  lastSpokenSceneRef.current = -1;
                  setCurrentSec(s.startSec);
                  setPlaying(true);
                }}
                className={`rounded-lg px-2 py-1 text-[10px] font-bold transition-colors ${
                  s.id === scene.id
                    ? "bg-blue-600 text-white"
                    : "bg-slate-100 text-slate-600 hover:bg-blue-50 hover:text-blue-700"
                }`}
              >
                {s.id}. {s.label.split("·")[1]?.trim()}
              </button>
            ))}
          </div>

          {/* Progress Bar */}
          <div
            className="relative h-2 w-full cursor-pointer overflow-hidden rounded-full bg-slate-100"
            onClick={(e) => {
              const rect = e.currentTarget.getBoundingClientRect();
              const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
              lastSpokenSceneRef.current = -1;
              setCurrentSec(ratio * EXPLAINER_DURATION_SEC);
            }}
          >
            <div
              className="h-full rounded-full bg-gradient-to-r from-blue-600 via-indigo-600 to-cyan-500 transition-all duration-200"
              style={{ width: `${progressPct}%` }}
            />
          </div>

          {/* Control Buttons */}
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Button size="sm" onClick={() => setPlaying((p) => !p)} aria-label={playing ? "Pause" : "Play"}>
                {playing ? <Pause className="h-4 w-4 mr-1" /> : <Play className="h-4 w-4 mr-1" />}
                {playing ? "Pause" : "Play"}
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  lastSpokenSceneRef.current = -1;
                  setCurrentSec(0);
                  setPlaying(true);
                }}
                aria-label="Replay"
              >
                <RotateCcw className="h-4 w-4" />
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={() => setMuted((m) => !m)}
                aria-label={muted ? "Unmute narration" : "Mute narration"}
              >
                {muted ? <VolumeX className="h-4 w-4" /> : <Volume2 className="h-4 w-4" />}
              </Button>
              <span className="ml-2 font-mono text-xs font-semibold text-slate-500">
                {formatTime(currentSec)} / {formatTime(EXPLAINER_DURATION_SEC)}
              </span>
            </div>

            <div className="flex items-center gap-2">
              <Button
                variant={showCaptions ? "default" : "outline"}
                size="sm"
                onClick={() => setShowCaptions((c) => !c)}
                aria-label="Toggle captions"
              >
                <Captions className="h-4 w-4 mr-1" />
                CC
              </Button>
              <Button variant="outline" size="sm" onClick={toggleFullscreen} aria-label="Toggle fullscreen">
                {isFullscreen ? <Minimize2 className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}
              </Button>
            </div>
          </div>

          {showTranscript && (
            <div className="max-h-44 overflow-y-auto rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-2 text-xs">
              <div className="flex items-center justify-between font-bold text-slate-900">
                <span>Full Narrated Transcript (90 Seconds)</span>
                <a
                  href="/media/explainer-captions.vtt"
                  download
                  className="text-blue-600 hover:underline font-semibold"
                >
                  Download .VTT Captions
                </a>
              </div>
              {EXPLAINER_SCENES.map((s) => (
                <p key={s.id} className="text-slate-700 leading-relaxed">
                  <span className="font-mono font-bold text-blue-700">
                    [{formatTime(s.startSec)}–{formatTime(s.endSec)}]
                  </span>{" "}
                  <strong>{s.label}:</strong> {s.voiceover}
                </p>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
