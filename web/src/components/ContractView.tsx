import { useEffect, useMemo, useRef } from "react";
import { segmentText } from "../lib/highlight";
import type { ContractItem } from "../types";

interface Props {
  text: string;
  items: ContractItem[];
  selected: number | null;
  onSelect: (index: number) => void;
}

/** The original contract, with every extracted sentence highlighted in the colour of its type. */
export default function ContractView({ text, items, selected, onSelect }: Props) {
  const segments = useMemo(() => segmentText(text, items.map((i) => i.quote)), [text, items]);
  const container = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (selected === null) return;
    container.current
      ?.querySelector(`[data-item="${selected}"]`)
      ?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [selected]);

  return (
    <div className="contract" ref={container}>
      {segments.map((segment, i) =>
        segment.itemIndex === null ? (
          <span key={i}>{segment.text}</span>
        ) : (
          <mark
            key={i}
            data-item={segment.itemIndex}
            className={`type-${items[segment.itemIndex].type}${selected === segment.itemIndex ? " selected" : ""}${
              items[segment.itemIndex].status === "rejected" ? " rejected" : ""
            }`}
            onClick={() => onSelect(segment.itemIndex!)}
          >
            {segment.text}
          </mark>
        ),
      )}
    </div>
  );
}
