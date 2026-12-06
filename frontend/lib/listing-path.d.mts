import type { Query } from './api';
export const PREFIX: Record<string, string>;
export const SEGMENT: Record<'marca' | 'tipo' | 'cat', string>;
export function slugify(text: string): string;
export function listingPath(base: string, query: Query, ignore?: Query): string;
