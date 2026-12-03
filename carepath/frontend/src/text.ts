/** A number with its noun, for example "1 outcome" or "1,212 discharges". */
export function count(n: number, one: string, many: string = `${one}s`): string {
  return `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;
}
