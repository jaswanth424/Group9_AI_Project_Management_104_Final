import { CheckCircle2, XCircle } from "lucide-react";
import { useState } from "react";
import { ErrorText, Loading, Note, PageHeader, Section, hourLabel, useAction, useApi } from "../components/ui";

/* eslint-disable @typescript-eslint/no-explicit-any */
type T = any;

export default function TrainingPage() {
  const quiz = useApi<T>(["quiz"], "/api/training/quiz");
  const status = useApi<T>(["training-status"], "/api/training/status");
  const act = useAction<unknown, T>();
  const [answers, setAnswers] = useState<Record<number, number>>({});
  const [conf, setConf] = useState(80);
  if (!quiz.data || !status.data) return <Loading />;
  const result = act.data;
  const feedback: Record<number, T> = Object.fromEntries((result?.feedback ?? []).map((f: T) => [f.id, f]));
  const latest = status.data.latest;
  return (
    <div className="max-w-4xl space-y-5">
      <PageHeader title="Training check" subtitle={`Ten questions on what the score means, what it does not mean, and when to disagree. Pass mark ${quiz.data.pass_mark_pct}%, plus a confidence rating of at least 80%. ${quiz.data.source}`} />
      {latest && <Note tone={latest.passed ? "ok" : "warn"}>Your last result: quiz {latest.quiz_pct}%, confidence {latest.confidence_pct}%, {latest.passed ? "passed" : "not passed yet"} ({hourLabel(latest.hour)}).</Note>}
      {status.data.site && <p className="text-sm text-slate-600">At your site, {status.data.site.trained} of {status.data.site.total} nurses have passed. All of them should pass before the unit goes live.</p>}
      <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); act.mutate({ path: "/api/training/submit", body: { answers, confidence_pct: conf } }); }}>
        {quiz.data.questions.map((q: T) => {
          const fb = feedback[q.id];
          return (
            <Section key={q.id} title={`${q.id + 1}. ${q.text}`}>
              <div className="space-y-1.5">
                {q.options.map((o: string, i: number) => (
                  <label key={i} className="flex cursor-pointer items-center gap-2 text-sm">
                    <input type="radio" name={`q${q.id}`} checked={answers[q.id] === i} disabled={!!result}
                      onChange={() => setAnswers({ ...answers, [q.id]: i })} />{o}
                  </label>
                ))}
              </div>
              {fb && (
                <p className={`mt-2 flex items-start gap-1.5 text-xs ${fb.correct ? "text-emerald-700" : "text-red-700"}`}>
                  {fb.correct ? <CheckCircle2 className="h-4 w-4" /> : <XCircle className="h-4 w-4" />}
                  {fb.correct ? "Correct." : `The answer is: ${fb.answer}.`} {fb.explanation}
                </p>
              )}
            </Section>
          );
        })}
        <Section title={quiz.data.confidence_question}>
          <div className="flex items-center gap-3">
            <input type="range" min={0} max={100} step={5} value={conf} disabled={!!result} onChange={(e) => setConf(Number(e.target.value))} className="w-72 accent-brand-600" />
            <span className="font-mono font-semibold">{conf}</span>
          </div>
        </Section>
        <ErrorText error={act.error} />
        {result ? (
          <div className="flex items-center gap-3">
            <Note tone={result.passed ? "ok" : "warn"}>Quiz {result.quiz_pct}%, confidence {result.confidence_pct}%. {result.passed ? "Passed." : "Not passed. Review the explanations and try again."}</Note>
            <button type="button" className="btn-secondary" onClick={() => { act.reset(); setAnswers({}); }}>Try again</button>
          </div>
        ) : <button className="btn-primary" disabled={Object.keys(answers).length < quiz.data.questions.length}>Submit</button>}
      </form>
    </div>
  );
}
