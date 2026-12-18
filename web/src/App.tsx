import { useEffect, useMemo, useRef, useState } from "react";
import { analyseSample, downloadExcel, getConfig, getJob, uploadContract } from "./api";
import ContractView from "./components/ContractView";
import ItemsTable from "./components/ItemsTable";
import Summary from "./components/Summary";
import UploadPanel from "./components/UploadPanel";
import type { Config, ExtractionResult, ItemType, Job, ReviewStatus } from "./types";

export default function App() {
  const [config, setConfig] = useState<Config | null>(null);
  const [job, setJob] = useState<Job | null>(null);
  const [result, setResult] = useState<ExtractionResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<ItemType | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const timer = useRef<number | undefined>(undefined);

  useEffect(() => {
    getConfig().then(setConfig, (e: Error) => setError(`Impossible de joindre l'API : ${e.message}`));
    return () => window.clearTimeout(timer.current);
  }, []);

  const busy = job !== null && (job.status === "queued" || job.status === "running");

  async function start(create: () => Promise<{ id: string }>) {
    window.clearTimeout(timer.current);
    setError(null);
    setResult(null);
    setFilter(null);
    setSelected(null);
    try {
      const { id } = await create();
      poll(id);
    } catch (e) {
      setError((e as Error).message);
      setJob(null);
    }
  }

  function poll(id: string) {
    getJob(id).then(
      (current) => {
        setJob(current);
        if (current.status === "done") setResult(current.result);
        else if (current.status === "error") setError(current.error);
        else timer.current = window.setTimeout(() => poll(id), 800);
      },
      (e: Error) => setError(e.message),
    );
  }

  function review(index: number, status: ReviewStatus) {
    setResult((r) => r && { ...r, items: r.items.map((item, i) => (i === index ? { ...item, status } : item)) });
  }

  function acceptVerified() {
    setResult(
      (r) =>
        r && {
          ...r,
          items: r.items.map((item) => (item.verified && item.status === "pending" ? { ...item, status: "accepted" } : item)),
        },
    );
  }

  const visible = useMemo(
    () =>
      (result?.items ?? [])
        .map((item, index) => ({ item, index }))
        .filter(({ item }) => !filter || item.type === filter),
    [result, filter],
  );
  const reviewed = result?.items.filter((i) => i.status !== "pending").length ?? 0;

  return (
    <div className="app">
      <header>
        <div>
          <h1>
            Contract<span>Lens</span>
          </h1>
          <p>
            L'IA lit le contrat et liste <b>qui doit faire quoi, pour quand, et ce qui se passe sinon</b>. Chaque ligne
            renvoie à la phrase exacte du contrat. Tu valides, puis tu exportes.
          </p>
        </div>
        {config && <span className="version">v{config.version}</span>}
      </header>

      {config && (
        <UploadPanel
          config={config}
          busy={busy}
          onFile={(file, settings) => start(() => uploadContract(file, settings))}
          onSample={(name, settings) => start(() => analyseSample(name, settings))}
        />
      )}

      {error && (
        <div className="alert error" role="alert">
          <strong>Erreur</strong> {error}
        </div>
      )}

      {busy && job && (
        <section className="card progress">
          <div>
            Analyse de <b>{job.filename}</b>…{" "}
            {job.total > 0 ? `clause ${job.done} / ${job.total}` : "lecture du document"}
          </div>
          <div className="bar">
            <div style={{ width: `${job.total ? (100 * job.done) / job.total : 5}%` }} />
          </div>
          <small>Une requête à l'IA par clause : compter environ une minute avec le plan gratuit de Groq.</small>
        </section>
      )}

      {result && job && (
        <>
          <Summary result={result} filter={filter} onFilter={setFilter} />

          <div className="toolbar">
            <span>
              <b>{result.source}</b> · modèle {result.model} · prompt {result.prompt} · {reviewed}/{result.items.length}{" "}
              validé(s)
            </span>
            <span className="actions">
              <button onClick={acceptVerified}>Tout accepter (vérifiés)</button>
              <button className="primary" onClick={() => downloadExcel(result).catch((e) => setError(e.message))}>
                Exporter Excel
              </button>
            </span>
          </div>

          <div className="workspace">
            <section className="card">
              <h2>Engagements extraits</h2>
              <ItemsTable items={visible} selected={selected} onSelect={setSelected} onReview={review} />
            </section>
            <section className="card">
              <h2>Contrat d'origine</h2>
              <p className="hint">Clique sur une ligne pour retrouver sa phrase, ou sur une phrase surlignée.</p>
              <ContractView text={job.text} items={result.items} selected={selected} onSelect={setSelected} />
            </section>
          </div>
        </>
      )}
    </div>
  );
}
