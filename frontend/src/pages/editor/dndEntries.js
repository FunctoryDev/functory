// dndEntries.js — lit des fichiers *et dossiers* depuis un DataTransfer
export async function readDroppedEntries(dataTransfer) {
  const items = Array.from(dataTransfer.items || []);
  // Chrome/Safari: webkitGetAsEntry
  if (items.length && items[0].webkitGetAsEntry) {
    const files = [];
    async function readEntry(entry, parent = "") {
      if (entry.isFile) {
        const file = await new Promise((res, rej) => entry.file(res, rej));
        const path = (parent ? parent + "/" : "") + file.name;
        const content = await file.text();               // on lit en texte (code)
        files.push({ path, content });
      } else if (entry.isDirectory) {
        const reader = entry.createReader();
        await new Promise((resolve, reject) => {
          const out = [];
          function readBatch() {
            reader.readEntries(async (entries) => {
              if (!entries.length) return resolve(out);
              out.push(...entries);
              readBatch();
            }, reject);
          }
          readBatch();
        }).then(async (children) => {
          for (const child of children) {
            await readEntry(child, (parent ? parent + "/" : "") + entry.name);
          }
        });
      }
    }
    for (const it of items) {
      const entry = it.webkitGetAsEntry();
      if (entry) await readEntry(entry, "");
    }
    return files;
  }

  // Fallback: DataTransfer.files (pas toujours les dossiers, mais on tente)
  const files = Array.from(dataTransfer.files || []);
  return Promise.all(
    files.map(async (f) => {
      const path = f.webkitRelativePath || f.name;
      const content = await f.text();
      return { path, content };
    })
  );
}
