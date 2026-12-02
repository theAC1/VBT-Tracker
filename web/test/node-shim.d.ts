// Kleinste Typen fuer die drei Node-Funktionen, die der Export-Test braucht. Bewusst ohne
// @types/node, damit keine weitere Abhaengigkeit noetig ist.
declare module 'node:fs' {
  export function readFileSync(path: string, encoding: 'utf-8'): string;
  export function writeFileSync(path: string, data: string): void;
  export function existsSync(path: string): boolean;
}
declare module 'node:child_process' {
  export function execFileSync(file: string, args: string[], options: { encoding: 'utf-8'; maxBuffer?: number }): string;
}
declare module 'node:url' {
  export function fileURLToPath(url: string | URL): string;
}
declare const process: { env: Record<string, string | undefined> };
