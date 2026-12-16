import { useState } from "react";
import { ArrowLeft, ArrowRight, BookOpen, ListChecks, Speech } from "lucide-react";
import { labels, useCatalog, type Entry } from "./catalog";
import type { Language } from "./copy";
import { Pagination, pageSize } from "./LessonLibrary";
import { usePractice } from "./Practice";
import { WhatsAppTutor } from "./WhatsAppTutor";
import "./dashboard.css";

function ProgressRow({ entry, language }: { entry: Entry; language: Language }) {
  const {data, failed, missing, reload} = usePractice(entry.id);
  const ur = language === "ur";
  const {title, course} = labels(entry, language);
  function quizScore() {
    if (missing) return ur ? "دستیاب نہیں" : "Not published";
    if (!data) return "…";
    const result = data.latest.quiz;
    return result ? <bdi className="earned">{result.points} / {result.total}</bdi> : ur ? "شروع نہیں کیا" : "Not attempted";
  }
  return <li className="progress-line">
    <div className="progress-lesson">
      <small>{course}</small>
      <a href={"#lesson/" + entry.id}>{title}</a>
    </div>
    {failed && !missing ? <button className="score-retry" onClick={reload}>{ur ? "دوبارہ کوشش کریں" : "Retry scores"}</button> :
      <>
        <div><span>{ur ? "کوئز" : "Quiz"}</span>{quizScore()}</div>
        <div><span>{ur ? "زبانی جائزہ" : "Spoken viva"}</span>{ur ? "جلد دستیاب ہوگا" : "Coming soon"}</div>
      </>}
  </li>;
}

export function Dashboard({ language, studentName }: { language: Language; studentName?: string }) {
  const { items, failed } = useCatalog(true);
  const [page, setPage] = useState(0);
  const last = Math.max(0, Math.ceil((items?.length ?? 0) / pageSize) - 1);
  const index = Math.min(page, last);
  const first = studentName?.trim().split(/\s+/)[0];
  const ur = language === "ur";
  const Forward = ur ? ArrowLeft : ArrowRight;
  return <main className="shell dashboard" id="main">
    <header className="dashboard-welcome">
      <div>
        <p>{ur ? "ڈیش بورڈ" : "Dashboard"}</p>
        <h1>{ur ? "خوش آمدید" : "Welcome"}{first && <>{ur ? "، " : ", "}<bdi>{first}</bdi></>}</h1>
        <a className="button" href="#course">{ur ? "کورسز کھولیں" : "Open courses"}<Forward size={17}/></a>
      </div>
      <svg className="study-books" viewBox="0 0 320 200" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round">
        <circle cx="160" cy="100" r="94" opacity=".2"/>
        <circle cx="160" cy="100" r="76" opacity=".25" strokeDasharray="2 6"/>
        {[0,1,2].map(i => <g key={i} transform={`translate(${i === 1 ? -9 : 0},${i * -32})`}>
          <path d="M80 137H260Q249 152 260 167H80Q60 152 80 137Z" fill="var(--forest-deep)"/>
          <path d="M80 137V167M87 137V167M211 137V167M218 137V167"/>
          <path d="M220 143H255M220 151H254M220 159H255" opacity=".45"/>
          <path d="M111 152H151M159 152L164 147L169 152L164 157Z"/>
        </g>)}
        <path d="M178 74V118L188 110L198 118V74Z" fill="var(--accent)" stroke="none"/>
        <path d="M105 63Q134 51 163 69Q198 48 242 63M90 54Q126 32 163 65Q192 32 233 52M162 64V74"/>
      </svg>
    </header>
    <section aria-labelledby="progress-title">
      <h2 id="progress-title">{ur ? "تازہ ترین نتائج" : "Latest assessment results"}</h2>
      {!items ? failed ? <button className="button secondary" onClick={() => location.reload()}>{ur ? "دوبارہ کوشش کریں" : "Retry"}</button> :
        <p role="status">{ur ? "نتائج لوڈ ہو رہے ہیں…" : "Loading results…"}</p> :
        !items.length ? <p>{ur ? "ابھی کوئی سبق شائع نہیں ہوا۔" : "No lessons published yet."}</p> :
        <div className="panel progress-table">
          <div className="progress-line progress-head" aria-hidden="true">
            <div><BookOpen/>{ur ? "سبق" : "Lesson"}</div>
            <div><ListChecks/>{ur ? "کوئز" : "Quiz"}</div>
            <div><Speech/>{ur ? "زبانی جائزہ" : "Spoken viva"}</div>
          </div>
          <ul>{items.slice(index * pageSize, (index + 1) * pageSize).map(entry =>
            <ProgressRow key={entry.id} entry={entry} language={language}/>)}</ul>
          <Pagination page={index} last={last} ur={ur} onChange={setPage}/>
        </div>}
    </section>
    <WhatsAppTutor language={language}/>
  </main>;
}
