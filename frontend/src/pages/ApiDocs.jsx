// frontend/src/pages/ApiDocs.jsx
import { useState } from "react";

export default function ApiDocs() {
  const [mode, setMode] = useState("swagger"); // "swagger" | "redoc"
  const src = mode === "swagger" ? "/api/docs" : "/api/redoc";
  return (
    <main className="max-w-6xl mx-auto p-4 sm:p-6 lg:p-8">
      <div className="flex items-center justify-between mb-4">
        <h1 className="text-2xl font-bold">API Docs</h1>
        <div className="flex gap-2">
          <button
            onClick={() => setMode("swagger")}
            className={`px-3 py-1.5 text-sm rounded ${mode==='swagger' ? 'bg-slate-800 text-white' : 'bg-slate-100'}`}
            type="button"
          >
            Swagger
          </button>
          <button
            onClick={() => setMode("redoc")}
            className={`px-3 py-1.5 text-sm rounded ${mode==='redoc' ? 'bg-slate-800 text-white' : 'bg-slate-100'}`}
            type="button"
          >
            ReDoc
          </button>
        </div>
      </div>
      <div style={{height: "calc(100vh - 10rem)"}} className="border rounded overflow-hidden bg-white">
        <iframe title="API Docs" src={src} style={{width:"100%", height:"100%", border:"0"}} />
      </div>
    </main>
  );
}
