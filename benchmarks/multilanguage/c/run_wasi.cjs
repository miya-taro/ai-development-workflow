const fs = require('node:fs');
const { WASI } = require('node:wasi');

async function main() {
  const wasi = new WASI({ version: 'preview1', returnOnExit: true });
  const bytes = fs.readFileSync(process.argv[2]);
  const { instance } = await WebAssembly.instantiate(bytes, wasi.getImportObject());
  process.exitCode = wasi.start(instance);
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
