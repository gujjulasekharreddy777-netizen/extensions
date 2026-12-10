// Next.js (App Router) + TypeScript entry — mirrors ../index.html against the same REST API.
// Production swap-in: `npm i && npm run dev` with NEXT_PUBLIC_API=http://localhost:8000
const API = process.env.NEXT_PUBLIC_API ?? "http://localhost:8000";
export default async function Page() {
  const res = await fetch(`${API}/api/items?kind=lost`, { cache: "no-store" }).catch(() => null);
  const items = res?.ok ? (await res.json()).items : [];
  return (
    <main style={{ padding: 24, fontFamily: "system-ui" }}>
      <h1>🔍 Lost &amp; Found Detective</h1>
      <p>I lost something · I found something — full flows live in ../index.html (zero-build demo UI).</p>
      <h2>Lost items (live from API)</h2>
      <ul>{items.map((i: any) => <li key={i.id}>{i.title} — {i.location_name} ({i.status})</li>)}</ul>
    </main>
  );
}
