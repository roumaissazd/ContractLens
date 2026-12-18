import { TYPE_LABELS } from "../labels";
import type { ContractItem, ReviewStatus } from "../types";

interface Props {
  items: { item: ContractItem; index: number }[];
  selected: number | null;
  onSelect: (index: number) => void;
  onReview: (index: number, status: ReviewStatus) => void;
}

function when(item: ContractItem) {
  if (item.due_date) return new Date(item.due_date).toLocaleDateString("fr-FR");
  return item.time_limit ?? "";
}

export default function ItemsTable({ items, selected, onSelect, onReview }: Props) {
  if (items.length === 0) return <p className="empty">Aucun élément pour ce filtre.</p>;

  return (
    <div className="table-wrap">
    <table className="items">
      <thead>
        <tr>
          <th>Type</th>
          <th>Qui</th>
          <th>Quoi</th>
          <th>Quand</th>
          <th>Montant</th>
          <th title="La citation a été retrouvée mot pour mot dans le contrat">Source</th>
          <th>Validation</th>
        </tr>
      </thead>
      <tbody>
        {items.map(({ item, index }) => (
          <tr
            key={index}
            className={`${selected === index ? "selected " : ""}status-${item.status}`}
            onClick={() => onSelect(index)}
          >
            <td>
              <span className={`badge type-${item.type}`}>{TYPE_LABELS[item.type]}</span>
            </td>
            <td className="party">{item.party}</td>
            <td>{item.summary}</td>
            <td className="nowrap">{when(item)}</td>
            <td className="nowrap">{item.amount ?? ""}</td>
            <td className="nowrap">
              {item.verified ? (
                <span className="ok" title={item.quote}>✓ p. {item.page}</span>
              ) : (
                <span className="ko" title="Cette phrase n'existe pas dans le contrat : l'IA l'a peut-être inventée">
                  ✗ introuvable
                </span>
              )}
            </td>
            <td className="nowrap" onClick={(e) => e.stopPropagation()}>
              <button
                className={`review accept${item.status === "accepted" ? " on" : ""}`}
                aria-label="Accepter"
                title="Accepter"
                onClick={() => onReview(index, item.status === "accepted" ? "pending" : "accepted")}
              >
                ✓
              </button>
              <button
                className={`review reject${item.status === "rejected" ? " on" : ""}`}
                aria-label="Rejeter"
                title="Rejeter"
                onClick={() => onReview(index, item.status === "rejected" ? "pending" : "rejected")}
              >
                ✗
              </button>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
    </div>
  );
}
