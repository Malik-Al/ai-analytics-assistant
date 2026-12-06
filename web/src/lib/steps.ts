// Graph node name (agent/) -> label shown in the step timeline
export const STEP_LABELS: Record<string, string> = {
  contextualize: 'Understanding the question',
  route: 'Choosing a route',
  search_docs: 'Searching the docs',
  load_schema: 'Reading the schema',
  write_sql: 'Writing SQL',
  run_sql: 'Running SQL',
  answer: 'Writing the answer',
}

/** Human label for a graph node; an unknown node is shown by its name. */
export function stepLabel(node: string): string {
  return STEP_LABELS[node] ?? node
}
