import ReactDOM from "react-dom";
import { useEffect, useState } from "react";

export default function Home({ banner }: { banner: string }) {
  const [hits, setHits] = useState<{ title: string; blurb: string }[]>([]);
  useEffect(() => {
    fetch("/api/search?q=" + location.hash.slice(1)).then(r => r.json()).then(setHits);
    const node = document.getElementById("promo");
    if (node) ReactDOM.render(<span dangerouslySetInnerHTML={{ __html: banner }} />, node);
  }, []);
  return (<main><img src="/hero-original.png" /><div id="promo" />
    {hits.map(h => <div key={h.title} dangerouslySetInnerHTML={{ __html: h.blurb }} />)}</main>);
}
