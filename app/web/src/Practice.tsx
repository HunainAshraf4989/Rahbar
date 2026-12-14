import { useEffect, useRef, useState } from "react";
import { ArrowLeft, ArrowRight, BookOpen, Check, ClipboardCheck, Mic, RotateCcw, Search } from "lucide-react";
import { VivaRecorder } from "./VivaRecorder";
import { useCatalog, labels, type Entry } from "./catalog";
import "./practice.css";

type Kind = "quiz" | "viva";
type Pair = [string, string];
type Review = { choice: number; correct: number; why: Pair } | { matched: boolean[]; points: Pair[] };
type Result = { points: number; total: number; review: Review[] };
type Practice = {
  lesson: string; version: string;
  quiz: { prompt: Pair; options: Pair[] }[];
  viva: { prompt: Pair }[];
  latest: Partial<Record<Kind, Result>>;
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

const pageSize = 4;
type Feedback = { kind: Kind; data: Practice; title: string };

function LessonPractice({ entry, ur, review }: {
  entry: Entry; ur: boolean; review: (value: Feedback) => void;
}) {
  const t = (en: string, u: string) => ur ? u : en;
  const Forward = ur ? ArrowLeft : ArrowRight;
  const {title, course} = labels(entry, ur ? "ur" : "en");
  const {data, failed, missing, reload} = usePractice(entry.id);
  return <article className="practice-row" aria-label={title}>
    <div className="practice-art">
      <img loading="lazy" alt="" src={"/dev/lecture/preview?lesson=" + entry.id}
        onError={e => {e.currentTarget.hidden = true;}}/>
    </div>
    <div className="practice-name">
      <small>{course}</small>
      <h2>{title}</h2>
      <a href={"#lesson/" + entry.id}><BookOpen size={16}/>{t("Review lesson", "سبق دہرائیں")}</a>
    </div>
    {missing ? <p>{t("Practice coming soon", "مشق جلد دستیاب ہوگی")}</p> :
      failed ? <button className="button secondary" onClick={reload}>{t("Retry loading", "دوبارہ کوشش کریں")}</button> :
      <div className="practice-options">
        {(["quiz", "viva"] as const).map(kind => {
          const quiz = kind === "quiz";
          const result = data?.latest[kind];
          const name = quiz ? t("Quiz", "کوئز") : t("Spoken viva", "زبانی جائزہ");
          const action = result ? t("Retake", "دوبارہ دیں") : t("Start", "شروع کریں");
          return <div key={kind} className="practice-option">
            <span className={"practice-icon " + kind}>{quiz ? <ClipboardCheck size={21}/> : <Mic size={21}/>}</span>
            <div>
              <strong>{name}</strong>
              {result && data ?
                <button className="score-link" onClick={() => review({kind, data, title})}>
                  {t("Review score", "نتیجہ دیکھیں")} <bdi>{result.points}/{result.total}</bdi>
                </button> : data ?
                <small>{data[kind].length} {quiz ? t("multiple-choice questions", "کثیر الانتخابی سوالات") : t("spoken questions", "زبانی جوابات")}</small> :
                <span className="score-placeholder" aria-hidden="true"/>}
            </div>
            <a className={"button start-" + kind} href={"#" + kind + "/" + entry.id}
              aria-label={action + " " + name + " · " + title}>
              {action}<Forward size={16} aria-hidden="true"/>
            </a>
          </div>;
        })}
      </div>}
  </article>;
}

export function PracticePage({ ur, mode }: { ur: boolean; mode?: Kind }) {
  const requested = location.hash.split("/")[1];
  const { items, failed: catalogError } = useCatalog(!mode, true, requested);
  const current = items?.find(row => row.id === requested || (requested === "relay" && row.lesson_id === "relay-demo"));
  const { data, failed, missing, reload } = usePractice(mode ? current?.id : undefined);
  const t = (en: string, u: string) => ur ? u : en;
  const [review, setReview] = useState<Feedback>();
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(0);
  const Back = ur ? ArrowRight : ArrowLeft;
  const heading = t("Quiz & viva", "کوئز اور زبانی جائزہ");
  const text = current && labels(current, ur ? "ur" : "en");
  const matches = items?.filter(row =>
    [row.title, row.title_ur, row.course, row.course_ur].join(" ").toLowerCase().includes(search.trim().toLowerCase()));
  const last = Math.max(0, Math.ceil((matches?.length ?? 0) / pageSize) - 1);
  const index = Math.min(page, last);

  function changePage(next: number) {
    setPage(next);
    window.scrollTo(0, 0);
  }

  if (review) return <Attempt data={review.data} kind={review.kind} ur={ur}
    lessonTitle={review.title} previous={review.data.latest[review.kind]} back={() => setReview(undefined)}/>;
  if (mode && data && text) return <Attempt key={data.lesson} lessonTitle={text.title} data={data} ur={ur} kind={mode}/>;
  return <main id="main" className={"shell practice" + (mode ? " attempt" : "")}>
    {mode && <a className="practice-back" href="#quiz"><Back size={16}/>{heading}</a>}
    <div className="practice-heading">
      <h1>{mode ? (mode === "quiz" ? t("Quiz", "کوئز") : t("Spoken viva", "زبانی جائزہ")) : heading}</h1>
      {!mode && items && items.length > pageSize &&
        <label className="practice-search"><Search size={18}/>
          <input type="search" value={search} placeholder={t("Find a lesson", "سبق تلاش کریں")}
            aria-label={t("Find a lesson", "سبق تلاش کریں")} onChange={e => {setSearch(e.target.value);setPage(0);}}/>
        </label>}
    </div>
    {catalogError && !items || failed && !missing ?
      <button className="button secondary" onClick={failed ? reload : () => location.reload()}>{t("Retry loading", "دوبارہ کوشش کریں")}</button>
      : missing || (mode && items && !current) ? <p role="status">{t("Practice isn’t available for this lesson yet.", "اس سبق کی مشق ابھی دستیاب نہیں۔")}</p>
      : !matches || mode ? <div role="status" className="practice-loading">
        <span>{mode ? t("Loading questions…", "سوالات لوڈ ہو رہے ہیں…") : t("Loading lessons…", "اسباق لوڈ ہو رہے ہیں…")}</span>
        <div aria-hidden="true"/>{!mode && <div aria-hidden="true"/>}
      </div> : !matches.length ? <p role="status">{t("No lessons found.", "کوئی سبق نہیں ملا۔")}</p> :
      <div className="practice-list">
        {matches.slice(index * pageSize, (index + 1) * pageSize).map(entry =>
          <LessonPractice key={entry.id} entry={entry} ur={ur} review={value => {
            setReview(value); window.scrollTo(0, 0);
          }}/>)}
        {last > 0 && <div className="practice-actions">
          <button className="button secondary" disabled={!index} onClick={() => changePage(index-1)}>{t("Previous", "پچھلا")}</button>
          <bdi>{index+1} / {last+1}</bdi>
          <button className="button secondary" disabled={index === last} onClick={() => changePage(index+1)}>{t("Next", "اگلا")}</button>
        </div>}
      </div>}
  </main>;
}

function Attempt({ lessonTitle, data, ur, kind, previous, back }: {
  lessonTitle: string; data: Practice; ur: boolean; kind: Kind; previous?: Result; back?: () => void;
}) {
  const t = (en: string, u: string) => ur ? u : en;
  const lang = ur ? 1 : 0;
  const quiz = kind === "quiz";
  const items = data[kind];
  const [answers, setAnswers] = useState<(number | string)[]>([]);
  const [index, setIndex] = useState(0);
  const [result, setResult] = useState(previous);
  const [pending, setPending] = useState(false);
  const [recording, setRecording] = useState(false);
  const [error, setError] = useState("");
  const key = useRef(crypto.randomUUID());
  const title = quiz ? t("Quiz", "کوئز") : t("Spoken viva", "زبانی جائزہ");
  const Back = ur ? ArrowRight : ArrowLeft;
  const last = index === items.length - 1;

  function answer(value: string | number) {
    key.current = crypto.randomUUID();
    setError("");
    setAnswers(old => { const next = [...old]; next[index] = value; return next; });
  }

  async function submit() {
    if (pending || recording || items.some((_, i) => answers[i] === undefined)) return;
    setPending(true); setError("");
    try {
      const response = await fetch(endpoint(data.lesson) + "/" + kind + "/" + key.current, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ version: data.version, answers }), signal: AbortSignal.timeout(150000),
      });
      const body = await response.json();
      if (response.status === 422 && Number.isInteger(body.detail?.retry)) {
        setIndex(body.detail.retry);
        setAnswers(old => { const next = [...old]; delete next[body.detail.retry]; return next; });
        setError(t("Please record this answer again. The audio was unclear.", "آواز واضح نہیں تھی۔ یہ جواب دوبارہ ریکارڈ کریں۔"));
      } else if (response.status === 401) location.hash = "login";
      else if (response.status === 429) setError(t("Wait a minute before retrying.", "ایک منٹ بعد کوشش کریں۔"));
      else if (!response.ok) throw new Error();
      else { setResult(body); setAnswers([]); window.scrollTo(0,0); }
    } catch {
      setError(t("Couldn’t get a score. Your answers are still here. Try again.", "اسکور نہیں ملا۔ آپ کے جواب موجود ہیں۔ دوبارہ کوشش کریں۔"));
    } finally { setPending(false); }
  }

  return <main id="main" className="shell practice attempt">
    <a className="practice-back" href="#quiz" onClick={back}><Back size={16}/>{t("Quiz & viva", "کوئز اور زبانی جائزہ")}</a>
    <p className="attempt-lesson">{title}</p>
    <h1>{lessonTitle}</h1>
    {result ? <>
      <div className="result-summary" role="status"><h2>{t("Your score", "آپ کا اسکور")}</h2>
        <bdi>{result.points} / {result.total}</bdi></div>
      {result.review.map((r,i) => <article className="panel review" key={i}>
        <h3>{i+1}. {items[i].prompt[lang]}</h3>
        {"why" in r ? <>
          <p>{t("Your answer", "آپ کا جواب")} · {data.quiz[i].options[r.choice][lang]}</p>
          <strong>{r.choice === r.correct ? t("Correct", "درست") :
            t("Correct answer", "درست جواب") + " · " + data.quiz[i].options[r.correct][lang]}</strong>
          <p>{r.why[lang]}</p>
        </> : r.points.map((point,j) => <p key={j}><strong>{r.matched[j] ? t("Covered", "درست") : t("Review", "دہرائیں")}</strong> · {point[lang]}</p>)}
      </article>)}
      <div className="practice-actions">
        <a className="button secondary" href={"#lesson/"+data.lesson}>{t("Review lesson", "سبق دہرائیں")}</a>
        <button className="button primary" onClick={() => {
          if (previous) { location.hash = kind + "/" + data.lesson; return; }
          key.current = crypto.randomUUID(); setIndex(0); setResult(undefined); window.scrollTo(0,0);
        }}><RotateCcw size={16}/>{t("Try again", "دوبارہ کوشش")}</button>
      </div>
    </> : <section className="panel exercise">
      <div className="practice-meta"><span>{t("Question", "سوال")} <bdi>{index+1} / {items.length}</bdi></span>
        <progress value={index+1} max={items.length} aria-label={title}/></div>
      <h2 aria-live="polite" id="prompt">{items[index].prompt[lang]}</h2>
      <fieldset disabled={pending} aria-labelledby="prompt">
        {quiz ? data.quiz[index].options.map((choice,i) => <label className="answer-choice" key={i}>
          <input type="radio" name="choice" checked={answers[index]===i} onChange={() => answer(i)}/>
          <b>{"ABCD"[i]}</b>{choice[lang]}{answers[index]===i && <Check size={19}/>}
        </label>) : <>
          <p>{t("Speak in Urdu, English or both. You have 30 seconds.", "اردو، انگریزی یا دونوں میں جواب دیں۔ زیادہ سے زیادہ ۳۰ سیکنڈ۔")}</p>
          <VivaRecorder key={index} ur={ur} value={answers[index] as string} onChange={answer} busy={setRecording}/>
        </>}
      </fieldset>
      {error && <p role="alert">{error}</p>}
      <div className="practice-actions">
        <button className="button secondary" disabled={!index || recording || pending} onClick={() => setIndex(index-1)}>{t("Previous", "پچھلا")}</button>
        <button className="button primary" disabled={answers[index]===undefined || recording || pending}
          onClick={() => last ? void submit() : setIndex(index+1)}>
          {pending ? t("Checking answers…", "جوابات دیکھ رہے ہیں…") : last ? t("Submit answers", "جوابات جمع کریں") : t("Next", "اگلا")}
        </button>
      </div>
    </section>}
  </main>;
}
