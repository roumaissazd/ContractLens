import { useRef, useState } from "react";
import type { Settings } from "../api";
import type { Config } from "../types";

interface Props {
  config: Config;
  busy: boolean;
  onFile: (file: File, settings: Settings) => void;
  onSample: (name: string, settings: Settings) => void;
}

export default function UploadPanel({ config, busy, onFile, onSample }: Props) {
  const [provider, setProvider] = useState(config.default_provider);
  const [prompt, setPrompt] = useState(config.default_prompt);
  const [model, setModel] = useState(config.models[config.default_provider]?.[0] ?? "");
  const settings: Settings = { provider, model, prompt };
  const [dragging, setDragging] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  const pick = (files: FileList | null) => {
    if (files?.[0]) onFile(files[0], settings);
  };

  return (
    <section className="card upload">
      <div
        className={`dropzone${dragging ? " dragging" : ""}${busy ? " disabled" : ""}`}
        onClick={() => !busy && input.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          if (!busy) pick(e.dataTransfer.files);
        }}
        role="button"
        tabIndex={0}
        onKeyDown={(e) => e.key === "Enter" && !busy && input.current?.click()}
      >
        <strong>Dépose un contrat ici</strong>
        <span>ou clique pour choisir un fichier</span>
        <small>
          {config.accepted.join(", ")} · {config.max_upload_mb} Mo max
        </small>
        <input
          ref={input}
          type="file"
          accept={config.accepted.join(",")}
          hidden
          onChange={(e) => {
            pick(e.target.files);
            e.target.value = "";
          }}
        />
      </div>

      <div className="samples">
        <span>Pas de contrat sous la main ? Essaie un exemple :</span>
        {config.samples.map((name) => (
          <button key={name} className="link" disabled={busy} onClick={() => onSample(name, settings)}>
            {name.includes("fourniture") ? "🇫🇷 Contrat de fourniture" : "🇬🇧 Service agreement"}
          </button>
        ))}
      </div>

      <details className="options">
        <summary>Options</summary>
        <label>
          Fournisseur
          <select
            value={provider}
            onChange={(e) => {
              setProvider(e.target.value);
              setModel(config.models[e.target.value]?.[0] ?? "");
            }}
            disabled={busy}
          >
            {config.providers.map((p) => (
              <option key={p} value={p}>
                {p === "groq" ? "Groq (cloud)" : p === "ollama" ? "Ollama (100 % local)" : p}
              </option>
            ))}
          </select>
        </label>
        <label>
          Modèle
          <select value={model} onChange={(e) => setModel(e.target.value)} disabled={busy}>
            {(config.models[provider] ?? []).map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>
        </label>
        <label>
          Version du prompt
          <select value={prompt} onChange={(e) => setPrompt(e.target.value)} disabled={busy}>
            {config.prompts.map((p) => (
              <option key={p} value={p}>
                {p}
                {p === config.default_prompt ? " (recommandé)" : ""}
              </option>
            ))}
          </select>
        </label>
      </details>
    </section>
  );
}
