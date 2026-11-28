import { Hammer } from "lucide-react";

export default function Placeholder({ title }: { title: string }) {
  return (
    <div>
      <h1 className="mb-4 text-xl font-semibold">{title}</h1>
      <div className="card flex items-center gap-3 p-6 text-sm text-slate-600">
        <Hammer className="h-5 w-5 text-slate-400" aria-hidden />
        Built in a later phase. Your role already has access, so it will appear here.
      </div>
    </div>
  );
}
