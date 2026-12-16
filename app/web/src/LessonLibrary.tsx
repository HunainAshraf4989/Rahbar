import { useState, type ReactNode } from "react";
import { ArrowLeft, ArrowRight, AudioLines, BookOpen, Search } from "lucide-react";
import { labels, type Entry } from "./catalog";
import { copy, type Language } from "./copy";
import "./library.css";

export const pageSize = 4;

export function Pagination({ page, last, ur, onChange }: {
  page: number; last: number; ur: boolean; onChange: (page: number) => void;
}) {
  if (!last) return null;
  return <div className="practice-actions">
    <button className="button secondary" disabled={!page} onClick={() => onChange(page-1)}>{ur ? "پچھلا" : "Previous"}</button>
    <bdi aria-live="polite">{page+1} / {last+1}</bdi>
    <button className="button secondary" disabled={page === last} onClick={() => onChange(page+1)}>{ur ? "اگلا" : "Next"}</button>
  </div>;
}

export function LessonLibrary({ items, heading, language, notice, detail, renderOptions }: {
  items?: Entry[]; heading: string; language: Language; notice?: ReactNode; detail?: ReactNode;
  renderOptions?: (entry: Entry) => ReactNode;
}) {
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(0);
  if (detail) return <>{detail}</>;
  const ur = language === "ur";
  const Forward = ur ? ArrowLeft : ArrowRight;
  const prompt = ur ? "سبق تلاش کریں" : "Find a lesson";
  const searchable = items && items.length > pageSize;
  const matches = searchable ? items.filter(row =>
    [row.title, row.title_ur, row.course, row.course_ur].join(" ").toLowerCase().includes(search.trim().toLowerCase())) : items;
  const last = Math.max(0, Math.ceil((matches?.length ?? 0) / pageSize) - 1);
  const index = Math.min(page, last);
  return <main id="main" className="shell practice">
    <div className="practice-heading">
      <h1>{heading}</h1>
      {searchable && <label className="practice-search"><Search size={18} aria-hidden="true"/>
        <input type="search" value={search} placeholder={prompt} aria-label={prompt}
          onChange={event => { setSearch(event.target.value); setPage(0); }}/>
      </label>}
    </div>
    {notice}
    {!matches ? !notice && <div role="status" className="practice-loading">
      <span>{ur ? "اسباق لوڈ ہو رہے ہیں…" : "Loading lessons…"}</span>
      <div aria-hidden="true"/><div aria-hidden="true"/>
    </div> : !matches.length ? <p role="status">{ur ? "کوئی سبق نہیں ملا۔" : "No lessons found."}</p> :
      <div className="practice-list">
        {matches.slice(index * pageSize, (index + 1) * pageSize).map(entry => {
          const {title, course, description} = labels(entry, language);
          const href = "#lesson/" + entry.id;
          return <article key={entry.id} className="practice-row" aria-label={title}>
            <div className="practice-art">
              <img loading="lazy" alt="" src={"/dev/lecture/preview?lesson=" + entry.id}
                onError={event => { event.currentTarget.hidden = true; }}/>
            </div>
            <div className="practice-name">
              <small>{course}</small>
              <h2>{title}</h2>
              {renderOptions ? <a href={href}><BookOpen size={16}/>{ur ? "سبق دہرائیں" : "Review lesson"}</a>
                : <small className="lesson-count"><AudioLines size={16} aria-hidden="true"/>
                    {ur ? entry.count + " حصے" : entry.count + (entry.count === 1 ? " segment" : " segments")}
                  </small>}
            </div>
            {renderOptions ? renderOptions(entry) : <div className="lesson-open">
              {description && <p>{description}</p>}
              <a className="button primary" href={href} aria-label={copy[language].open + " · " + title}>
                {copy[language].open}<Forward size={17} aria-hidden="true"/>
              </a>
            </div>}
          </article>;
        })}
        <Pagination page={index} last={last} ur={ur} onChange={next => { setPage(next); window.scrollTo(0, 0); }}/>
      </div>}
  </main>;
}
