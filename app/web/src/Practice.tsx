import "./practice.css";
import { useEffect, useRef, useState } from "react";
import { ArrowLeft, ArrowRight, Check, ListChecks, Speech, RotateCcw } from "lucide-react";
import { useCatalog, labels, type Entry } from "./catalog";
import { LessonLibrary } from "./LessonLibrary";

type Kind = "quiz" | "viva";
type Pair = [string, string];
type Review = { choice: number; correct: number; why: Pair };
type Result = { points: number; total: number; review: Review[] };
type Practice = {
  lesson: string; version: string;
  quiz: { prompt: Pair; options: Pair[] }[];
  latest: { quiz?: Result };
};
const endpoint = (id: string) => "/api/v1/practice/" + encodeURIComponent(id);
export function usePractice(id?: string) {
  const [data, setData] = useState<Practice>();
  const [failed, setFailed] = useState(false);
  const [missing, setMissing] = useState(false);
  const [run, setRun] = useState(0);
  useEffect(() => {
    if (!id) return;
    const controller = new AbortController();
    setFailed(false);
    setMissing(false);
    fetch(endpoint(id), { cache: "no-store", signal: AbortSignal.any([controller.signal, AbortSignal.timeout(30000)]) })
      .then(response => {
        if (!response.ok) {
          if (response.status === 401 && !controller.signal.aborted) location.replace("#login");
          if (!controller.signal.aborted && response.status === 404) setMissing(true);
          throw new Error();
        }
        return response.json();
      }).then(value => { if (!controller.signal.aborted) setData(value); })
      .catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => controller.abort();
  }, [id, run]);
  return { data: data?.lesson === id ? data : undefined, missing, failed, reload: () => setRun(r => r + 1) };
}

type Feedback = { data: Practice; title: string };

function LessonPractice({ entry, ur, review }: {
  entry: Entry; ur: boolean; review: (value: Feedback) => void;
}) {
  const t = (en: string, u: string) => ur ? u : en;
  const Forward = ur ? ArrowLeft : ArrowRight;
  const {title} = labels(entry, ur ? "ur" : "en");
  const {data, failed, missing, reload} = usePractice(entry.id);
  const result = data?.latest.quiz;
  const action = result ? t("Retake", "دوبارہ دیں") : t("Start", "شروع کریں");
  return <div className="practice-options">
    <div className="practice-option">
      <span className="practice-icon"><ListChecks size={21}/></span>
      <div>
        <strong>{t("Quiz", "کوئز")}</strong>
        {missing ? <small>{t("Coming soon", "جلد دستیاب ہوگا")}</small> :
          result && data ? <button className="score-link" onClick={() => review({data, title})}>
            {t("Review score", "نتیجہ دیکھیں")} <bdi>{result.points}/{result.total}</bdi>
          </button> : data ? <small>{data.quiz.length} {t("multiple-choice questions", "کثیر الانتخابی سوالات")}</small> :
          !failed && <span className="score-placeholder" aria-hidden="true"/>}
      </div>
      {failed && !missing ? <button className="button secondary" onClick={reload}>{t("Retry", "دوبارہ کوشش کریں")}</button> :
        data && <a className="button start-quiz" href={"#quiz/" + entry.id}
          aria-label={action + " " + t("Quiz", "کوئز") + " · " + title}>{action}<Forward size={16}/></a>}
    </div>
    <a className="practice-option viva-link" href={"#viva/" + entry.id}>
      <span className="practice-icon viva"><Speech size={21}/></span>
      <div><strong>{t("Spoken viva", "زبانی جائزہ")}</strong>
        <small>{t("Coming soon", "جلد دستیاب ہوگا")}</small></div>
      <Forward size={17} aria-hidden="true"/>
    </a>
  </div>;
}

export function PracticePage({ ur, mode }: { ur: boolean; mode?: Kind }) {
  if (mode !== "viva") return <QuizPage ur={ur} mode={mode}/>;
  const Back = ur ? ArrowRight : ArrowLeft;
  return <main id="main" className="shell practice attempt">
    <a className="practice-back" href="#quiz"><Back size={16}/>{ur ? "جائزے" : "Assessments"}</a>
    <section className="panel viva-preview">
      <span className="practice-icon viva"><Speech size={24}/></span>
      <h1>{ur ? "زبانی جائزہ" : "Spoken viva"}</h1>
      <p>{ur ? "جلد دستیاب ہوگا" : "Coming soon"}</p>
    </section>
  </main>;
}

function QuizPage({ ur, mode }: { ur: boolean; mode?: "quiz" }) {
  const requested = location.hash.split("/")[1];
  const { items, failed: catalogError } = useCatalog(!mode, true, requested);
  const current = items?.find(row => row.id === requested || (requested === "relay" && row.lesson_id === "relay-demo"));
  const { data, failed, missing, reload } = usePractice(mode ? current?.id : undefined);
  const t = (en: string, u: string) => ur ? u : en;
  const [review, setReview] = useState<Feedback>();
  const Back = ur ? ArrowRight : ArrowLeft;
  const heading = t("Assessments", "جائزے");
  const text = current && labels(current, ur ? "ur" : "en");
  if (mode && data && text) return <Attempt key={data.lesson} lessonTitle={text.title} data={data} ur={ur}/>;
  const retry = <button className="button secondary" onClick={failed ? reload : () => location.reload()}>{t("Retry loading", "دوبارہ کوشش کریں")}</button>;
  if (!mode) return <LessonLibrary items={items} language={ur ? "ur" : "en"} heading={heading}
    detail={review && <Attempt data={review.data} ur={ur}
      lessonTitle={review.title} previous={review.data.latest.quiz} back={() => setReview(undefined)}/>}
    notice={catalogError && !items ? retry : null}
    renderOptions={entry => <LessonPractice entry={entry} ur={ur} review={value => {
      setReview(value); window.scrollTo(0, 0);
    }}/>}/>;
  return <main id="main" className="shell practice attempt">
    <a className="practice-back" href="#quiz"><Back size={16}/>{heading}</a>
    <h1>{t("Quiz", "کوئز")}</h1>
    {catalogError && !items || failed && !missing ? retry :
      missing || (items && !current) ? <p role="status">{t("Practice isn’t available for this lesson yet.", "اس سبق کی مشق ابھی دستیاب نہیں۔")}</p> :
      <div role="status" className="practice-loading">{t("Loading questions…", "سوالات لوڈ ہو رہے ہیں…")}<div aria-hidden="true"/></div>}
  </main>;
}

