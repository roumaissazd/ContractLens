import type { ItemType } from "./types";

export const TYPE_LABELS: Record<ItemType, string> = {
  obligation: "Obligation",
  right: "Droit",
  penalty: "Pénalité",
  deadline: "Échéance",
};

export const TYPE_HELP: Record<ItemType, string> = {
  obligation: "ce qu'une partie doit faire",
  right: "ce qu'une partie peut faire",
  penalty: "ce qui est dû en cas de problème",
  deadline: "une date qui ne dépend d'aucune action",
};

export const TYPES: ItemType[] = ["obligation", "right", "penalty", "deadline"];
