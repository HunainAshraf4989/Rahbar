import { AudioLines, Minus, Plus } from "lucide-react";

function VoicePrint() {
  return <svg className="voice-print" viewBox="0 0 460 278" aria-hidden="true">
    <defs>
      <pattern id="notebook" width="20" height="20" patternUnits="userSpaceOnUse">
        <circle cx="10" cy="10" r="1" fill="#ebdfb8" opacity=".26" />
      </pattern>
    </defs>
    <rect width="460" height="278" fill="url(#notebook)"/>
    <g fill="none" stroke="currentColor" strokeWidth="1.4">
      {Array.from({length: 11}, (_, i) => <path key={i}
        d={`M230 226 Q145 ${185-i*8} ${32+i*7} ${212-i*9} L${32+i*7} ${218-i*9} Q144 ${194-i*8} 230 232 Q316 ${194-i*8} ${428-i*7} ${218-i*9} L${428-i*7} ${212-i*9} Q315 ${185-i*8} 230 226`}
        opacity={.38+i*.06}/>)}
    </g>
    <g stroke="#f0bb52" strokeWidth="5" strokeLinecap="round">
      {[2,6,14,7,4,12,24,18,9,6,18,34,26,48,58,36,21,9,18,25,14,7,3,9,13,5,2].map((h,i) =>
        <path key={i} d={`M${100+i*10} ${90-h}v${2*h}`}/>)}
    </g>
  </svg>;
}

export function WelcomeGuide({ur}: {ur: boolean}) {
  const t = (en: string, translated: string) => ur ? translated : en;

  const steps = [
    [t("See the parts", "پرزے دیکھیں"), t("Turn the diagram as you listen. The part being explained lights up.", "سبق سنتے ہوئے تصویر گھمائیں۔ جس پرزے کی بات ہو رہی ہو وہ نمایاں ہو جاتا ہے۔")],
    [t("Ask in your own words", "اپنے لفظوں میں پوچھیں"), t("Pause to speak or type a question. Continue when you’re ready.", "سبق روک کر بولیں یا سوال لکھیں۔ جب چاہیں سبق دوبارہ جاری کریں۔")],
    [t("Explain it back", "خود سمجھائیں"), t("Take a quiz or record a short viva. Your feedback shows what to review.", "کوئز دیں یا زبانی جواب ریکارڈ کریں۔ فیڈبیک سے جانیں کہ کیا دہرانا ہے۔")],
  ];
  const questions = [
    [t("What can I study?", "میں کیا سیکھ سکتا ہوں؟"), t("Start with Auto Electrician. The first lessons cover relays and fuses.", "آٹو الیکٹریشن کورس سے شروع کریں۔ ابتدائی اسباق میں ریلے اور فیوز شامل ہیں۔")],
    [t("Can I mix Urdu and English?", "کیا میں اردو اور انگریزی ملا کر بول سکتا ہوں؟"), t("Yes. Ask in either language or use both in the same question.", "جی ہاں۔ آپ ایک ہی سوال میں دونوں زبانیں استعمال کر سکتے ہیں۔")],
    [t("Do I need a microphone?", "کیا مائیکروفون ضروری ہے؟"), t("Only for voice questions and the spoken viva. You can type questions and take quizzes without one.", "صرف زبانی سوال اور زبانی جائزے کے لیے۔ آپ مائیک کے بغیر سوال لکھ سکتے ہیں اور کوئز دے سکتے ہیں۔")],
    [t("How do I use WhatsApp?", "واٹس ایپ کیسے استعمال کروں؟"), t("Sign up with your WhatsApp number. Then open the WhatsApp icon on your dashboard to send a message or voice note.", "اپنے واٹس ایپ نمبر سے اکاؤنٹ بنائیں۔ پھر ڈیش بورڈ پر واٹس ایپ کا نشان دبائیں اور پیغام یا وائس نوٹ بھیجیں۔")],
  ];
  return <div className="welcome-guide">
    <section className="guide-about" id="about-rahbar" tabIndex={-1}>
      <div className="guide-wrap">
        <div>
          <p className="guide-kicker">{t("Who we are", "ہمارا تعارف")}</p>
          <h2>{t("Practical skills, in your own words.", "عملی ہنر، اپنی زبان میں۔")}</h2>
          <p>{t("We’re a student team building Rahbar for technical learners. Our first course pairs diagrams of automotive parts with a voice tutor you can talk to in Urdu, English or both.", "ہم طلبہ کی ایک ٹیم ہیں۔ ہم نے رہبر فنی تعلیم کے لیے بنایا ہے۔ پہلے کورس میں گاڑی کے پرزوں کی تصاویر کے ساتھ ایک استاد ہے جس سے آپ اردو، انگریزی یا دونوں زبانوں میں بات کر سکتے ہیں۔")}</p>
        </div>
        <VoicePrint/>
      </div>
    </section>
    <section className="guide-wrap guide-steps" id="how-it-works" tabIndex={-1} aria-label={t("How it works", "طریقہ کار")}>
      {steps.map(([heading, body], i) => <article key={heading}>
        <span aria-hidden="true">0{i+1}</span><h2>{heading}</h2><p>{body}</p>
      </article>)}
    </section>
    <section className="guide-faq" id="guide-faq" tabIndex={-1}>
      <div className="guide-wrap">
        <h2>{t("Frequently asked questions", "عام سوالات")}</h2>
        {questions.map(([q,a],i) => <details key={q} open={i === 0}>
          <summary>{q}<Plus aria-hidden="true" size={20}/><Minus aria-hidden="true" size={20}/></summary>
          <p>{a}</p>
        </details>)}
      </div>
    </section>
    <footer>
      <div className="guide-wrap">
        <strong><AudioLines size={25} aria-hidden="true"/>{t("Rahbar", "رہبر")}</strong>
        <nav aria-label={t("On this page", "اس صفحے پر")}>
          {[
            ["about-rahbar", t("About Rahbar", "رہبر کے بارے میں")],
            ["how-it-works", t("How it works", "طریقہ کار")],
            ["guide-faq", t("FAQs", "عام سوالات")],
          ].map(([id,label]) => <a key={id} href={"#" + id}>{label}</a>)}
        </nav>
      </div>
    </footer>
  </div>;
}
