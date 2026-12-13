import { useEffect, useState } from "react";
import { copy, type Language } from "./copy";

export type Entry = {
  id: string;
  course_id: string;
  lesson_id: string;
  version: string;
  count: number;
  course?: string;
  title?: string;
  description?: string;
  course_ur?: string;
  title_ur?: string;
  description_ur?: string;
};

export function labels(item: Entry, language: Language) {
  const t = copy[language];
  const ur = language === "ur";
  return {
    course: (ur && item.course_ur) || item.course || t.course,
    title: (ur && item.title_ur) || item.title || t.title,
    description: (ur && item.description_ur) || item.description || (item.id === "local" ? t.lessonDescription : ""),
  };
}

export function clearLessonData() {
  for (const key of Object.keys(sessionStorage)) {
    if (key.startsWith("rahbar.lesson.")) sessionStorage.removeItem(key);
  }
}

export function useCatalog(refresh = false, enabled = true) {
  const [items, setItems] = useState<Entry[]>();
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (!enabled) return;
    const controller = new AbortController();
    let loading = false;
    async function load() {
      if (loading || document.hidden) return;
      loading = true;
      try {
        const response = await fetch("/dev/lecture/catalog", {
          signal: AbortSignal.any([controller.signal, AbortSignal.timeout(15000)]),
          cache: "no-store",
        });
        if (!response.ok) throw new Error();
        const data = await response.json() as Entry[];
        if (!controller.signal.aborted) {
          setItems(data);
          setFailed(false);
        }
      } catch {
        if (!controller.signal.aborted) setFailed(true);
      } finally {
        loading = false;
      }
    }
    void load();
    document.addEventListener("visibilitychange", load);
    const timer = refresh ? window.setInterval(load, 15000) : undefined;
    return () => {
      controller.abort();
      document.removeEventListener("visibilitychange", load);
      window.clearInterval(timer);
    };
  }, [refresh, enabled]);
  return { items, failed };
}