function Attempt({ lessonTitle, data, ur, previous, back }: {
  lessonTitle: string; data: Practice; ur: boolean; previous?: Result; back?: () => void;
}) {
  const t = (en: string, u: string) => ur ? u : en;
  const lang = ur ? 1 : 0;
  const items = data.quiz;
  const [answers, setAnswers] = useState<number[]>([]);
  const [index, setIndex] = useState(0);
  const [result, setResult] = useState(previous);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const key = useRef(crypto.randomUUID());
  const title = t("Quiz", "کوئز");
  const Back = ur ? ArrowRight : ArrowLeft;
  const last = index === items.length - 1;

  function answer(value: number) {
    key.current = crypto.randomUUID();
    setError("");
    setAnswers(old => { const next = [...old]; next[index] = value; return next; });
  }

  async function submit() {
    if (pending || items.some((_, i) => answers[i] === undefined)) return;
    setPending(true); setError("");
    try {
      const response = await fetch(endpoint(data.lesson) + "/quiz/" + key.current, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ version: data.version, answers }), signal: AbortSignal.timeout(150000),
      });
      const body = await response.json();
      if (response.status === 401) location.hash = "login";
      else if (response.status === 429) setError(t("Wait a minute before retrying.", "ایک منٹ بعد کوشش کریں۔"));
      else if (!response.ok) throw new Error();
      else { setResult(body); setAnswers([]); window.scrollTo(0,0); }
    } catch {
      setError(t("Couldn’t get a score. Your answers are still here. Try again.", "اسکور نہیں ملا۔ آپ کے جواب موجود ہیں۔ دوبارہ کوشش کریں۔"));
    } finally { setPending(false); }
  }

  return <main id="main" className="shell practice attempt">
    <a className="practice-back" href="#quiz" onClick={back}><Back size={16}/>{t("Assessments", "جائزے")}</a>
    <p className="attempt-lesson">{title}</p>
    <h1>{lessonTitle}</h1>
    {result ? <>
      <div className="result-summary" role="status"><h2>{t("Your score", "آپ کا اسکور")}</h2>
        <bdi>{result.points} / {result.total}</bdi></div>
      {result.review.map((r,i) => <article className="panel review" key={i}>
        <h3>{i+1}. {items[i].prompt[lang]}</h3>
          <p>{t("Your answer", "آپ کا جواب")} · {data.quiz[i].options[r.choice][lang]}</p>
          <strong>{r.choice === r.correct ? t("Correct", "درست") :
            t("Correct answer", "درست جواب") + " · " + data.quiz[i].options[r.correct][lang]}</strong>
          <p>{r.why[lang]}</p>
      </article>)}
      <div className="practice-actions">
        <a className="button secondary" href={"#lesson/"+data.lesson}>{t("Review lesson", "سبق دہرائیں")}</a>
        <button className="button primary" onClick={() => {
          if (previous) { location.hash = "quiz/" + data.lesson; return; }
          key.current = crypto.randomUUID(); setIndex(0); setResult(undefined); window.scrollTo(0,0);
        }}><RotateCcw size={16}/>{t("Try again", "دوبارہ کوشش")}</button>
      </div>
    </> : <section className="panel exercise">
      <div className="practice-meta"><span>{t("Question", "سوال")} <bdi>{index+1} / {items.length}</bdi></span>
        <progress value={index+1} max={items.length} aria-label={title}/></div>
      <h2 aria-live="polite" id="prompt">{items[index].prompt[lang]}</h2>
      <fieldset disabled={pending} aria-labelledby="prompt">
        {data.quiz[index].options.map((choice,i) => <label className="answer-choice" key={i}>
          <input type="radio" name="choice" checked={answers[index]===i} onChange={() => answer(i)}/>
          <b>{"ABCD"[i]}</b>{choice[lang]}{answers[index]===i && <Check size={19}/>}
        </label>)}
      </fieldset>
      {error && <p role="alert">{error}</p>}
      <div className="practice-actions">
        <button className="button secondary" disabled={!index || pending} onClick={() => setIndex(index-1)}>{t("Previous", "پچھلا")}</button>
        <button className="button primary" disabled={answers[index]===undefined || pending}
          onClick={() => last ? void submit() : setIndex(index+1)}>
          {pending ? t("Checking answers…", "جوابات دیکھ رہے ہیں…") : last ? t("Submit answers", "جوابات جمع کریں") : t("Next", "اگلا")}
        </button>
      </div>
    </section>}
  </main>;
}
