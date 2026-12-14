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

let recentEntries: Entry[] = [];

export function clearLessonData() {
  recentEntries = [];
  for (const key of Object.keys(sessionStorage)) {
    if (key.startsWith("rahbar.lesson.")) sessionStorage.removeItem(key);
  }
}

export function useCatalog(refresh = false, enabled = true, selected?: string) {
  const [items, setItems] = useState<Entry[] | undefined>(() =>
    selected && recentEntries.some(item => item.id === selected) ? recentEntries : undefined);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (!enabled) return;
    const controller = new AbortController();
    let loading = false;
    async function load() {
      if (loading || document.hidden) return;
      loading = true;
      setFailed(false);
      try {
        const response = await fetch("/dev/lecture/catalog", {
          signal: AbortSignal.any([controller.signal, AbortSignal.timeout(60000)]),
          cache: "no-store",
        });
        if (response.status === 401) location.replace("#login");
        if (!response.ok) throw new Error();
        const data = await response.json() as Entry[];
        if (!controller.signal.aborted) {
          recentEntries = data;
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
