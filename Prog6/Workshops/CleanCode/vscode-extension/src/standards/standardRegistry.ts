import { CodingStandard } from '../domain/codingStandard';
import { StandardId } from '../domain/finding';

/** Holds the available strategies. Open for extension: register a new CodingStandard here. */
export class StandardRegistry {
  private readonly standards = new Map<StandardId, CodingStandard>();

  register(standard: CodingStandard): this {
    this.standards.set(standard.id, standard);
    return this;
  }

  get(id: StandardId): CodingStandard | undefined {
    return this.standards.get(id);
  }

  all(): CodingStandard[] {
    return [...this.standards.values()];
  }

  select(ids: readonly string[]): CodingStandard[] {
    return ids.map((id) => this.standards.get(id as StandardId)).filter((s): s is CodingStandard => s !== undefined);
  }
}
