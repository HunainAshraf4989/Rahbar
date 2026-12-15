import { useEffect, useRef, useState } from "react";
import { Mic, Square } from "lucide-react";
import { pcmWave } from "./audio";

async function asWave(blob: Blob) {
  const context = new OfflineAudioContext(1, 480000, 16000);
  const decoded = await context.decodeAudioData(await blob.arrayBuffer());
  const samples = decoded.getChannelData(0).subarray(0, 480000);
  const bytes = new Uint8Array(samples.length * 2);
  const view = new DataView(bytes.buffer);
  let peak = 0;
  samples.forEach((value, index) => {
    peak = Math.max(peak, Math.abs(value));
    view.setInt16(index * 2, Math.max(-32768, Math.min(32767, value * 32767)), true);
  });
  if (peak < 0.005 || samples.length < 4800) throw new Error("silent");
  const wav = pcmWave([bytes], bytes.length, 16000);
  return new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",")[1]);
    reader.onerror = reject;
    reader.readAsDataURL(wav);
  });
}

type Props = { ur: boolean; value?: string; onChange: (audio: string) => void; busy: (b: boolean) => void };

export function VivaRecorder({ ur, value, onChange, busy }: Props) {
  const t = (en: string, u: string) => ur ? u : en;
  const [phase, setPhase] = useState<"ready" | "starting" | "recording" | "encoding">("ready");
  const [seconds, setSeconds] = useState(0);
  const [error, setError] = useState("");
  const active = useRef(true);
  const recorder = useRef<MediaRecorder | null>(null);
  const timer = useRef<number | undefined>(undefined);
  const player = useRef<HTMLAudioElement>(null);

  useEffect(() => {
    active.current = true;
    return () => {
      active.current = false;
      clearInterval(timer.current);
      const r = recorder.current;
      if (r) {
        r.onstop = null;
        r.stream.getTracks().forEach(track => track.stop());
      }
    };
  }, []);

  function finish() {
    clearInterval(timer.current);
    recorder.current?.stream.getTracks().forEach(track => track.stop());
    if (active.current) { busy(false); setPhase("ready"); }
  }

  async function start() {
    player.current?.pause();
    setError(""); setPhase("starting"); busy(true);
    let stream: MediaStream | undefined;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true } });
      if (!active.current) { stream.getTracks().forEach(track => track.stop()); return; }
      const r = new MediaRecorder(stream);
      recorder.current = r;
      const parts: Blob[] = [];
      r.ondataavailable = event => parts.push(event.data);
      r.onstop = async () => {
        clearInterval(timer.current);
        r.stream.getTracks().forEach(track => track.stop());
        setPhase("encoding");
        try {
          const data = await asWave(new Blob(parts, { type: r.mimeType }));
          if (active.current) onChange(data);
        } catch {
          if (active.current) setError(t("No clear audio. Record again.", "آواز واضح نہیں۔ دوبارہ ریکارڈ کریں۔"));
        } finally { finish(); }
      };
      r.start(); setSeconds(0); setPhase("recording");
      const began = Date.now();
      timer.current = window.setInterval(() => {
        const elapsed = Math.floor((Date.now() - began) / 1000);
        setSeconds(elapsed);
        if (elapsed >= 30 && r.state === "recording") r.stop();
      }, 200);
    } catch {
      stream?.getTracks().forEach(track => track.stop());
      setError(t("Allow microphone access and try again.", "مائیکروفون کی اجازت دیں اور دوبارہ کوشش کریں۔"));
      finish();
    }
  }

  return <div className="viva-record">
    {value && phase === "ready" && <audio ref={player} controls src={"data:audio/wav;base64," + value} />}
    {phase === "recording" ? <>
      <span role="status"><i />{t("Listening", "سن رہا ہوں")} <bdi>{seconds} / 30s</bdi></span>
      <button type="button" className="button secondary" onClick={() => recorder.current?.stop()}>
        <Square size={15} />{t("Stop", "روکیں")}
      </button></> :
      <button type="button" className="button secondary" disabled={phase !== "ready"} onClick={start}>
        <Mic size={18} />{phase === "starting" ? t("Connecting…", "رابطہ ہو رہا ہے…") :
        phase === "encoding" ? t("Preparing…", "تیاری…") : value ? t("Record again", "دوبارہ ریکارڈ کریں") : t("Record answer", "جواب ریکارڈ کریں")}
      </button>}
    {error && <p role="alert">{error}</p>}
  </div>;
}
