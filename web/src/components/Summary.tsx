import { TYPE_HELP, TYPE_LABELS, TYPES } from "../labels";
import type { ExtractionResult, ItemType } from "../types";

interface Props {
  result: ExtractionResult;
  filter: ItemType | null;
  onFilter: (type: ItemType | null) => void;
}

export default function Summary({ result, filter, onFilter }: Props) {
  const count = (type: ItemType) => result.items.filter((i) => i.type === type).length;
  const verified = result.items.filter((i) => i.verified).length;
  const injections = result.warnings.filter((w) => w.kind === "prompt_injection");

  return (
    <>
      {injections.length > 0 && (
        <div className="alert" role="alert">
          <strong>⚠ Tentative d'injection de prompt détectée</strong>
          {injections.map((w) => (
            <div key={w.clause_id + w.detail}>
              Le contrat contient « {w.detail} » (clause {w.clause_id}). L'IA a reçu la consigne de l'ignorer :
              vérifie quand même cette clause.
            </div>
          ))}
        </div>
      )}

      <div className="stats">
        {TYPES.map((type) => (
          <button
            key={type}
            className={`stat type-${type}${filter === type ? " active" : ""}`}
            onClick={() => onFilter(filter === type ? null : type)}
            title={`Filtrer : ${TYPE_HELP[type]}`}
          >
            <span className="stat-value">{count(type)}</span>
            <span className="stat-label">{TYPE_LABELS[type]}s</span>
            <span className="stat-help">{TYPE_HELP[type]}</span>
          </button>
        ))}
        <div className="stat neutral" title="Citations retrouvées mot pour mot dans le contrat">
          <span className="stat-value">
            {verified}/{result.items.length}
          </span>
          <span className="stat-label">Vérifiées</span>
          <span className="stat-help">citation trouvée dans le texte</span>
        </div>
      </div>
    </>
  );
}
