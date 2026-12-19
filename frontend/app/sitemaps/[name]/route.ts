import { SITEMAPS, type SitemapName, sitemapEntries, urlset } from '../../../lib/sitemap';
export const dynamic = 'force-dynamic';
export async function GET(_: Request, { params }: { params: Promise<{ name: string }> }) {
  const file = (await params).name, name = file.slice(0, -'.xml'.length);
  if (!file.endsWith('.xml') || !(SITEMAPS as readonly string[]).includes(name)) return new Response('No encontrado', { status: 404 });
  return urlset(await sitemapEntries(name as SitemapName));
}
