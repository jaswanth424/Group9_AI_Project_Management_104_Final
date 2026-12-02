import { ClipboardPen, PlugZap } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { shortClock } from "../dates";
import { ErrorText, Loading, Note, PageHeader, Section, errorText, useAction, useApi } from "../components/ui";

interface Field {
  field: string; label: string; kind: "choice" | "number"; options: { value: string; label: string }[];
  min: number; max: number; default: string | number;
}
interface Form {
  unit: { id: number; name: string; site: string; feed_active: boolean };
  hour: number;
  groups: { group: string; fields: Field[] }[];
}

export default function ManualDischargePage() {
  const { data, isLoading, error } = useApi<Form>(["manual-form"], "/api/manual-discharge/form");
  const act = useAction<unknown, { id: number }>();
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [mrn, setMrn] = useState("");
  const [values, setValues] = useState<Record<string, string | number>>({});
  const [checked, setChecked] = useState(false);
  const [diabetes, setDiabetes] = useState(false);

  useEffect(() => {
    if (data && !Object.keys(values).length) {
      setValues(Object.fromEntries(data.groups.flatMap((g) => g.fields.map((f) => [f.field, f.default]))));
    }
  }, [data, values]);
  useEffect(() => {
    if (act.data?.id) navigate(`/worklist?patient=${act.data.id}`);
  }, [act.data, navigate]);

  if (isLoading) return <Loading />;
  if (error || !data) return <Note tone="danger">{errorText(error)}</Note>;
  const set = (k: string, v: string | number) => setValues((old) => ({ ...old, [k]: v }));
  const ready = name.trim().length >= 3 && mrn.trim().length >= 3 && diabetes && checked && !act.isPending;

  return (
    <form className="space-y-6" onSubmit={(e) => { e.preventDefault(); if (ready) act.mutate({ path: "/api/manual-discharge", body: { name: name.trim(), mrn: mrn.trim(), has_diabetes: diabetes, inputs: values } }); }}>
      <PageHeader title="Enter a discharge by hand"
        subtitle={<>{data.unit.site}, {data.unit.name}. Use this when a patient with diabetes who went home is missing from the record feed. The patient is scored as soon as you save and joins the discharge queue. Only patients with diabetes can be scored.</>} />

      {!data.unit.feed_active && (
        <Note tone="warn" icon={PlugZap}>The record feed for {data.unit.name} is off. Discharges will not arrive on their own until it is back.</Note>
      )}

      <div className="grid items-start gap-6 xl:grid-cols-3">
        <div className="space-y-6 xl:col-span-2">
          <Section title="Patient" subtitle={`Discharge time: ${shortClock(data.hour)}, the current hospital time.`}>
            <div className="grid gap-4 sm:grid-cols-2">
              <div><label className="label" htmlFor="m-name">Full name</label>
                <input id="m-name" className="input" value={name} onChange={(e) => setName(e.target.value)} autoComplete="off" /></div>
              <div><label className="label" htmlFor="m-mrn">MRN</label>
                <input id="m-mrn" className="input" value={mrn} onChange={(e) => setMrn(e.target.value)} autoComplete="off" placeholder="For example CV-1234567" /></div>
            </div>
          </Section>

          {data.groups.map((g) => (
            <Section key={g.group} title={g.group}>
              <div className="grid gap-x-4 gap-y-3 sm:grid-cols-2 lg:grid-cols-3">
                {g.fields.map((f) => (
                  <div key={f.field} className="min-w-0">
                    <label className="label" htmlFor={`m-${f.field}`}>{f.label}</label>
                    {f.kind === "choice" ? (
                      <select id={`m-${f.field}`} className="input" value={String(values[f.field] ?? "")} onChange={(e) => set(f.field, e.target.value)}>
                        {f.options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                      </select>
                    ) : (
                      <input id={`m-${f.field}`} type="number" className="input" min={f.min} max={f.max} step={1}
                        value={values[f.field] ?? ""} onChange={(e) => set(f.field, e.target.value === "" ? "" : Number(e.target.value))} />
                    )}
                  </div>
                ))}
              </div>
            </Section>
          ))}
        </div>

        <div className="space-y-6 xl:sticky xl:top-0">
          <Section title="Before you save">
            <div className="space-y-3 text-sm leading-relaxed text-slate-700">
              <p className="flex gap-2"><ClipboardPen className="mt-0.5 h-4 w-4 shrink-0 text-brand-600" aria-hidden />Each field starts at the most common value for adults on medical wards. Check every field against the patient's record and change what differs.</p>
              <p>The score uses the settings in force now. The entry is marked "Entered by hand" in the queue and recorded in the audit log under your name.</p>
              <label className="flex cursor-pointer items-start gap-2 rounded-lg border border-slate-200 p-3">
                <input type="checkbox" className="mt-0.5 accent-brand-700" checked={diabetes} onChange={(e) => setDiabetes(e.target.checked)} />
                <span>The patient has a diagnosis of diabetes in their record.</span>
              </label>
              <label className="flex cursor-pointer items-start gap-2 rounded-lg border border-slate-200 p-3">
                <input type="checkbox" className="mt-0.5 accent-brand-700" checked={checked} onChange={(e) => setChecked(e.target.checked)} />
                <span>I have checked these details against the patient's record.</span>
              </label>
              <ErrorText error={act.error} />
              <div className="flex flex-wrap justify-end gap-2 pt-1">
                <Link to="/worklist" className="btn-secondary">Cancel</Link>
                <button className="btn-primary" disabled={!ready}>{act.isPending ? "Scoring" : "Score and add to queue"}</button>
              </div>
            </div>
          </Section>
        </div>
      </div>
    </form>
  );
}
