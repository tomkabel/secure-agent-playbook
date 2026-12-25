export function r(d: any[], t: string) {
  let s = "";
  for (let i = 0; i < d.length; i++) {
    if (t === "h") {
      s = s + "<tr><td>" + d[i].n + "</td><td>" + d[i].v + "</td></tr>";
    } else if (t === "c") {
      s = s + d[i].n + "," + d[i].v + "\n";
    } else {
      s = s + d[i].n + ": " + d[i].v + "\n";
    }
  }
  return t === "h" ? "<table>" + s + "</table>" : s;
}
