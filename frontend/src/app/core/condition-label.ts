/** Localize the structured condition code while preserving any legacy collector text. */
export function conditionLabel(value: string): string {
  const labels: Record<string, string> = {
    mint: $localize`:@@conditionMint:Mint`,
    excellent: $localize`:@@conditionExcellent:Excellent`,
    good: $localize`:@@conditionGood:Good`,
    fair: $localize`:@@conditionFair:Fair`,
    poor: $localize`:@@conditionPoor:Poor`,
    damaged: $localize`:@@conditionDamaged:Damaged`,
    unknown: $localize`:@@conditionUnknown:Unknown`,
    other: $localize`:@@conditionOther:Other`,
  };
  return labels[value] ?? value;
}
